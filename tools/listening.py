"""Create listening copies. Only constant gain is applied to the original speech."""
from array import array
import os, math, sys, struct, wave, subprocess, json
from pathlib import Path
from spec import require,digest,load,dump,take

def floatwave(path):
    b=path.read_bytes()
    require(b[:4]==b'RIFF' and b[8:12]==b'WAVE','not RIFF')
    i=12; fmt=None; y=None
    while i+8<=len(b):
        h,n=struct.unpack_from('<4sI',b,i)
        i+=8
        require(i+n<=len(b),'truncated RIFF chunk')
        if h==b'fmt ':fmt=struct.unpack_from('<HHIIHH',b,i)
        if h==b'data':
            y=array('f')
            y.frombytes(b[i:i+n])
            if sys.byteorder!='little': y.byteswap()
        i+=n+(n%2)
    require(fmt==(3,1,24000,96000,4,32) and y and 7200<len(y)<696000,'need mono 24 kHz float wave')
    return y

def convert(p,dst):
    key=digest(p)
    require(load(p.with_suffix('.json'))['sha256']==key,'source changed')
    dst.parent.mkdir(parents=True,exist_ok=True)
    y=floatwave(p)
    peak=max(abs(max(y)),abs(min(y)))
    rms=math.sqrt(math.sumprod(y,y)/len(y))
    require(math.isfinite(rms) and rms>.00001 and peak>0,'empty or non-finite recording')
    gain=min(.085/rms,.87/peak)
    v=array('h',(round(s*gain*32767) for s in y))
    step=math.ceil(len(v)/100)
    bars=[max(abs(max(v[i:i+step])),abs(min(v[i:i+step]))) for i in range(0,len(v),step)]
    mx=max(bars)
    if sys.byteorder!='little':v.byteswap()
    tmp=dst.with_suffix('.part')
    with wave.open(str(tmp),'wb') as o:
        o.setparams((1,2,24000,0,'NONE','not compressed'))
        o.writeframes(v.tobytes())
    tmp.replace(dst)
    return dict(source=key,wav=digest(dst),seconds=round(len(v)/24000,4),gain=round(gain,5),
                bars=[round(100*(b/mx)**.59) for b in bars])

def copies(r,d):
    plan=load(r/'plan.json')
    cache=r/'listening.json'
    result=load(cache) if cache.exists() else {}
    count=0
    for b in plan['batches']:
        for v in b['voices']:
            name=take(v,b['mode'],b['variant'])
            f=r/'raw'/(name+'.wav')
            if not f.exists():continue
            out=d/'Audio'/(name+'.wav')
            z=result.get(name)
            if z and z['source']==digest(f) and out.exists() and z['wav']==digest(out):continue
            result[name]=convert(f,out)
            count+=1
    dump(cache,result)
    print(count,'new listening copies,',len(result),'total')
    return result

def reel(r,d):
    plan=load(r/'plan.json')
    chapters=[]; samples=bytearray()
    for a in plan['cast']:
        with wave.open(str(d/'Audio'/a['id']/'anchor.plain.wav'),'rb') as x:
            require(x.getparams()[:3]==(1,2,24000),'format changed')
            at=len(samples)/48000
            chapters.append(f"{int(at//60):02d}:{at%60:05.2f}   {a['id']:<13} {a['status']:<11} {a['role']}")
            samples.extend(x.readframes(x.getnframes()))
            samples.extend(bytes(29760))
    cmd=['ffmpeg','-nostdin','-loglevel','error','-y','-f','s16le','-ar','24000','-ac','1','-i','pipe:0',
         '-c:a','libmp3lame','-b:a','112k','-metadata','title=University auditions','-metadata','artist=Voice Lab',
         str(d/'Meet the cast.mp3')]
    subprocess.run(cmd,input=bytes(samples),check=True)
    (d/'Meet the cast.txt').write_text('Voice Lab    /    Common reading in cast order\n\n'+plan['course']['common']+'\n\n'+'\n'.join(chapters)+'\n')
    print('Cast reel',round(len(samples)/48000,2),'seconds')
if __name__=='__main__':
    r=Path(sys.argv[1]); d=Path(sys.argv[2])
    copies(r,d);reel(r,d)
