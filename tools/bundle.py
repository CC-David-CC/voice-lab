"""Assemble a self-contained local reader. No web service, accounts or model required."""
from pathlib import Path
from spec import require,digest,load,fingerprint,dump
import json,shutil,sys
from analysis import audit
from listening import copies,reel
def package(r,d,audio=True):
    require(d.resolve()!=r.resolve() and d.resolve()!=Path.home().resolve(),'use a separate folder')
    web=Path(__file__).resolve().parent.parent/'web'
    lib=d/'Library'
    lib.mkdir(parents=True,exist_ok=True)
    if audio:
        copies(r,d)
        reel(r,d)
    data=audit(r,d)
    from edit import assemble
    from timing import main as timing
    from probe import test as probe
    probe(r,d/'Evidence')
    timings=timing(r,d)
    data['timingChecks']=[v['actor'] for v in timings if not v['match1'] or not v['match2']]
    data['scene']=assemble(r,d,web.parent/'config/edit.json')
    data['id']=fingerprint([data['id'],data['scene'],digest(d/'Audio/performance.wav'),timings])
    dump(d/'Evidence/study.json',dict(schema=1,id=data['id'],voices=[v['id'] for v in data['cast']],tests=[q['id'] for q in data['course']['tests']],takes=[c['take'] for c in data['scene']['lines']]))
    shutil.copyfile(web/'preplan.html',d/'Pre-plan.html')
    for n in ['room.css','room.js']:
        shutil.copyfile(web/n,lib/n)
    (lib/'pilot.js').write_text('window.PILOT='+json.dumps(data,ensure_ascii=True,separators=(',',':'))+';\n')
    shutil.copyfile(web/'index.html',d/'Start Here.html')
    from author import author
    author(d)
    from pictures import publish
    publish(d,r/'illustrations')
    print('Study',data['id'],len(data['clips']),'recordings')
if __name__=='__main__':
    package(Path(sys.argv[1]),Path(sys.argv[2]),'--no-audio' not in sys.argv)
