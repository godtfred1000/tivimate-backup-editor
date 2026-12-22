"""Read-only imports for the desktop playlist editor."""
import json
import re
from http.cookiejar import CookieJar
from urllib.parse import quote, urlencode, urljoin, urlsplit
from urllib.error import HTTPError
from urllib.request import build_opener, HTTPCookieProcessor, Request
from xtream import NoRedirect

LIMIT = 32 * 1024 * 1024
INVALID = 'Ingen lesbare TV-kanaler. Kontroller M3U-filen eller adressen.'
PORTAL = 'Portalen avviste forespørselen eller støttes ikke. Kontroller portaladresse og registrert MAC.'


def web(value):
    if not isinstance(value, str) or re.search(r'[\x00-\x20\x7f\\]', value):
        return False
    try:
        u = urlsplit(value)
        return u.scheme in ('http', 'https') and u.hostname and u.username is None and u.port != 0
    except ValueError:
        return False


def server(data):
    address = data['server'].strip()
    if not web(address) or urlsplit(address).fragment:
        raise ValueError
    if urlsplit(address).scheme == 'http' and data.get('allowHttp') is not True:
        raise ValueError
    return address


class PortalError(ValueError):
    pass

def read(client, request):
    with client.open(request, timeout=20) as response:
        raw = response.read(LIMIT + 1)
    if len(raw) > LIMIT:
        raise ValueError
    return decode_playlist(raw)


import gzip
import io

PLAYLIST_LIMIT = 128 * 1024 * 1024
ATTRIBUTE = re.compile(r"""(?<![\w-])([\w-]+)\s*=\s*(?:"([^"]*)"|'([^']*)'|([^,\s]+))""")
TOO_LARGE = 'Spillelisten er over 128 MiB. Be om en mindre liste med bare direkte-TV.'
class Oversize(ValueError):
    pass

def decode_playlist(raw):
    if raw.startswith(b'\x1f\x8b'):
        with gzip.GzipFile(fileobj=io.BytesIO(raw)) as stream:
            raw = stream.read(PLAYLIST_LIMIT + 1)
    if len(raw) > PLAYLIST_LIMIT:
        raise Oversize()
    if raw.startswith((b'\xff\xfe', b'\xfe\xff')):
        return raw.decode('utf-16')
    try:
        return raw.decode('utf-8-sig')
    except UnicodeDecodeError:
        return raw.decode('cp1252',errors='replace')

def metadata(line):
    attrs = {}
    cursor = 8
    for match in ATTRIBUTE.finditer(line, cursor):
        if ',' in line[cursor:match.start()]:
            break
        attrs[match[1].lower()] = next(v for v in match.groups()[1:] if v is not None)
        cursor = match.end()
    return attrs, line[cursor:].partition(',')[2].strip()

def m3u(data):
    base = ''
    if 'text' in data:
        text = data['text'].lstrip('\ufeff')
    elif 'raw' in data:
        text = decode_playlist(data['raw'])
    else:
        base = re.sub(r'&amp;(?=[\w-]+=)', '&', server(data))
        request = Request(base, headers={'User-Agent':'TiviMate Backup Editor/2.0.3','Accept-Encoding':'gzip'})
        with build_opener(NoRedirect()).open(request, timeout=60) as response:
            raw = response.read(PLAYLIST_LIMIT + 1)
        if len(raw)>PLAYLIST_LIMIT:
            raise Oversize()
        text = decode_playlist(raw)
    rows, attrs, name = [], {}, ''
    for line in map(str.strip, text.splitlines()):
        tag = line[:32].upper()
        if tag.startswith(('#EXT-X-TARGETDURATION:', '#EXT-X-STREAM-INF:')):
            raise ValueError
        if tag.startswith('#EXTINF:'):
            if len(line)>65536: raise ValueError
            attrs,name = metadata(line)
        elif tag.startswith('#EXTGRP:'):
            attrs['group-title'] = line[8:].strip()
        elif line and not line.startswith('#'):
            link = urljoin(base, line) if base else line
            if web(link):
                rows.append(dict(id=str(len(rows)+1), name=name or attrs.get('tvg-name') or str(len(rows)+1),
                                 group=attrs.get('group-title',''), epg=attrs.get('tvg-id',''),
                                 logo=attrs.get('tvg-logo',''), url=link))
            attrs, name = {}, ''
    if not rows:
        raise ValueError
    return rows


def profile_hint(profile):
    # Only return fixed labels. Portal messages may contain account details.
    if str(profile.get('auth_second_step','')).lower() in ('true','1'):
        return 'SECOND_STEP'
    message = ' '.join(str(profile.get(k,''))[:512].lower()
                       for k in ('error','msg','message','reason','error_message'))
    for label, fragments in (
        ('EXPIRED', ('expired','subscription ended')),
        ('BLOCKED', ('blocked','disabled','banned')),
        ('DEVICE', ('device id','device_id','serial number','wrong stb','stb type','stb_type')),
        ('LOGIN', ('login required','authorization required','password required')),
        ('TOKEN', ('invalid token','token invalid')),
        ('VERSION', ('firmware','unsupported version')),
        ('REGISTRATION', ('not registered','unknown mac','invalid mac')),
    ):
        if any(fragment in message for fragment in fragments):
            return label
    return 'UNSPECIFIED'


def stalker(data):
    base = server(data).rstrip('/')
    if urlsplit(base).query:
        raise ValueError
    if base.endswith('/c'):
        base = base[:-2]
    if not base.endswith('.php'):
        base += '/server/load.php' if base.endswith('/stalker_portal') else '/portal.php'
    mac = data['mac'].strip().upper().replace('-', ':')
    if not re.fullmatch(r'(?:[0-9A-F]{2}:){5}[0-9A-F]{2}', mac):
        raise ValueError
    jar = CookieJar()
    client = build_opener(NoRedirect(), HTTPCookieProcessor(jar))
    headers = {'Cookie':'mac='+quote(mac, safe='')+'; stb_lang=en; timezone=UTC',
               'Accept':'application/json', 'User-Agent':'TiviMate Backup Editor v2.0.3 Public'}

    def call(kind, action, **params):
        q = urlencode(dict(type=kind, action=action, JsHttpRequest='1-xml', **params))
        try:
            request = Request(base+'?'+q, headers=headers)
            # urllib skips session cookies if the request already carries a Cookie header.
            request.remove_header('Cookie')
            jar.add_cookie_header(request)
            cookies = request.get_header('Cookie', '').split('; ')
            extra = [c for c in cookies if c and c.partition('=')[0] not in ('mac','stb_lang','timezone')]
            request.remove_header('Cookie')
            request.add_header('Cookie', '; '.join([headers['Cookie']] + extra))
            reply = json.loads(read(client, request))
            if not isinstance(reply, dict) or reply.get('js') is None:
                raise ValueError
            return reply['js']
        except HTTPError as exc:
            raise PortalError(f'{action} · HTTP {exc.code}') from None
        except OSError:
            raise PortalError(action+' · NETWORK') from None
        except ValueError:
            raise PortalError(action+' · RESPONSE') from None

    handshake = call('stb','handshake',token='')
    token = handshake.get('token') if isinstance(handshake,dict) else None
    if not token or not isinstance(token,str):
        raise PortalError('handshake · TOKEN')
    headers['Authorization'] = 'Bearer '+token
    if data.get('user') or data.get('password'):
        if not (data.get('user') and data.get('password')):
            raise ValueError
        auth = call('stb','do_auth', login=data['user'], password=data['password'])
        if not auth or (isinstance(auth,dict) and (auth.get('error') or auth.get('status') in (False,'0'))):
            raise PortalError('do_auth · AUTH')
    profile = call('stb','get_profile', hd=1, ver=headers['User-Agent'],
                   stb_type='PC', client_type='PC',
                   lang='en')
    if not isinstance(profile,dict) or not profile:
        raise PortalError('get_profile · RESPONSE')
    status = str(profile.get('status',0)).strip()
    if status != '0':
        code = status if re.fullmatch(r'[0-9]{1,3}',status) else '?'
        raise PortalError('get_profile · STATUS '+code+' · '+profile_hint(profile))
    if profile.get('error') not in (None, False, '', '0'):
        raise PortalError('get_profile · ERROR')
    groups = call('itv','get_genres')
    if isinstance(groups, dict):
        groups = groups.get('data', list(groups.values()))
    genres = {str(g['id']):g.get('title') or g.get('name') or '' for g in groups
              if isinstance(g,dict) and 'id' in g}
    items = call('itv','get_all_channels')
    rows = []
    if isinstance(items, dict):
        items = items.get('data', list(items.values()))
    if not isinstance(items, list):
        raise PortalError('get_all_channels · RESPONSE')
    for ch in items:
        cmd = str(ch.get('cmd') or '').strip()
        url = re.sub(r'^(ffmpeg|auto)\s+', '', cmd)
        if (not web(url) or urlsplit(url).hostname in ('localhost','127.0.0.1','::1')
                or str(ch.get('use_http_tmp_link',0)) not in ('0','False','None','')):
            url = ''
        logo = str(ch.get('logo') or '')
        rows.append(dict(id=str(ch['id']), name=str(ch.get('name') or ch['id']),
                         group=str(genres.get(str(ch.get('tv_genre_id')), '')),
                         epg=str(ch.get('xmltv_id') or ch.get('epg_id') or ''),
                         logo=logo if web(logo) else '', url=url))
    if not rows:
        raise PortalError("get_all_channels · EMPTY")
    return rows
