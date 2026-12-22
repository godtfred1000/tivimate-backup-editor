import shutil
from playwright.sync_api import sync_playwright
from test_sources import Demo, sample, start
import app

with start(Demo) as source, start(app.Handler) as editor, sync_playwright() as pw:
    editor.desktop=True
    editor.password='local-test'
    b=pw.chromium.launch(executable_path=shutil.which('chromium'))
    p=b.new_page(locale='nb')
    p.set_default_timeout(3500)
    p.on('dialog',lambda d:d.accept())
    p.goto(f'http://127.0.0.1:{editor.server_port}/#local=local-test')
    base=f'http://127.0.0.1:{source.server_port}'
    p.click('#m3Open')
    data=sample+'#EXTINF:-1,Movie\nhttps://example.invalid/movie/1.ts\n#EXTINF:-1,Series\nhttps://example.invalid/2.mkv?x=1\n'
    p.set_input_files('#m3File',dict(name='demo.m3u',mimeType='text/plain',buffer=data.encode()))
    p.click('#xtLogin button')
    p.click('#xtExcludeVod')
    assert '(1)' in p.inner_text('#xtEnter')
    p.click('#xtAll')
    assert '(3)' in p.inner_text('#xtEnter')
    b.close()
