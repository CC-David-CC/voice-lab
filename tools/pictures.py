"""Local static vector workshop. Keep user artwork and prompts outside the public tree."""
import json
from pathlib import Path
from shutil import copyfile
from xml.etree import ElementTree as tree
from spec import require, load

ROOT=Path(__file__).resolve().parents[1]
def checked(source):
    require(isinstance(source,str) and 0<len(source)<120000 and '<!' not in source and '<?' not in source,
            'Expected a small SVG without declarations')
    ns='{http://www.w3.org/2000/svg}'
    allowed=set('id width height x y x1 y1 x2 y2 rx ry cx cy r transform opacity fill-opacity stroke-opacity d points fill fill-rule stroke stroke-linecap stroke-linejoin stroke-width stroke-dasharray viewBox'.split())
    tags=set('svg g path polygon polyline ellipse circle rect line'.split())
    root=tree.fromstring(source)
    require(root.tag==ns+'svg' and root.get('viewBox')=='0 0 960 540','Use the 960 × 540 canvas')
    count=0
    for el in root.iter():
        count+=1
        require(count<=800 and el.tag in {ns+t for t in tags},'Unsupported SVG element')
        for k,v in el.attrib.items():
            require(k in allowed and not any(s in v.casefold() for s in ('url','\\',':','/*','&','<','>')), 'Unsupported SVG attribute')
    require(count>1,'Empty SVG')
    return source

def publish(d,illustrations=None):
    data=load(ROOT/'config/art.json')
    lib=d/'Library'
    for ext in ('js','css'):copyfile(ROOT/f'web/art.{ext}',lib/f'art.{ext}')
    copyfile(ROOT/'web/art.html',d/'Art.html')
    pictures=d/'Illustrations'
    pictures.mkdir(exist_ok=True)
    for p in data['presets']:
        name=p['id']
        for suffix in ('svg','anicraft'):
            file=name+'.'+suffix
            if illustrations and (illustrations/file).is_file():
                copyfile(illustrations/file,pictures/file)
        if (pictures/(name+'.svg')).is_file():
            p['source']=checked((pictures/(name+'.svg')).read_text())
        p['project']=(pictures/(name+'.anicraft')).is_file()
    if illustrations and (illustrations/'C-original.svg').is_file():
        copyfile(illustrations/'C-original.svg',pictures/'C-original.svg')
    if (pictures/'C-original.svg').is_file():
        data['reference']=checked((pictures/'C-original.svg').read_text())
    for movie in ('Light.mp4','Light.anicraft','Light.vtt','Light.webm'):
        if illustrations and (illustrations/movie).is_file():copyfile(illustrations/movie,pictures/movie)
    if all((pictures/m).is_file() for m in ['Light.mp4','Light.webm','Light.anicraft']):
        data['movie']=True
    (lib/'art-data.js').write_text('window.ART='+json.dumps(data,ensure_ascii=True)+';\n')

if __name__=='__main__':
    import sys
    publish(Path(sys.argv[1]),Path(sys.argv[2]) if len(sys.argv)>2 else None)
