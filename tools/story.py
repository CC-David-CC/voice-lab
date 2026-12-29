"""Private, revisioned SQLite continuity index. The portable project remains authoritative."""
import json
import re
import sqlite3
from pathlib import Path
from spec import fingerprint, load, require

def connect(path=':memory:'):
    db = sqlite3.connect(path)
    db.row_factory = sqlite3.Row
    db.executescript(Path(__file__).with_name('story.sql').read_text())
    return db

def index(db, book):
    require(book['format'] in ('voice-lab/book-1','voice-lab/book-2'), 'Unexpected project type')
    rev = fingerprint(book)
    def key(value):
        require(isinstance(value,str) and 0 < len(value) <= 64, 'Invalid ID')
        return value
    def values(obj, baseline=False):
        attrs = [obj.get(k, '' if baseline else None) for k in ('description','appearance','direction','voice')]
        require(all(t is None or type(t) is str for t in attrs), 'Invalid character field')
        return (*attrs, obj.get('revision'), obj.get('recipe'))
    parts = [s.strip() for s in re.split(r'\n[ \t]*\n+',book['text']) if s.strip()]
    require(parts == [p['text'] for p in book['passages']], 'Manuscript differs from passages')
    positions = {p['id'] for p in book['passages']}
    with db:
        if db.execute('SELECT 1 FROM edition WHERE revision=?',(rev,)).fetchone():
            return rev
        db.execute('INSERT INTO edition(revision,book_id,title) VALUES (?,?,?)',
                   (rev,key(book['id']),book['title']))
        for r in book['roles']:
            db.execute('INSERT INTO character VALUES (?,?,?,?,?,?,?,?,?,?)',
                       (rev,key(r['id']),r['name'],*values(r,True),r['brief']))
        for i,p in enumerate(book['passages'],1):
            db.execute('INSERT INTO passage VALUES (?,?,?,?,?)',
                       (rev,key(p['id']),i,p['role'] or None,p['text']))
        for r in book['roles']:
            for c in r.get('changes',[]):
                require(c['at'] in positions, 'Reattach or remove the missing change for '+r['name'])
                db.execute('INSERT INTO development VALUES (?,?,?,?,?,?,?,?,?,?)',
                           (rev,key(c['id']),r['id'],c['at'],*values(c)))
    return rev

def characters(db, rev, line):
    rows = db.execute('SELECT * FROM continuity WHERE revision=? AND position=? ORDER BY name',
                      (rev,line)).fetchall()
    require(rows, 'No such line in this revision')
    return [dict(x) for x in rows]

def show(files, db_path, line):
    require(len(files)==1,'Supply one portable book JSON file')
    db = connect(db_path or ':memory:')
    try:
        rev = index(db, load(files[0]))
        result = {'revision':rev}
        if line is not None:
            result['characters'] = characters(db,rev,line)
        print(json.dumps(result,indent=2,ensure_ascii=False))
    finally:
        db.close()
