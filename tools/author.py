"""Publish only casting metadata to the author tool. Recorded media are optional."""
from pathlib import Path
import json,shutil,html,re
from spec import load,build,fingerprint,require,dump
ROOT=Path(__file__).resolve().parent.parent

def author(d):
    d=Path(d)
    L=d/'Library'
    L.mkdir(parents=True,exist_ok=True)
    for name in ['author.js','author.css','room.css']:shutil.copyfile(ROOT/'web'/name,L/name)
    catalog=d/'Evidence/catalog.json'
    actors=load(catalog)['voices'] if catalog.is_file() else build(ROOT/'config')['cast']
    scene=d/'Evidence/performance.json'
    lines=load(scene)['lines'] if scene.is_file() else []
    desc=load(ROOT/'config/descriptions.json')
    public=[]
    for a in actors:
        k=a['id']
        tags=dict(id=k,voiceId=a.get('voiceId','voice.'+k.casefold()),revision=a['rev'],brief=a.get('brief') or desc.get(k,a['role']),
                  role=a['role'],status=a['status'],recipe=a.get('recipeHash'),sample=None,part=None)
        if (d/'Audio'/k/'anchor.plain.wav').is_file():tags.update(sample='Audio/'+k+'/anchor.plain.wav')
        for j,line in enumerate(lines,1):
            if line['actor']==k and (d/f'Audio/line-{j}.wav').is_file():
                tags.update(part=f'Audio/line-{j}.wav',character=line['role']);break
        public.append(tags)
    data=dict(actors=public,edition=bool(lines))
    (L/'actors.js').write_text('window.CATALOG='+json.dumps(data,ensure_ascii=True,separators=(',',':'))+';\n')
    shutil.copyfile(ROOT/'web/author.html',d/'Author.html')
    paragraphs=(ROOT/'docs/STUDIO.md').read_text().strip().split('\n\n')
    page=['<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><link rel="stylesheet" href="Library/room.css"><title>Voice Lab · Studio plan</title></head><body><main class="frame"><article class="card prose"><a href="Author.html">Write and cast</a>']
    if lines:page.append(' · <a href="Start%20Here.html">Listening room</a>')
    for t in paragraphs:
        if t.startswith('## '):page.append('<h2>'+html.escape(t[3:])+'</h2>')
        elif t.startswith('# '):page.append('<h1>'+html.escape(t[2:])+'</h1>')
        else:
            for line in t.splitlines():
                page.append('<p>'+re.sub(r'\*\*([^*]+)\*\*',r'<b>\1</b>',html.escape(line))+'</p>')
    (d/'Studio.html').write_text('\n'.join(page)+'</article></main></body></html>')
    from pictures import publish
    publish(d)
    return public

if __name__=='__main__':
    import sys
    print(len(author(sys.argv[1])),'casting profiles')
