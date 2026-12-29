"""Exercise the published draft workspace, full media edition, and optional real voice engine."""
import sys,json,threading,urllib.request,urllib.error
from pathlib import Path
from playwright.sync_api import sync_playwright
D=Path(sys.argv[1]).resolve()
Q=Path(__file__).resolve().parents[1]/'qa';Q.mkdir(exist_ok=True)
sys.path.insert(0,str(Q.parent/'tools'))
from serve import make_server
settings=json.loads(Path(sys.argv[2]).expanduser().read_text()) if len(sys.argv)>2 else None
err=[]
with sync_playwright() as t:
    browser=t.chromium.launch(args=['--disable-gpu','--disable-background-networking','--disable-sync','--mute-audio'])
    def new(url,offline):
        p=browser.new_page(offline=offline,accept_downloads=True,viewport={'width':1420,'height':960})
        p.on('pageerror',lambda e:err.append(str(e)))
        p.on('request',lambda r:err.append('network') if r.url.startswith('http') and not r.url.startswith('http://127.0.0.1:') else None)
        p.set_default_timeout(4800)
        p.goto(url);return p
    def until(p,what,ms=5000):
        for _ in range(ms//50):
            if p.evaluate(what):return
            if err:raise RuntimeError(err)
            p.wait_for_timeout(50)
        raise AssertionError((what,p.inner_text('#error'),p.inner_text('#message')))
    def download(p,target,file):
        with p.expect_download() as req:p.click('#'+target)
        req.value.save_as(Q/file)
    p=new((D/'Author.html').as_uri(),True)
    assert p.is_disabled('#generate')
    p.set_input_files('#source',dict(name='paper.md',mimeType='text/markdown',buffer=b'The old pier.\n\nI heard the bell.\n\nThat was Monday.'))
    until(p,"book.passages.length===3")
    assert p.evaluate("book.roles[0].voice===''&&book.passages.every(x=>x.role==='')")
    p.fill('#newRole','Maya');p.click('#add');p.select_option('#actor','voice.eleanor')
    assert 'British' in p.inner_text('#actorInfo')
    if (D/'Audio').is_dir():
        p.click('#actorInfo button');until(p,"document.querySelector('#actorInfo audio').currentTime>0")
    p.locator('.part select').nth(1).select_option(label='Maya')
    prev=p.evaluate("book.passages[1].id")
    p.fill('#manuscript','The pier at dawn.\n\nI heard the bell.\n\nThat was Monday.')
    until(p,"book.passages[0].text==='The pier at dawn.'")
    assert p.evaluate("book.passages[1].id")==prev and p.evaluate("book.passages[1].role===active.id && book.passages[0].role===''")
    p.select_option('#role',index=0);p.select_option('#actor','brief');p.fill('#brief','Quiet and deliberate, with a clear alto and a little dry humour.')
    p.fill('#notes','Keep the bell quiet.');download(p,'save','draft.json')
    p2=new((D/'Author.html').as_uri(),True);p2.set_input_files('#source',str(Q/'draft.json'))
    until(p2,'book.roles.length===2')
    assert p2.evaluate('book')==json.loads((Q/'draft.json').read_text())
    p2.select_option('#role',index=1)
    assert p2.input_value('#actor')=='voice.eleanor'
    p2.fill('#manuscript','The pier at dawn.\n\nThe bell rang.\n\nThat was Monday.');until(p2,"book.passages[1].text==='The bell rang.'")
    assert p2.evaluate("book.passages.every(x=>x.role==='')")
    p2.set_input_files('#source',dict(name='bad.json',mimeType='application/json',buffer=b'{"format":"other"}'))
    until(p2,"!$('error').hidden")
    assert p2.input_value('#manuscript').startswith('The pier at dawn.')
    p3=new((D/'Author.html').as_uri(),True);p3.click('#sample');p3.select_option('#role',index=1);p3.select_option('#actor','voice.emma')
    p3.screenshot(path=Q/('author.png' if (D/'Audio').is_dir() else 'author-source.png'),full_page=True)
    for w in [1440,1024,900,770,430,360,320]:
        p3.set_viewport_size({'width':w,'height':810})
        assert p3.evaluate('document.documentElement.scrollWidth<=innerWidth+1'),w
    print('PASS offline, uncast Markdown, profile selection, passage identity, changed passage, saved draft round trip, malformed import, mobile',flush=True)
    if settings:
        host=make_server(D,settings);threading.Thread(target=host.serve_forever,daemon=True).start()
        try:
            url='http://'+host.authority
            try:urllib.request.urlopen(urllib.request.Request(url+'/audition',data=b'{}'))
            except urllib.error.HTTPError as e:assert e.code==403
            else:raise ValueError('cross-origin submission')
            p=new(url+'/Author.html',False)
            calls=[]
            p.on('request',lambda r:calls.append(json.loads(r.post_data)) if r.method=='POST' else None)
            p.fill('#manuscript','An unrelated test sentence, never send this to an audition.')
            p.select_option('#actor','brief')
            brief='An original fictional curator with a mellow adult alto. Thoughtful and curious, speaking English slowly with precise consonants.'
            p.fill('#brief',brief);p.click('#generate')
            until(p,"!$('voiceResult').hidden || !$('generate').disabled",160000)
            assert calls==[{'brief':brief}] and p.is_visible('#voiceResult'),(calls,p.inner_text('#message'))
            p.evaluate("document.querySelector('#custom').play()");until(p,"$('custom').currentTime>0")
            download(p,'downloadVoice','audition.json');p.click('#use')
            assert p.evaluate('book.auditions.length===1 && book.roles[0].voice===book.auditions[0].sha256')
            download(p,'save','cast-draft.json')
            x=new((D/'Author.html').as_uri(),True);x.set_input_files('#source',str(Q/'cast-draft.json'))
            until(x,'book.auditions.length===1');assert x.evaluate('active.voice===book.auditions[0].sha256')
            x.evaluate("document.querySelector('#actorInfo audio').play()")
            until(x,"document.querySelector('#actorInfo audio').currentTime>0")
            print('PASS real voice design from brief only, audition playback, acceptance, export, reopen offline, saved reference playback',flush=True)
        finally:host.shutdown();host.server_close()
    browser.close()
assert not err,err
