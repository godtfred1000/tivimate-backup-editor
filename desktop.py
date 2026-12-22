"""Local-only launcher, shared by macOS and Windows."""
import os
import json
import subprocess
import tempfile
import urllib.request
import http.cookiejar
import sqlite3
import secrets
import sys
import threading
import webbrowser
from pathlib import Path
from http.server import ThreadingHTTPServer
import app
import certifi
os.environ.setdefault("SSL_CERT_FILE", certifi.where())

def open_editor(url):
    try:
        if sys.platform=='darwin':subprocess.Popen(['/usr/bin/open',url])
        elif sys.platform=='win32':os.startfile(url)
        else:webbrowser.open(url)
    except Exception:
        print('Åpne denne lokale adressen i nettleseren:',url,flush=True)

def self_test(report):
    demo = dict(name="TV",url="https://example.invalid/t",group="News",favorite=True,epg="test",logo="")
    db,_,_ = app.unpack(app.playlist_backup({"rows":[demo],"source":"xtream","guide":"https://example.invalid/xmltv.php"}))
    assert app.list_groups(db,1)[0]["count"] == 1 and app.provider_sources(db,1)
    assert db.execute("select is_favorite from channels").fetchone()[0] == 1
    db.close()
    with tempfile.TemporaryDirectory() as d:
        server=ThreadingHTTPServer(('127.0.0.1',0),app.Handler)
        server.password=secrets.token_urlsafe(32);server.desktop=True;server.data_dir=Path(d)
        thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        base=f'http://127.0.0.1:{server.server_port}/'
        op=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
        try:
            def post(path,data):
                return op.open(urllib.request.Request(base+'api/'+path,data=data if isinstance(data,bytes) else json.dumps(data).encode()),timeout=10).read()
            assert b'XMLTV' in op.open(base,timeout=5).read()
            assert b'openAudit' in op.open(base+'app.js',timeout=5).read()
            assert b'paypal.me/godtfred' in op.open(base+'i18n.js',timeout=5).read()
            post('login',{'password':server.password})
            assert json.loads(op.open(base+'api/status',timeout=5).read())['desktop']
            from test_sources import Demo, sample
            with ThreadingHTTPServer(('127.0.0.1',0),Demo) as mock:
                threading.Thread(target=mock.serve_forever,daemon=True).start()
                try:
                    result=json.loads(post('xtream',dict(server=f'http://127.0.0.1:{mock.server_port}',user='demo',password='sample',allowHttp=True)))
                    assert result[0]['group']=='Demo' and result[0]['name']=='Demo HD'
                    assert b"xtEnter" in op.open(base,timeout=5).read()
                    root=f'http://127.0.0.1:{mock.server_port}'
                    assert json.loads(post('m3u',dict(text=sample)))[0]['group']=='Sport, TV'
                    assert json.loads(post('m3u',dict(server=root+'/list',allowHttp=True)))[0]['epg']=='demo'
                    channels=json.loads(post('stalker',dict(server=root+'/c/',allowHttp=True,mac='02:00:00:00:00:01')))
                    assert channels[0]['group']=='Sport' and channels[1]['url']==''
                finally: mock.shutdown()
            c=sqlite3.connect(':memory:')
            for t in ('channels','channel_groups','playlists','channel_group_options','channel_group_links','channel_manual_positions','tvg_sources'):
                c.execute('create table '+t+' (id integer primary key)')
            c.execute('insert into channels values(42)');c.commit()
            raw=app.pack(dict(db=c,files={},flags=b'\x01\x01'));post('import',raw)
            new,_,_=app.unpack(op.open(base+'api/export',timeout=10).read())
            assert new.execute('select id from channels').fetchone()[0]==42
            assert next(Path(d).glob('Backups/*/Original.tmb')).read_bytes()==raw
            post('desktop/quit',{});thread.join(10)
            assert not thread.is_alive()
            Path(report).write_text('PASS: playlist to TMB, M3U file + URL, Stalker demo, Xtream demo, local HTML, login, backup import/export, recovery copy, shutdown')
        finally:
            if thread.is_alive():server.shutdown()
            server.server_close()

def main():
    if len(sys.argv)==3 and sys.argv[1]=='--self-test':
        try:self_test(sys.argv[2])
        except Exception as e:
            Path(sys.argv[2]).write_text('FAIL: '+repr(e))
            raise
        return
    if sys.platform=='darwin':
        home=Path.home()/'Library'/'Application Support'/'TiviMate Backup Editor 2.0.3 Test'
    elif sys.platform=='win32':
        home=Path(os.environ.get('LOCALAPPDATA', str(Path.home()))) / 'TiviMate Backup Editor 2.0.3 Test'
    else:
        home=Path.home()/'.local'/'share'/'tivimate-backup-editor-203-test'
    home.mkdir(parents=True,exist_ok=True,mode=0o700)
    server=ThreadingHTTPServer(('127.0.0.1',0),app.Handler)
    server.password=secrets.token_urlsafe(32)
    server.desktop=True
    server.data_dir=home
    url=f'http://127.0.0.1:{server.server_port}/#local={server.password}'
    print('TiviMate Backup Editor kjører lokalt. Bruk Avslutt editoren for å lukke.',flush=True)
    print(url,flush=True)
    threading.Timer(.4,lambda:open_editor(url)).start()
    try:server.serve_forever()
    except KeyboardInterrupt:pass
    finally:server.server_close()

if __name__=='__main__':main()
