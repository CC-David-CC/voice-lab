"""Resolve authored character changes in a real browser and independent SQLite queries."""
from pathlib import Path
import json
import sys
import tempfile
from playwright.sync_api import sync_playwright

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root/'tools'))
from story import connect, index, characters

with tempfile.TemporaryDirectory() as tmp, sync_playwright() as pw:
    db = connect(Path(tmp)/'timeline.db')
    browser = pw.chromium.launch(args=['--disable-gpu','--disable-background-networking'])
    tab = browser.new_page(offline=True,viewport={'width':1400,'height':960})
    tab.set_default_timeout(4500)
    failures = []
    tab.on('pageerror',lambda error: failures.append(str(error)))
    tab.goto((Path(sys.argv[1])/'Author.html').resolve().as_uri())
    tab.click('#sample')
    tab.select_option('#role',index=1)
    tab.select_option('#actor','voice.emma')
    def until(condition):
        for _ in range(90):
            if tab.evaluate(condition):return
            tab.wait_for_timeout(50)
        raise AssertionError(condition)
    def go(i):
        tab.fill('#line',str(i))
        tab.click('#jump')
    def check_states():
        book = tab.evaluate('book')
        rev = index(db,book)
        assert index(db,book) == rev
        for i in range(len(book['passages'])):
            go(i+1)
            state = tab.evaluate('atLine(active,cursor)')
            sql = next(x for x in characters(db,rev,i+1) if x['name']=='Mara')
            for k in ('description','appearance','direction','voice','recipe','revision'):
                assert state[k] == sql['voice_revision' if k=='revision' else k],(k,state,sql)
        return rev
    go(2)
    tab.click('#change')
    tab.fill('#delta-appearance','A folded brass key in her hand.')
    tab.select_option('#delta-voice','voice.eleanor')
    tab.click('#apply')
    first = check_states()
    assert tab.evaluate("atLine(active,0).voice==='voice.emma'&&atLine(active,2).voice==='voice.eleanor'")
    assert 'steadies' in tab.inner_text('#resolved') and 'brass' in tab.inner_text('#resolved')
    assert '0 speaking' in tab.inner_text('#impact')
    q = root/'qa'
    q.mkdir(exist_ok=True)
    tab.screenshot(path=q/'continuity.png',full_page=True)
    with tab.expect_download() as dl: tab.click('#save')
    path = Path(tmp)/'draft.json'
    dl.value.save_as(path)
    tab.reload()
    tab.set_input_files('#source',str(path))
    until("book.roles.length===3")
    tab.select_option('#role',index=1)
    assert check_states()==first
    old = tab.input_value('#manuscript').split('\n\n')
    tab.fill('#manuscript','\n\n'.join([old[1],old[0],old[2]]))
    until("book.passages[0].text.startsWith('“Do')")
    second = check_states()
    assert second!=first
    assert next(r['voice'] for r in characters(db,first,1) if r['name']=='Mara')=='voice.emma'
    assert next(r['voice'] for r in characters(db,second,1) if r['name']=='Mara')=='voice.eleanor'
    tab.fill('#manuscript','\n\n'.join([old[0],old[2]]))
    until("book.passages.length===2")
    assert 'Missing line' in tab.inner_text('#changes')
    try:
        index(db,tab.evaluate('book'))
    except ValueError as exc:
        assert 'Reattach' in str(exc)
    else:
        raise AssertionError('Indexed an unresolved anchor')
    assert db.execute('SELECT count(*) FROM edition').fetchone()[0]==2
    go(1)
    tab.get_by_role('button',name='Attach to line 1').click()
    check_states()
    assert 'Missing line' not in tab.inner_text('#changes')
    with tab.expect_download() as saved:tab.click('#save')
    tab.once('dialog',lambda dialog:dialog.accept())
    last=tab.evaluate('atLine(active,book.passages.length-1)')
    old=tab.evaluate('book.id')
    tab.click('#sequel')
    assert tab.evaluate("book.series.volume===2 && book.text==='' && !book.passages.length")
    assert tab.evaluate('book.series.previous')==old
    tab.select_option('#role',index=1)
    assert tab.evaluate('atLine(active,0)')==last
    assert tab.evaluate('active.changes.length===0')
    print('PASS next volume inherits final character and voice, original book kept separate')
    assert not failures,failures
    db.close()
    browser.close()
    print('PASS independent visual, voice and delivery changes, SQL parity, reopen, reorder, old revision, orphan refusal and reattachment')
