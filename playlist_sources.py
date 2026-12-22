"""Read-only imports for the desktop playlist editor."""
import json
import re
from http.cookiejar import CookieJar
from urllib.parse import quote, urlencode, urljoin, urlsplit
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


def read(client, request):
    with client.open(request, timeout=20) as response:
        raw = response.read(LIMIT + 1)
    if len(raw) > LIMIT:
        raise ValueError
    return raw.decode('utf-8-sig')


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
    client = build_opener(NoRedirect(), HTTPCookieProcessor(CookieJar()))
    headers = {'Cookie':'mac='+quote(mac, safe='')+'; stb_lang=en; timezone=UTC',
               'Accept':'application/json', 'User-Agent':'TiviMate Backup Editor v2.0.3 Test'}

    def call(kind, action, **params):
        q = urlencode(dict(type=kind, action=action, JsHttpRequest='1-xml', **params))
        return json.loads(read(client, Request(base+'?'+q, headers=headers)))['js']

    token = call('stb','handshake',token='')['token']
    if not token or not isinstance(token,str):
        raise ValueError
    headers['Authorization'] = 'Bearer '+token
    if data.get('user') or data.get('password'):
        if not (data.get('user') and data.get('password')):
            raise ValueError
        auth = call('stb','do_auth', login=data['user'], password=data['password'])
        if not auth or (isinstance(auth,dict) and (auth.get('error') or auth.get('status') in (False,'0'))):
            raise ValueError
    profile = call('stb','get_profile')
    if not isinstance(profile,dict) or profile.get('error') or str(profile.get('status',0)) != '0':
        raise ValueError
    genres = {str(g['id']):g.get('title') or g.get('name') or '' for g in call('itv','get_genres')}
    items = call('itv','get_all_channels')
    rows = []
    for ch in (items['data'] if isinstance(items,dict) else items):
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
        raise ValueError
    return rows
