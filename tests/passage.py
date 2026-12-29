"""Exercise the optional worker on a synthetic passage only. Check the WAV download."""
import sys,json,tempfile,threading,wave
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
from serve import make_server
cfg=json.loads(Path(sys.argv[2]).expanduser().read_text())
srv=make_server(Path(sys.argv[1]),cfg)
threading.Thread(target=srv.serve_forever,daemon=True).start()
try:
    with sync_playwright() as pw:
        b=pw.chromium.launch(args=['--mute-audio','--disable-gpu'])
        p=b.new_page(viewport={'width':1400,'height':1050})
        calls=[]
        p.on('request',lambda req:calls.append(json.loads(req.post_data)) if req.method=='POST' else None)
        p.goto('http://'+srv.authority+'/Author.html')
        p.click('#sample')
        p.select_option('#actor','voice.eleanor')
        assert not p.is_disabled('#readLine'),p.inner_text('#passageBooth')
        p.click('#readLine')
        p.locator('#readLine:enabled').wait_for(timeout=165000)
        assert p.is_visible('#reading'),p.inner_text('#readStatus')
        assert calls==[dict(actor='Eleanor',brief='At dusk, a line of gold appeared on the library wall.')]
        with p.expect_download() as req:p.click('#saveReading')
        path=ROOT/'qa'/'book-line.wav'
        path.parent.mkdir(exist_ok=True)
        req.value.save_as(path)
        with wave.open(str(path)) as wav:
            assert wav.getframerate()==24000 and wav.getnchannels()==1 and wav.getnframes()>12000
        p.select_option('#actor','voice.beatrice')
        assert not p.is_visible('#reading')
        print('PASS one selected passage, worker playback control, WAV download and stale-take hiding')
        b.close()
finally:srv.shutdown();srv.server_close()
