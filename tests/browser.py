"""Playwright functional checks. Use a new offline, muted browser context for every review."""
from pathlib import Path
import os,json,sys
from playwright.sync_api import sync_playwright
D=Path(sys.argv[1]).resolve()
Q=Path(__file__).resolve().parent.parent/'qa'
Q.mkdir(exist_ok=True)
errors=[]
with sync_playwright() as pw:
    b=pw.chromium.launch(args=['--disable-gpu','--mute-audio','--disable-background-networking','--disable-sync','--host-resolver-rules=MAP * ~NOTFOUND'])
    print('Chromium',b.version,flush=True)
    def until(page,test):
        for _ in range(100):
            if page.evaluate(test):return
            if errors:raise ValueError(errors)
            page.wait_for_timeout(40)
        raise AssertionError((test,page.locator('#error').text_content()))
    def openPage():
        p=b.new_page(offline=True,accept_downloads=True,viewport={'width':1400,'height':945})
        p.on('pageerror',lambda e:errors.append(str(e)))
        p.on('console',lambda m:errors.append(m.text[:240]) if m.type=='error' else None)
        p.on('request',lambda r:errors.append(r.url) if r.url.startswith('http') else None)
        p.set_default_timeout(5000)
        p.goto((D/'Start Here.html').as_uri())
        assert not errors,errors
        until(p,"document.getElementById('performance').readyState>0")
        return p
    p=openPage()
    clk=p.click;ev=p.evaluate;wait=lambda t:until(p,t)
    def view(n):clk('[data-page='+n+']')
    def snap(n):p.screenshot(path=str(Q/(n+'.png')),full_page=True)
    snap('scene')
    assert ev("lines.length===26 && cast.length===20 && pairs.length===280 && idx===0")
    clk('#playScene');wait('performanceAudio.currentTime>.2')
    clk('#playScene');wait('performanceAudio.paused')
    clk('#cue5');wait('idx===5&&!performanceAudio.paused')
    assert p.inner_text('#who')=='Emma'
    clk('#lineOnly');wait("current==='line-6' && audio.currentTime>0 && performanceAudio.paused")
    p.keyboard.press('Escape'); wait("current===''")
    p.select_option('#casting','retake')
    assert ev("state.casting[lines[5].take]==='retake'") and p.inner_text('#count').startswith('1 of 26')
    clk('#restart');wait('idx===0&&!performanceAudio.paused')
    assert ev("$('casting').value===''")
    clk('#tour');wait("view==='room' && performanceAudio.paused")
    assert ev("state.queue==='quick'&&state.pair==='Eleanor/demo'")
    snap('compare')
    for button in ['#pA','#pB','#anchor','#repeat']:
        clk(button);wait("!audio.paused && audio.currentTime>0");clk('#stop')
    clk('#both');wait("queue.length===1&&audio.currentTime>.05")
    d=ev("current")
    ev("audio.currentTime=audio.duration-.08")
    wait("!audio.paused&&queue.length===0&&current!==''&&current!=="+json.dumps(d))
    clk('#stop');clk('#showText');assert p.is_hidden('#words');clk('#showText')
    clk('[data-vote=A]');clk('#reveal');assert p.locator('#information .info').count()==3
    p.select_option('#identity','yes');p.check('#mistake');p.fill('#detail','Word choice <tag> & "punctuation"')
    clk('#unrated');assert ev("state.pair==='James/math'")
    clk('#prev');assert ev("$('detail').value.includes('<tag>') && $('mistake').checked")
    p.reload();wait("!performanceAudio.paused || $('story').hidden===false");view('room')
    assert ev("$('detail').value.includes('<tag>') && state.scores[state.pair].beforeReveal===true")
    with p.expect_download() as download:clk('#export')
    review=Q/'synthetic-review.json';download.value.save_as(review)
    p.select_option('#queue','review')
    assert ev("flags(state.pair).length>0")
    p.select_option('#actor','Felix');p.select_option('#mode','code')
    assert 'wall_height' in p.inner_text('#formula')
    view('cast')
    assert p.locator('[data-scene]').count()==20
    snap('cast')
    for who in ev("cast.map(a=>a.id)"):
        clk('[data-hear='+who+']')
        wait('audio.currentTime>0&&!audio.paused')
        assert ev("current")==who+'/anchor.plain'
        clk('#stop')
    clk('[data-scene=Grace]');wait("view==='story'&&current==='line-23'&&$('who').textContent==='Grace'&&audio.currentTime>.01")
    assert ev("(()=>{const it=$('cue22'),li=$('transcript');return it.offsetTop>=li.scrollTop && it.offsetTop+it.offsetHeight<=li.scrollTop+li.clientHeight+1;})()")
    view('grid');assert p.locator('.cell').count()==280
    snap('grid')
    clk('[data-key="Noah/seminar"]')
    assert ev("state.pair==='Noah/seminar'&&view==='room'")
    view('timing')
    for actor in ev("cast.map(a=>a.id)"):
        p.select_option('#timerActor',actor)
        assert p.is_visible('#timingWarning')==(actor=='Edmund')
        times=[]
        for btn in ('shortGap','longGap','natural'):
            clk('#'+btn);wait('audio.currentTime>0 && audio.readyState>=2 && !audio.paused')
            times.append(ev('audio.duration'));clk('#stop')
        assert abs(times[1]-times[0]-2.5)<.004,(actor,times)
    p.select_option('#timerActor','Eleanor');snap('timing')
    print('PASS scene seek, speaker jump, replay, A/B, score, reveal, reload, 20 common samples, 60 timing controls, coverage',flush=True)
    for width in [1440,1024,910,825,768,525,400,360,320]:
        p.set_viewport_size({'width':width,'height':830})
        for page in ('story','room','cast','grid','timing','notes'):
            view(page)
            excess=ev('document.documentElement.scrollWidth-innerWidth')
            if excess>1:errors.append((width,page,excess))
            if width==400 and page in ('story','room'):snap('mobile-'+page)
    second=openPage()
    second.set_input_files('#upload',review)
    until(second,"view==='room'&&state.pair==='Eleanor/demo'&&$('detail').value.includes('<tag>')")
    assert second.evaluate("document.querySelector('[data-vote=A]').getAttribute('aria-pressed')")== 'true'
    assert second.evaluate("values()")==json.loads(review.read_text())
    fake=json.loads(review.read_text());fake['study']='not-this-study'
    second.set_input_files('#upload',dict(name='invalid.json',mimeType='application/json',buffer=json.dumps(fake).encode()))
    until(second,"!$('error').hidden")
    assert second.evaluate('values()')==json.loads(review.read_text())
    second.click('#undo');assert second.inner_text('#count').startswith('0 of')
    p.close();second.close();b.close()
print('Errors',errors)
assert not errors,errors
print('PASS offline, widths 320–1440, portable review restore, reject wrong study, undo rating')
