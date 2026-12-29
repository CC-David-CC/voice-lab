"""Design an original voice entirely from text. Only generated references will be used."""
import json,os,random,sys,time,hashlib,subprocess
from pathlib import Path
import numpy as np
import soundfile as sf
import torch
from qwen_tts import Qwen3TTSModel
def clock():return round(time.monotonic()-start,2)
def rng(seed):
    random.seed(seed);np.random.seed(seed);torch.manual_seed(seed);torch.cuda.manual_seed_all(seed)
def read_conf(p):return json.loads(Path(p).read_bytes())
def load(name):
    t=time.monotonic()
    model=Qwen3TTSModel.from_pretrained(str(Path('models',name).resolve()),device_map='cuda:0',dtype=torch.bfloat16,attn_implementation='sdpa',local_files_only=True)
    model.model.eval()
    print(name,'loaded in',round(time.monotonic()-t,2),'seconds',torch.cuda.get_device_name(0),torch.__version__,flush=True)
    return model
def save(path,x,sr):
    y=np.asarray(x,np.float32).reshape(-1)
    assert np.isfinite(y).all() and len(y)>sr*.18 and abs(y).max()>.005
    path.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    if path.exists():raise FileExistsError(path)
    sf.write(path,y,sr,subtype='FLOAT')
    return dict(rate=int(sr),peak=round(float(np.max(np.abs(y))),4),seconds=round(len(y)/sr,4),sha256=hashlib.sha256(path.read_bytes()).hexdigest())
def jwrite(path,v):path.write_text(json.dumps(v,ensure_ascii=False,indent=2)+'\n')
if __name__=='__main__':
    start=time.monotonic()
    cfg=read_conf(sys.argv[1] if len(sys.argv)>1 else 'scripts/audition.json')
    voice=load('VoiceDesign')
    batch=int(os.environ.get('N_DESIGN','3'))
    items=cfg['designs']
    with torch.inference_mode():
        for j in range(0,len(items),batch):
            group=items[j:j+batch]
            ids=[d['id'] for d in group]; prompts=[d['brief'] for d in group]
            if all(Path('samples',d['id'],'reference.json').is_file() for d in group):continue
            seed=sum(d['seed'] for d in group)
            rng(seed)
            lines=[d.get('reference',cfg['reference']) for d in group]
            params=dict(temperature=.82,top_p=.98,subtalker_temperature=.84,subtalker_top_p=.97,max_new_tokens=247,non_streaming_mode=True)
            params.update(cfg.get('params',{}))
            print('Generating',ids,'at',clock(),flush=True)
            t=time.monotonic()
            waves,rate=voice.generate_voice_design(text=lines,language=[d.get('language','English') for d in group],instruct=prompts,**params)
            for slot,(x,identifier,line) in enumerate(zip(waves,ids,lines,strict=True)):
                out=Path('samples',identifier)
                if (out/'reference.json').is_file():continue
                measures=save(out/'reference.wav',x,rate)
                jwrite(out/'reference.json',dict(voice=identifier,modelRevision=read_conf('manifests/VoiceDesign.json')['sha'],batchSeed=seed,slot=slot,ids=ids,prompts=prompts,language=group[slot].get('language','English'),text=line,params=params,**measures))
                print(identifier,measures['seconds'],'s',measures['peak'],'peak',flush=True)
            print('Batch walltime',round(time.monotonic()-t,2),'GPU peak',round(torch.cuda.max_memory_allocated()/2**30,2),'GiB')
