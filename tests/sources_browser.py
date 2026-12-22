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
    for kind in ['file','url','stalker','auth']:
        if kind in ('file','url'):
            p.click('#m3Open')
            if kind=='file':
                p.set_input_files('#m3File',dict(name='demo.m3u8',mimeType='text/plain',buffer=sample.encode()))
            else:p.fill('#xtServer',base+'/list')
        else:
            p.click('#stOpen')
            p.fill('#xtServer',base+'/c/')
            p.fill('#stMac','02:00:00:00:00:01')
            if kind=='auth':
                p.fill('#xtUser','demo')
                p.fill('#xtPass','test')
        p.click('#xtLogin button')
        p.click('#xtQuick')
        assert p.is_visible('#xtMain')
        p.locator('#xtRows tr').first.locator('input').nth(1).fill('New channel')
        p.locator('#xtRows tr').first.locator('input').last.check()
        with p.expect_download() as dl:p.click('#xtSave')
        text=dl.value.path().read_text()
        assert text.count('New channel')==2 and 'localhost' not in text and 'Two' not in text
        assert 'Favoritter' in text
        p.click('#xtBack')
        print('PASS',kind)
