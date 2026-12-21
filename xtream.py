"""Read-only Xtream live TV import. Never persist requests or provider responses."""
import json
import re
from urllib.parse import urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, build_opener

ERROR = 'Kunne ikke hente kanaler. Kontroller server, innlogging og abonnement.'


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def fetch_live(data):
    base = data['server'].strip().rstrip('/')
    url = urlsplit(base)
    if (url.scheme not in ('https', 'http') or not url.hostname or url.username is not None
            or url.query or url.fragment or '\\' in base or any(c.isspace() for c in base)
            or (url.scheme == 'http' and data.get('allowHttp') is not True)):
        raise ValueError
    user, password = data['user'], data['password']
    if not user or not password or user in ('.', '..') or password in ('.', '..'):
        raise ValueError
    client = build_opener(NoRedirect())

    def get(action):
        query = urlencode(dict(username=user, password=password, action=action))
        with client.open(base + '/player_api.php?' + query, timeout=20) as response:
            raw = response.read(32 * 1024 * 1024 + 1)
        if len(raw) > 32 * 1024 * 1024:
            raise ValueError
        items = json.loads(raw)
        if not isinstance(items, list):
            raise ValueError
        return items

    groups = {str(g['category_id']): str(g.get('category_name') or '')
              for g in get('get_live_categories')}
    channels = []
    for item in get('get_live_streams'):
        sid = str(item['stream_id'])
        if not re.fullmatch('[0-9]+', sid):
            raise ValueError
        channels.append(dict(id=sid, name=str(item.get('name') or sid),
                             group=groups.get(str(item.get('category_id')), ''),
                             epg=str(item.get('epg_channel_id') or ''),
                             logo=str(item.get('stream_icon') or '')))
    if not channels:
        raise ValueError
    return channels
