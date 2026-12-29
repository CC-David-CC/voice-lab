"""Build two isolated thinking intervals from the same pair of synthetic question recordings."""
import array,math,sys,wave
from pathlib import Path
from spec import load,dump,digest,require,fingerprint,words
from analysis import table
from listening import floatwave

def prepare(f,first):
    y=floatwave(f)
    n=240
    env=[math.sqrt(math.sumprod(z,z)/len(z)) for z in (y[i:i+n] for i in range(0,len(y),n))]
    voiced=[i for i,e in enumerate(env) if e>=max(.0015,max(env)*.013)]
    require(len(voiced)>15,'empty cue')
    # Remove only quiet frames adjacent to the new gap. Retain the rest for both conditions.
    low=0 if first else voiced[0]*n
    high=min(len(y),(voiced[-1]+1)*n) if first else len(y)
    a=y[low:high]
    peak=max(abs(max(a)),abs(min(a)))
    gain=min(.085/math.sqrt(math.sumprod(a,a)/len(a)),.87/peak)
    for j in range(96):
        if first:a[-j-1]*=j/96
        else:a[j]*=j/96
    pcm=array.array('h',(round(gain*x*32767) for x in a))
    if sys.byteorder!='little':pcm.byteswap()
    return pcm.tobytes(),low,high

def main(r,d):
    report=[]
    heard=load(r/'logs/timing.json')
    plan=load(r/'plan.json')
    parent=fingerprint(load(r/'provenance.json'))
    for a in plan['cast']:
        k=a['id']; pieces=[];log=dict(actor=k)
        for j in (1,2):
            file='cues/'+k+'-'+str(j)+'.wav'
            clip=r/file
            meta=load(clip.with_suffix('.json'))
            require(meta['parent']==parent and meta['voice']==k and meta['position']==j and digest(clip)==meta['sha256'],'cue provenance')
            data,lo,hi=prepare(clip,j==1)
            pieces.append(data)
            log.update({f'cue{j}':meta['words'],f'transcript{j}':heard[file]['heard'],f'match{j}':words(meta['words'])==words(heard[file]['heard']),
                        f'source{j}':meta['sha256'],f'start{j}':lo,f'end{j}':hi})
        require(' '.join((log['cue1'],log['cue2']))==next(t['phrased'] for t in plan['course']['tests'] if t['id']=='socratic'),'cue text')
        for label,frames in [('brief',12000),('think',72000)]:
            f=d/'Audio'/k/('interval.'+label+'.wav')
            pcm=pieces[0]+bytes(frames*2)+pieces[1]
            with wave.open(str(f),'wb') as x:
                x.setparams((1,2,24000,0,'NONE','not compressed'));x.writeframes(pcm)
            with wave.open(str(f),'rb') as x:
                require(x.getparams()[:3]==(1,2,24000) and x.readframes(x.getnframes())==pcm,'round trip')
            log[label+'Hash']=digest(f)
            log[label+'Frames']=frames
        report.append(log)
    table(d/'Evidence/timing.csv',report)
    print('Timing pairs',len(report),'screen differences',[(z['actor'],j,z[f'transcript{j}']) for z in report for j in (1,2) if not z[f'match{j}']])
    return report
if __name__=='__main__':main(Path(sys.argv[1]),Path(sys.argv[2]))
