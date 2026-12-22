"""Run from project root with PYTHONPATH=. and Playwright installed."""
import shutil, tempfile, pathlib
from playwright.sync_api import sync_playwright
from test_xtream import Provider, start
import app

with start(Provider) as source, start(app.Handler) as editor, sync_playwright() as pw:
    tmp=tempfile.TemporaryDirectory()
    editor.data_dir=pathlib.Path(tmp.name)
    editor.desktop = True
    editor.password = 'local-test'
    browser = pw.chromium.launch(executable_path=shutil.which('chromium'))
    for lang in ['nb','en','fr','de']:
        p = browser.new_page(locale=lang)
        p.set_default_timeout(3500)
        p.on('dialog', lambda d: d.accept())
        p.goto(f'http://127.0.0.1:{editor.server_port}/#local=local-test')
        p.click('#xtOpen')
        p.fill('#xtServer', f'http://127.0.0.1:{source.server_port}')
        p.fill('#xtUser','demo')
        p.fill('#xtPass','a&b')
        p.click('#xtLogin button')
        p.click('#xtNext')
        assert p.locator('#xtRows tr').count()==2
        p.click('#xtNone')
        p.locator('#xtRows input').first.check()
        p.locator('#xtRows input').nth(1).fill('Demo HD')
        p.locator('#xtRows input').nth(2).fill('News')
        p.locator('#xtRows input').nth(3).fill('new.id')
        p.locator('#xtRows tr').first.locator('input').last.check()
        p.on('pageerror',lambda e:print(e))
        p.click("#xtEnter")
        try:
            p.wait_for_selector('#workspace',timeout=6000)
        except Exception:
            print(p.locator('#xtStatus').text_content(),p.locator('#notice').text_content())
            raise
        for button in ['addGroup','providerBtn','desktopGuideBtn','auditBtn','export','applyBulk']:
            assert p.is_visible('#'+button),button
        p.click('#providerBtn')
        p.wait_for_selector('#providerSource option',state='attached')
        assert 'Xtream XMLTV' in p.locator('#providerSource').text_content()
        p.click('#providerClose')
        with p.expect_download() as dl:
            p.click('#export')
        db,_,_=app.unpack(dl.value.path().read_bytes())
        assert tuple(db.execute('select name,tvg_id,is_favorite from channels').fetchone())==('Demo HD','new.id',1)
        assert 'password=a%26b' in db.execute('select url from tvg_sources').fetchone()[0]
        db.close()
        print(lang,'OK')
        p.close()
    browser.close()
