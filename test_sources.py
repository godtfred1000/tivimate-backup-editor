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

if __name__=='__main__':
    import gzip
    plus = """#EXTM3U
#EXTINF:-1 TVG-ID = 'nrk.no' tvg-logo="https://example.invalid/logo.png" group-title="TV, Norge",Øst, HD
https://example.invalid/live/2.ts
"""
    class Plus(Demo):
        def do_GET(self):
            assert self.path=='/get.php?type=m3u_plus&output=ts'
            self.send_response(200)
            self.send_header('Content-Encoding','gzip')
            self.end_headers()
            self.wfile.write(gzip.compress(plus.encode()))
    with start(Plus) as provider:
        result=src.m3u(dict(server=f'http://127.0.0.1:{provider.server_port}/get.php?type=m3u_plus&amp;output=ts',allowHttp=True))
        assert result==src.m3u(dict(raw=plus.encode('utf-16')))==src.m3u(dict(raw=plus.encode('cp1252')))
        assert result[0]['group']=='TV, Norge' and result[0]['epg']=='nrk.no' and result[0]['name']=='Øst, HD'
        assert result[0]['logo'].endswith('logo.png')
        provider.shutdown()
    print('PASS M3U Plus URL, gzip, UTF-16, CP1252, extended metadata')

class CompressedDemo(Demo):
    def do_GET(self):
        if not self.path.startswith('/portal.php?'):
            return self.send_error(404)
        if 'action=get_genres' in self.path:
            import gzip
            self.send_response(200)
            self.end_headers()
            self.wfile.write(gzip.compress(b'{"js":{"data":[{"id":"1","title":"Sport"}]}}'))
            return
        super().do_GET()

if __name__=='__main__':
    with start(CompressedDemo) as provider:
        base='http://127.0.0.1:'+str(provider.server_port)
        args=dict(server=base+'/c',mac='02:00:00:00:00:01',allowHttp=True)
        assert src.stalker(args)[0]['group']=='Sport'
        try:
            src.stalker(dict(args,server=base+'/missing.php'))
        except src.PortalError as exc:
            assert str(exc)=='handshake · HTTP 404'
        else:
            raise AssertionError
        provider.shutdown()

class SessionDemo(Demo):
    def do_GET(self):
        if 'action=handshake' in self.path:
            self.send_response(200)
            self.send_header('Set-Cookie','sid=test; Path=/; HttpOnly')
            self.end_headers()
            self.wfile.write(b'{"js":{"token":"demo"}}')
        elif 'sid=test' not in self.headers.get('Cookie',''):
            self.send_error(403)
        elif 'action=get_profile' in self.path:
            query=parse_qs(urlsplit(self.path).query)
            if query.get('client_type')!=['PC'] or 'Backup Editor' not in query.get('ver',[''])[0]:
                return self.send_error(400)
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b'{"js":{"status":1}}' if self.path.startswith('/deny.php') else b'{"js":{"status":0,"error":"0"}}')
        else:
            super().do_GET()

if __name__=='__main__':
    with start(SessionDemo) as provider:
        base='http://127.0.0.1:'+str(provider.server_port)
        assert len(src.stalker(dict(args,server=base+'/c')))==2
        try:
            src.stalker(dict(args,server=base+'/deny.php'))
        except src.PortalError as exc:
            assert str(exc)=='get_profile · STATUS 1 · UNSPECIFIED'
        else:
            raise AssertionError
        provider.shutdown()

if __name__=='__main__':
    assert src.profile_hint({'auth_second_step':1})=='SECOND_STEP'
    assert src.profile_hint({'msg':'Invalid device ID: confidential'})=='DEVICE'
    assert src.profile_hint({'message':'private account details'})=='UNSPECIFIED'
    print('PASS profile diagnostics')
