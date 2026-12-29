"""Isolated timing experiment. Split one exercise at a known question boundary."""
from record import *
from spec import *
from design import load as model_load
from pathlib import Path

@torch.inference_mode()
def main():
    guard()
    plan=build()
    require(plan==load('plan.json'),'plan was changed')
    p=next(x for x in plan['course']['tests'] if x['id']=='socratic')
    cues=[s+'?' for s in map(str.strip,p['phrased'].split('?')) if s]
    require(len(cues)==2 and ' '.join(cues)==p['phrased'],'need exactly two questions')
    actors={a['id']:a for a in plan['cast']}
    samples=Path('cues')
    samples.mkdir(exist_ok=True)
    m=model_load('Base')
    cache={}
    meta=provenance(plan)
    require(meta['assets']==load('provenance.json')['assets'],'reference revision changed')
    voices={k:prompt(m,v,cache) for k,v in actors.items()}
    settings=dict(plan['settings'],max_new_tokens=156)
    for j,line in enumerate(cues):
        for b in [b for b in plan['batches'] if b['mode']=='socratic' and b['variant']=='phrased']:
            guard()
            names=b['voices']
            seed=(b['seed']+j*25117+17)%2**32
            rng(seed)
            waves,sr=m.generate_voice_clone(text=[line]*len(names),language=['English']*len(names),
                voice_clone_prompt=[voices[k] for k in names],**settings)
            for i,(k,y) in enumerate(zip(names,waves,strict=True)):
                y=np.asarray(y,dtype=np.float32).flatten()
                require(np.isfinite(y).all() and sr==24000 and .55<len(y)/sr<12 and .001<np.max(np.abs(y))<1.5,'bad cue '+k)
                f=samples/f'{k}-{j+1}.wav'
                with f.open('xb') as fp:sf.write(fp,y,sr,format='WAV',subtype='FLOAT')
                dump(f.with_suffix('.json'),dict(voice=k,words=line,position=j+1,seed=seed,batch=names,slot=i,
                    parent=fingerprint(load('provenance.json')),settings=settings,source=digest(__file__),sha256=digest(f)))
            print(j+1,line,names,flush=True)
if __name__=='__main__':main()
