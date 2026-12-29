"""Test prompt editing, vector corrections, approval and alternate isolation."""
from pathlib import Path
import json,sys,tempfile,threading
from playwright.sync_api import sync_playwright
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'tools'))
from serve import make_server
d=Path(sys.argv[1]).resolve()
q=root/'qa'
q.mkdir(exist_ok=True)
errors=[]
with sync_playwright() as pw,tempfile.TemporaryDirectory() as tmp:
    browser=pw.chromium.launch(args=['--mute-audio','--disable-gpu','--disable-background-networking'])
    page=browser.new_page(viewport={'width':1450,'height':1060},offline=True,accept_downloads=True)
    page.set_default_timeout(4500)
    page.on('pageerror',lambda e:errors.append(str(e)))
    page.goto((d/'Art.html').as_uri())
    assert not errors,errors
    assert page.input_value('#style')=='C'
    original=page.input_value('#instruction')
    page.fill('#instruction','Strong paper outlines and a warm glow.')
    page.click('#reset')
    assert page.input_value('#instruction')==original
    page.select_option('#style','B')
    page.select_option('#style','C')
    if not page.locator('svg').count():
        page.set_input_files('#source',dict(name='demo.svg',mimeType='image/svg+xml',buffer=b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 960 540"><g id="lamp"><circle cx="80" cy="90" r="75" fill="#ffdd88"/></g></svg>'))
        page.locator('#canvas svg').wait_for()
    page.screenshot(path=q/'illustrate.png',full_page=True)
    def save(selector,fn):
        with page.expect_download() as dl:page.click('#'+selector)
        path=Path(tmp)/fn
        dl.value.save_as(path)
        return path
    page.select_option('#group',label='lamp')
    page.click('#approve')
    page.fill('#x','-20');page.press('#x','Tab')
    assert 'review again' in page.inner_text('#approved')
    page.click('#undo');assert 'Approved' in page.inner_text('#approved')
    page.click('#redo')
    page.eval_on_selector('#color',"""input=>{input.value='#88aacc';input.dispatchEvent(new Event('change'));}""")
    page.fill('#note','Keep the new rim.')
    page.fill('#instruction','Keep the paper cutouts.')
    assert '#88aacc' in save('export','scene.svg').read_text()
    file=save('save','scene.json')
    page.reload()
    page.set_input_files('#source',str(file))
    page.get_by_text('Project opened',exact=True).wait_for()
    assert page.input_value('#instruction')=='Keep the paper cutouts.'
    assert page.input_value('#note')=='Keep the new rim.'
    assert '#88aacc' in page.inner_html('#canvas')
    page.set_input_files('#source',dict(name='wrong.svg',mimeType='image/svg+xml',buffer=b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 960 540"><script>bad()</script></svg>'))
    page.get_by_text('Could not open artwork.',exact=False).wait_for()
    assert '#88aacc' in page.inner_html('#canvas')
    for w in (1430,980,860,430,320):
        page.set_viewport_size(dict(width=w,height=880))
        assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+1'),w
    print('PASS vector changes, prompt reset, revision-specific approval, undo/redo, export, open, unsupported markup, mobile')
    if len(sys.argv)>2:
        cfg=json.loads(Path(sys.argv[2]).expanduser().read_text())
        srv=make_server(d,artist=cfg)
        threading.Thread(target=srv.serve_forever,daemon=True).start()
        try:
            live=browser.new_page(accept_downloads=True)
            live.on('pageerror',lambda e:errors.append(str(e)))
            live.goto('http://'+srv.authority+'/Art.html')
            live.select_option('#group',label='lamp')
            live.fill('#x','-32');live.press('#x','Tab')
            before=live.evaluate('source()')
            live.click('#generate')
            live.locator('#generate:enabled').wait_for(timeout=150000)
            assert live.locator('#version option').count()>=2,live.inner_text('#status')
            assert live.evaluate('source()')!=before
            live.select_option('#version',index=0)
            assert live.evaluate('source()')==before
            print('PASS live Qwen alternate and manual edit retained')
        finally:srv.shutdown();srv.server_close()
    assert not errors,errors
    browser.close()
