"""Offline Whisper screening. Preserve the recognizer's verbatim output."""
import sys,os,time
from pathlib import Path
sys.path.insert(0,str(Path('scripts').resolve()))
from spec import load, build, take, require, digest, fingerprint, dump
from record import guard
import grade
from scipy import signal
import numpy as np

def gaps(y,sr):
    # Only internal quiet intervals 150 ms or longer. Avoid lead/tail padding.
    n=sr//100
    e=np.sqrt(np.mean(y[:len(y)//n*n].reshape(-1,n)**2,axis=1)+1e-12)
    active=np.where(e>=max(.0015,float(e.max())*.013))[0]
    if not len(active):raise ValueError('silent audio')
    spans=np.diff(active)-1
    a=spans[spans>=15]
    return dict(voiceSpan=round((int(active[-1]-active[0])+1)/100,3),
        gaps=len(a),pauseSeconds=round(float(a.sum())/100,3),longestGap=round(max(a.tolist()+[0])/100,3))

def main():
    plan=build()
    meta=load('provenance.json')
    require(plan==load('plan.json') and meta['protocol']==fingerprint(plan),'changed plan')
    out=Path('check')
    out.mkdir(exist_ok=True)
    proof={'model':meta['models']['ASR'],'experiment':fingerprint(meta),
           'grade':digest('scripts/grade.py'),'screen':digest(__file__),'batch':10,'precision':'float16','lang':'en'}
    if (out/'method.json').exists():require(load(out/'method.json')==proof,'changed screening setup')
    else:dump(out/'method.json',proof)
    allkeys=sorted((take(v,b['mode'],b['variant']) for b in plan['batches'] for v in b['voices']))
    guard()
    model,processor=grade.load_asr()
    grade.load_asr=lambda:(model,processor)
    for i in range(0,len(allkeys),10):
        guard()
        dest=out/f'check-{i:04d}.json'
        ps=[Path('raw')/(key+'.wav') for key in allkeys[i:i+10]]
        checksums={str(p):digest(p) for p in ps}
        for p in ps:
            s=load(p.with_suffix('.json'))
            require(s['sha256']==checksums[str(p)] and s['experiment']==proof['experiment'],'mismatched audio')
        if dest.exists():
            require({f:d['sha256'] for f,d in load(dest).items()}==checksums,'changed take under saved transcript')
            continue
        z=grade.grade(ps,out/'recent.tmp.json',step=10)
        for p in ps:
            y,sr=grade.sf.read(p,dtype='float32')
            z[str(p)].update(gaps(y,sr),sha256=checksums[str(p)])
        dump(dest,z)
        print('Checked',min(i+10,len(allkeys)),len(allkeys),flush=True)
if __name__=='__main__':main()
