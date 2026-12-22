"""Run from project root with PYTHONPATH=. and Playwright installed."""
import shutil
from playwright.sync_api import sync_playwright
from test_xtream import Provider, start
import app

with start(Provider) as source, start(app.Handler) as editor, sync_playwright() as pw:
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
        p.click("#xtQuick")
        assert p.is_visible("#xtMain") and not p.is_visible("#xt")
        assert p.locator("#xtGroups button").count()==2
        p.locator("#xtGroups button").last.click()
        assert p.locator("#xtRows input").nth(1).input_value()=="Demo HD"
        p.locator("#xtRows input").nth(1).fill("Main HD")
        with p.expect_download() as dl:
            p.click('#xtSave')
        body=dl.value.path().read_text()
        assert len(body.splitlines())==3 and 'group-title="News",Main HD' in body
        assert 'tvg-id="new.id"' in body and '/live/demo/a%26b/51.ts' in body
        p.click('#xtBack')
        p.wait_for_function("document.querySelector('#xtRows').childElementCount===0")
        assert p.input_value('#xtPass')==''
        print(lang,'OK')
        p.close()
    browser.close()
