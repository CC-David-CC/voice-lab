"""Record individual lines of an original conversation. Direction notes stay off mic."""
from record import guard,provenance,model_load,prompt,torch,rng,sf,np
from spec import load,require,dump,identifier,digest,fingerprint,build
from pathlib import Path
import sys

@torch.inference_mode()
def main(cfg):
    guard()
    plan=build()
    require(plan==load('plan.json'),'protocol change')
    script=load(cfg)
    require(script['language']==plan['course']['language'],'unsupported language')
    out=Path('scenes')/identifier(script['id'])
    out.mkdir(parents=True,exist_ok=True)
    actors={a['id']:a for a in plan['cast']}
    lines=[x for part in script['chapters'] for x in part['lines']]
    for actor,role,direction,text,gap in lines:
        require(actor in actors and role and direction and 0<len(text.split())<=45 and len(text)<=340 and 0<=gap<=30,'invalid cue')
    width=script['width']
    require(1<=width<=10,'batch width')
    meta=load('provenance.json')
    require(provenance(plan)['assets']==meta['assets'],'asset change')
    source=dict(script=script,parent=fingerprint(meta),renderer=digest(__file__),settings=plan['settings'])
    if (out/'source.json').exists():require(load(out/'source.json')==source,'use a fresh script revision')
    else:dump(out/'source.json',source)
    m=model_load('Base')
    cache={}
    refs={v:prompt(m,actors[v],cache) for v in sorted({r[0] for r in lines})}
    ids=sorted(range(len(lines)),key=lambda i:-len(lines[i][3]))
    for cut in ['a','b']:
        for b in range(0,len(ids),width):
            guard()
            group=ids[b:b+width]
            seed=int(fingerprint([script['seed'],cut,group])[:8],16)
            dest=[out/f'{i+1:02d}{cut}.wav' for i in group]
            for p in dest:
                if p.exists():require(digest(p)==load(p.with_suffix('.json'))['sha256'],'changed take')
            if all(p.exists() for p in dest):continue
            rng(seed)
            wav,sr=m.generate_voice_clone(text=[lines[i][3] for i in group],language=[script['language']]*len(group),
                voice_clone_prompt=[refs[lines[i][0]] for i in group],**plan['settings'])
            for slot,(idx,p,y) in enumerate(zip(group,dest,wav,strict=True)):
                if p.exists():continue
                y=np.asarray(y,dtype=np.float32).flatten()
                require(np.isfinite(y).all() and sr==24000 and .6<len(y)/sr<22 and .001<np.max(np.abs(y))<1.5,'bad take '+p.name)
                with p.open('xb') as f:sf.write(f,y,sr,format='WAV',subtype='FLOAT')
                dump(p.with_suffix('.json'),dict(actor=lines[idx][0],text=lines[idx][3],line=idx+1,cut=cut,seed=seed,
                   batch=[k+1 for k in group],slot=slot,source=fingerprint(source),sha256=digest(p)))
            print(cut,b,group,flush=True)
if __name__=='__main__':main(sys.argv[1])
