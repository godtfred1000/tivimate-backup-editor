import json
from http.server import BaseHTTPRequestHandler
from urllib.parse import parse_qs,urlsplit
from test_xtream import start
import playlist_sources as src

sample = '#EXTM3U\n#EXTINF:-1 tvg-id="demo" group-title="Sport, TV",Test HD\nhttps://example.invalid/live.ts?x=1&y=2\n'

class Demo(BaseHTTPRequestHandler):
    def log_message(self,*a):
        pass

    def do_GET(self):
        if self.path == '/list':
            self.send_response(200)
            self.end_headers()
            self.wfile.write(sample.encode())
            return
        q = parse_qs(urlsplit(self.path).query)
        action=q['action'][0]
        if self.path.startswith('/player_api.php'):
            data = [dict(category_id=1,category_name='Demo')] if action=='get_live_categories' else [dict(stream_id=12,name='Demo HD',category_id='1')]
        else:
            if 'mac=02%3A00%3A00%3A00%3A00%3A01' not in self.headers.get('Cookie',''):
                return self.send_error(403)
            if action!='handshake' and self.headers.get('Authorization')!='Bearer demo':
                return self.send_error(401)
            data={'js':{
                'handshake':{'token':'demo'}, 'get_profile':{'status':0},
                'do_auth':{'status':1},
                'get_genres':[{'id':'1','title':'Sport'}],
                'get_all_channels':{'data':[
                 dict(id=5,name='One',tv_genre_id=1,xmltv_id='demo.tv',cmd='ffmpeg https://example.invalid/1.ts'),
                 dict(id=6,name='Two',tv_genre_id=1,cmd='ffmpeg http://localhost/ch/6_')]}
            }[action]}
        self.send_response(200)
        self.end_headers()
        self.wfile.write(json.dumps(data).encode())

if __name__=='__main__':
    with start(Demo) as provider:
        base='http://127.0.0.1:'+str(provider.server_port)
        assert src.m3u(dict(text=sample))==src.m3u(dict(server=base+'/list',allowHttp=True))
        channels=src.stalker(dict(server=base+'/c/',mac='02:00:00:00:00:01',allowHttp=True))
        assert channels[0]['group']=='Sport' and channels[0]['epg']=='demo.tv'
        assert channels[0]['url'].endswith('/1.ts') and not channels[1]['url']
        for value in ('file:///tmp/test','https://u:p@example.invalid','http://example.invalid'):
            try:src.server(dict(server=value))
            except ValueError:continue
            raise AssertionError
        provider.shutdown()
    print('PASS: M3U and Stalker')
