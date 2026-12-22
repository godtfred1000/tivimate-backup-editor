from playwright.sync_api import sync_playwright
from pathlib import Path
with sync_playwright() as pw:
 b=pw.chromium.launch(executable_path=__import__('shutil').which('chromium'))
 for lang in ['no','fr','de','en']:
  p=b.new_page()
  def respond(r):
   path=r.request.url.split('localhost/')[1].split('?')[0]
   if path=='api/export':return r.fulfill(body=b'synthetic',headers={'Content-Disposition':'attachment; filename="sample.tmb"'})
   if path.startswith('api/'):return r.fulfill(json={'ready':False})
   r.fulfill(path=path or 'index.html')
  p.route('**/*',respond)
  p.goto('http://localhost/?lang='+lang)
  p.evaluate("""()=>{window.showSaveFilePicker=async opts=>({createWritable:async()=>({write:async b=>window.copy=await b.text(),close:async()=>window.done=opts.suggestedName})})}""")
  for action in ['skip','save','error','web']:
   if action=='web':p.evaluate('window.showSaveFilePicker=undefined')
   if action=='error':p.evaluate('()=>{window.showSaveFilePicker=async()=>{throw Error()}}')
   with p.expect_download(timeout=3000) as dl:p.evaluate("document.getElementById('export').click()")
   assert dl.value.path().read_bytes()==b'synthetic'
   d=p.locator('dialog[open]')
   assert {'no':'filbehandler','en':'file manager','de':'Dateimanager','fr':'gestionnaire de fichiers'}[lang] in d.inner_text()
   print(lang,action,d.locator('h2').inner_text(timeout=2000))
   if action=='web':assert d.locator('button').count()==1
   if action in ['skip','web']:d.locator('button').last.click()
   else:
    d.locator('button').first.click()
    if action=='save':p.wait_for_function("window.copy==='synthetic' && window.done==='sample.tmb'",timeout=2000)
    else:
     assert d.locator('[role=alert]').inner_text()
     p.keyboard.press('Escape')
  p.close()
