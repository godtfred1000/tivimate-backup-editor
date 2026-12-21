"""Offline test with a synthetic XMLTV provider and synthetic channel database."""
import datetime as dt
import gzip
import http.cookiejar
import json
import sqlite3
import tempfile
import threading
import time
import urllib.request
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import app

def test():
    now=dt.datetime.now(dt.timezone.utc)
    fmt=lambda x:x.strftime('%Y%m%d%H%M%S %z')
    xml=f'<tv><channel id="provider.nrk"><display-name>NRK 1</display-name><icon src="https://example.invalid/nrk.png"/></channel><programme channel="provider.nrk" start="{fmt(now-dt.timedelta(minutes=10))}" stop="{fmt(now+dt.timedelta(minutes=30))}"><title>Testprogram</title></programme></tv>'.encode()
    class Source(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path=='/bad':
                self.send_error(403);return
            self.send_response(200);self.end_headers();self.wfile.write(gzip.compress(xml))
        def log_message(self,*a):pass
    with tempfile.TemporaryDirectory() as d:
        provider=ThreadingHTTPServer(('127.0.0.1',0),Source)
        server=ThreadingHTTPServer(('127.0.0.1',0),app.Handler)
        for srv in (provider,server):threading.Thread(target=srv.serve_forever,daemon=True).start()
        server.desktop=True;server.password='test';server.data_dir=Path(d)
        base=f'http://127.0.0.1:{server.server_port}/api/'
        source=f'http://127.0.0.1:{provider.server_port}'
        op=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
        def req(path,data=None):
            return json.loads(op.open(base+path,data=None if data is None else json.dumps(data).encode(),timeout=5).read())
        def wait():
            for _ in range(100):
                job=req('desktop/guide-status')
                if job['state']!='loading':return job
                time.sleep(.05)
            raise AssertionError('timeout')
        try:
            req('login',{'password':'test'})
            c=sqlite3.connect(':memory:',check_same_thread=False);c.row_factory=sqlite3.Row
            c.execute('create table tvg_sources(id integer,name text,playlist_id integer,url text)')
            c.execute('insert into tvg_sources values(1,\'Provider\',1,?)',(source,))
            c.execute('create table channels(id integer,playlist_id integer,deleted_time integer,position_in_playlist integer,name text,custom_name text,is_favorite integer,is_visible integer,logo text,tvg_id text,tvg_name text,user_tvg_id text,user_tvg_source_id integer)')
            c.execute("insert into channels values(1,1,null,0,'NO: NRK 1 HD',null,0,1,'https://example.invalid/nrk.png','provider.nrk','NRK 1','other.id',2)")
            c.execute("insert into channels values(2,1,null,1,'NO: NRK 1',null,0,1,'','provider.nrk','NRK 1',null,null)")
            for table in ('channel_groups','playlists','channel_group_options','channel_group_links','channel_manual_positions'):
                c.execute(f'create table {table}(id integer)')
            c.commit()
            raw=app.pack({'db':c,'files':{},'flags':b'\x01\x01'})
            c.close()
            assert json.loads(op.open(base+'import',data=raw,timeout=5).read())['ok']
            active = next(iter(app.SESSIONS.values()))
            original = active['db']
            latest = active['backup_dir'] / 'Latest.tmb'
            before = latest.read_bytes()
            try:
                op.open(base+'import', data=bytes([2])+bytes(100), timeout=5)
            except app.urllib.error.HTTPError as exc:
                assert exc.code == 400 and 'v2' in json.load(exc)['error']
            else:
                raise AssertionError('unexpected v2 import')
            assert active['db'] is original and latest.read_bytes() == before
            c=next(iter(app.SESSIONS.values()))['db']
            assert req('desktop/provider-sources?p=1')==[{'id':1,'name':'Provider','playlist_id':1}]
            req('desktop/guide-provider',{'playlist':1,'id':1})
            assert wait()['state']=='ready'
            r=req('audit?p=1')['rows'][0]
            assert r['epg']=='match' and r['now']['title']=='Testprogram' and r['logo_status']=='same'
            req('desktop/guide-url',{'url':source+'/bad'})
            failed=wait();assert failed['state']=='error' and '403' in failed['message'] and source not in failed['message']
            assert req('audit?p=1')['rows'][0]['now']['title']=='Testprogram'
            assert c.execute('select user_tvg_id from channels').fetchone()[0]=='other.id'
            req('desktop/guide-url',{'url':source+'/own'})
            assert wait()['state']=='ready'
            assert req('desktop/own-epg?p=1')=={'url':source+'/own','active':True}
            assert json.loads((Path(d)/'Own-EPG.json').read_text())['url']==source+'/own'
            action={'op':'audit_apply','playlist':1,'mode':'logo_repair','ids':[2],
                    'logo_checks':{'2':{'old':'','new':'https://example.invalid/nrk.png','original':'missing','replacement':'loaded'}}}
            assert req('mutate',action)=={'ok':True,'autosave':True}
            saved=next((Path(d)/'Backups').glob('*/Latest.tmb'))
            check,_,_=app.unpack(saved.read_bytes())
            assert [r[0] for r in check.execute('select logo from channels order by id')]==['https://example.invalid/nrk.png']*2
            check.close()
            with op.open(base+'export') as response:
                filename=response.headers['Content-Disposition'];exported=response.read()
            with op.open(base+'export') as response:
                assert filename!=response.headers['Content-Disposition']
            assert json.loads(op.open(base+'import',data=exported,timeout=5).read())['ok']
            assert req('desktop/own-epg?p=1')=={'url':source+'/own','active':False}
            assert [r['logo'] for r in req('channels?p=1')]==['https://example.invalid/nrk.png']*2
            req('desktop/guide-url',{'url':req('desktop/own-epg?p=1')['url']})
            assert wait()['state']=='ready'
            assert req('audit?p=1')['rows'][1]['logo_status']=='same'
            c=next(iter(app.SESSIONS.values()))['db']
            c.execute("insert into tvg_sources values(3,'Egen EPG – Backup Editor',1,?)",(source+'/backup',))
            assert req('desktop/own-epg?p=1')['url']==source+'/backup'
            print('PASS: autosave, unique export names, logo round-trip, remembered and registered EPG URL')
            print('PASS: source selection, gzip EPG fetch, original provider ID, logo comparison, HTTP error without URL, unchanged channel')
        finally:
            for srv in (server,provider):srv.shutdown();srv.server_close()
            app.SESSIONS.clear()
if __name__=='__main__':test()
