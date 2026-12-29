"""Check book-scale editing and handoff across three volumes. No recording backend required."""
import json
import sys
import tempfile
from pathlib import Path

from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'tools'))
from story import characters, connect, index

# A repeatable text fixture with 10,000 separately addressable passages.
manuscript = '\n\n'.join(f'On day {i} the lighthouse keeper wrote a new message.' for i in range(1,10001))
assert len(manuscript.split()) == 100000
with tempfile.TemporaryDirectory() as tmp, sync_playwright() as pw:
    db = connect(Path(tmp)/'series.db')
    browser = pw.chromium.launch(args=['--disable-gpu','--disable-background-networking'])
    tab = browser.new_page(offline=True, accept_downloads=True)
    tab.set_default_timeout(9000)
    failures = []
    tab.on('pageerror', lambda e: failures.append(str(e)))
    tab.on('dialog', lambda d: d.accept())
    tab.goto((Path(sys.argv[1])/'Author.html').resolve().as_uri())

    def goto(n):
        tab.fill('#line', str(n))
        tab.click('#jump')
        assert tab.input_value('#line') == str(n)

    def save(n):
        f = Path(tmp)/f'book-{n}.json'
        with tab.expect_download() as result:
            tab.click('#save')
        result.value.save_as(f)
        return f, json.loads(f.read_text())

    tab.set_input_files('#source', dict(name='First.txt', mimeType='text/plain', buffer=manuscript.encode()))
    tab.wait_for_function('book.passages.length===10000')
    tab.select_option('#actor','voice.eleanor')
    goto(9998)
    tab.click('#change')
    tab.fill('#delta-appearance', 'A blue coat')
    tab.select_option('#delta-voice', 'voice.emma')
    tab.click('#apply')
    goto(10000)
    tab.get_by_label('Speaker for line 10000', exact=True).select_option(label='Narrator')
    original, first = save(1)
    assert first['text'] == manuscript and first['passages'][-1]['role'] == first['roles'][0]['id']
    rev = index(db, first)
    assert characters(db, rev, 9997)[0]['voice'] == 'voice.eleanor'
    assert characters(db, rev, 9998)[0]['voice'] == 'voice.emma'
    tab.reload()
    tab.set_input_files('#source', original)
    tab.wait_for_function('book.passages.length===10000')
    goto(10000)
    assert 'blue coat' in tab.inner_text('#resolved')
    prior = first
    for n in (2,3):
        tab.click('#sequel')
        assert tab.input_value('#manuscript') == ''
        assert tab.input_value('#actor') == 'voice.emma'
        assert tab.input_value('#appearance') == ('A blue coat' if n==2 else 'A gold coat')
        tab.fill('#manuscript', f'One morning in volume {n}, a boat arrived.')
        if n == 2:
            tab.fill('#appearance','A gold coat')
        f, draft = save(n)
        assert draft['series']['volume'] == n and draft['series']['id'] == first['id']
        assert draft['series']['previous'] == prior['id'] and draft['id'] != prior['id']
        assert draft['roles'][0]['id'] == first['roles'][0]['id']
        assert not draft['roles'][0]['changes']
        assert characters(db, index(db, draft), 1)[0]['appearance'] == 'A gold coat'
        tab.reload()
        tab.set_input_files('#source', f)
        tab.wait_for_function('v=>book.id===v', arg=draft['id'])
        prior = draft
    assert json.loads(original.read_text()) == first
    assert characters(db,rev,10000)[0]['appearance'] == 'A blue coat'
    assert not failures, failures
    browser.close()
    db.close()
print('PASS 100,000 words, 10,000 passages, late recast, SQLite parity, save and reopen, three independent volumes')
