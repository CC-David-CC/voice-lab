"""Run only through the studio GPU guard. Record a complete experiment with exact batch membership."""
import sys, os, time, subprocess, shutil, platform, importlib.metadata
from pathlib import Path
from spec import load, digest, fingerprint, dump, require, build, take, words
sys.path.insert(0, str(Path('scripts').resolve()))
from design import load as model_load, rng, sf, np, torch
from read import prompt
from scipy.signal import resample_poly

def guard():
    require(shutil.disk_usage('.').free>4*1024**3,'less than 4 GiB free, stopping')
    apps=subprocess.check_output(['nvidia-smi','-i','0','--query-compute-apps=pid','--format=csv,noheader,nounits'],text=True)
    require(not set(apps.split())-{str(os.getpid())},'GPU now shared, stopping before next batch')

def checkpoint(path,record):
    if path.exists():
        require(load(path)==record,f'input revision changed at {path}. Start a fresh experiment')
    else:dump(path,record)

def provenance(plan):
    assets={}
    for v in plan['cast']:
        for key in (v['reference'],v.get('tone')):
            if not key:continue
            d=Path('samples')/key
            meta=load(d/'reference.json')
            require(meta['sha256']==digest(d/'reference.wav'),str(d))
            assets[key]=dict(audio=meta['sha256'],metadata=digest(d/'reference.json'))
    models={k:{f:m[f] for f in ('id','sha')} for k in ('Base','VoiceDesign','ASR') for m in [load('manifests/'+k+'.json')]}
    src={str(f):digest(f) for f in [Path('scripts/read.py'),Path('scripts/design.py'),Path('tools/spec.py'),Path(__file__),Path('work'),Path('environment')]}
    pkg={k:importlib.metadata.version(k) for k in ['torch','qwen-tts','transformers','numpy','soundfile','scipy']}
    return dict(protocol=fingerprint(plan),models=models,assets=assets,src=src,python=platform.python_version(),
                packages=pkg,cuda=torch.version.cuda,device=torch.cuda.get_device_name(0),dtype='bfloat16',attention='sdpa')

@torch.inference_mode()
def main(start=0,stop=None):
    guard()
    plan=build()
    checkpoint(Path('plan.json'),plan)
    meta=provenance(plan)
    checkpoint(Path('provenance.json'),meta)
    experiment=fingerprint(meta)
    out=Path('raw')
    out.mkdir(exist_ok=True)
    model=model_load('Base')
    cache={}
    refs={v['id']:prompt(model,v,cache) for v in plan['cast']}
    cache.clear()
    base=model.model
    ids=list(refs)
    for i,b in enumerate(plan['batches']):
        if i<start or (stop is not None and i>=stop):continue
        guard()
        targets=[out/(take(k,b['mode'],b['variant'])+'.wav') for k in b['voices']]
        for p in targets:
            p.parent.mkdir(exist_ok=True)
            j=p.with_suffix('.json')
            if p.exists() or j.exists():
                require(j.is_file() and p.is_file() and load(j)['experiment']==experiment and load(j)['index']==i and load(j)['sha256']==digest(p),f'incomplete or changed take {p}')
        if all(p.exists() for p in targets):continue
        rng(b['seed'])
        t=time.monotonic()
        torch.cuda.reset_peak_memory_stats()
        waves,sr=model.generate_voice_clone(text=[b['text']]*len(targets),language=[plan['course']['language']]*len(targets),
                        voice_clone_prompt=[refs[k] for k in b['voices']],**plan['settings'])
        torch.cuda.synchronize()
        elapsed=round(time.monotonic()-t,3)
        peak=round(torch.cuda.max_memory_allocated()/2**20,2)
        require(len(waves)==len(targets) and sr==24000,'wave count or sample rate')
        for slot,(p,x) in enumerate(zip(targets,waves,strict=True)):
            if p.exists():continue
            y=np.asarray(x,dtype=np.float32).reshape(-1)
            require(np.isfinite(y).all() and .3<len(y)/sr<29 and np.max(np.abs(y))>.002,'bad take '+str(p))
            # These model features only compare original, synthetic performances within this set.
            rate=base.speaker_encoder_sample_rate
            v=base.extract_speaker_embedding(audio=resample_poly(y,rate,sr),sr=rate)
            vec=torch.nn.functional.normalize(v.flatten().float(),dim=0).cpu().numpy()
            require(np.isfinite(vec).all() and np.linalg.norm(vec)>.99,'no usable features')
            f=p.with_suffix('.partial')
            sf.write(f,y,sr,format='WAV',subtype='FLOAT')
            f.replace(p)
            dump(p.with_suffix('.json'),dict(actor=b['voices'][slot],index=i,slot=slot,experiment=experiment,
                 sha256=digest(p),seconds=round(len(y)/sr,5),rate=sr,samplePeak=round(float(np.max(np.abs(y))),6),
                 batchSeconds=elapsed,batchPeakMiB=peak,feature=np.round(vec.astype(float),6).tolist()))
        print('Batch',i+1,'/',len(plan['batches']),b['mode'],b['variant'],'slot 1',b['voices'][0],elapsed,'sec, duration',
              round(min(map(len,waves))/sr,2),round(max(map(len,waves))/sr,2),'s',flush=True)
if __name__=='__main__':main(*(int(a) for a in sys.argv[1:]))
