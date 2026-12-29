"""Non-destructive dialogue assembly with controlled intervals and sample-accurate cue list."""
import math,sys,array,subprocess,wave
from pathlib import Path
from itertools import chain
from spec import load,require,digest,dump,fingerprint
from listening import floatwave
from analysis import table,compare

SR=24000
def clean(path):
    y=floatwave(path)
    en=[math.sqrt(math.sumprod(z,z)/len(z)) for z in (y[i:i+240]for i in range(0,len(y),240))]
    active=[i for i,x in enumerate(en) if x>=max(.0015,max(en)*.01)]
    lo=active[0]*240; hi=min(len(y),(active[-1]+1)*240)
    start=max(0,lo-1200);end=min(len(y),hi+2400)
    z=y[start:end]
    g=min(.85/max(abs(max(z)),abs(min(z))),.080/math.sqrt(math.sumprod(y[lo:hi],y[lo:hi])/(hi-lo)))
    for i in range(120):
        z[i]*=i/120;z[-1-i]*=i/120
    a=array.array('h',(round(t*g*32767) for t in z))
    if sys.byteorder!='little':a.byteswap()
    return a.tobytes(),lo-start,end-hi,dict(trimStart=start,trimEnd=len(y)-end,gain=round(g,6))

def ts(frame):
    s,m=divmod(round(1000*frame/SR),1000)
    return f'{s//3600:02d}:{s//60%60:02d}:{s%60:02d}.{m:03d}'

def find(r,spec):
    root=r/'scenes'/spec['id']
    origin=load(root/'source.json')
    require(origin['script']==spec and origin['parent']==fingerprint(load(r/'provenance.json')),'mismatched script or cast')
    for cn,c in enumerate(spec['chapters']):
        for row in c['lines']:yield cn,row

def analyze(r,spec):
    transcripts=load(r/'logs/fold.json')
    root='scenes/'+spec['id']+'/'
    source=fingerprint(load(r/root/'source.json'))
    rows=[]
    for i,(cn,row) in enumerate(find(r,spec),1):
        for cut in 'ab':
            k=f'{i:02d}{cut}'
            path=root+k+'.wav'
            z=load(r/(root+k+'.json'))
            require(z['sha256']==digest(r/path) and z['actor']==row[0] and z['line']==i and z['text']==row[3] and z['source']==source,'wrong take')
            c=transcripts[path]
            diff=compare(row[3],c['heard'],[])
            rows.append(dict(take=k,actor=row[0],text=row[3],direction=row[2],seconds=c['seconds'],lead=c['lead'],tail=c['tail'],heard=c['heard'],match=diff['match'],sha256=z['sha256']))
    return rows

def writeaudio(f,data):
    with wave.open(str(f),'wb') as w:
        w.setparams((1,2,SR,0,'NONE','not compressed'))
        w.writeframes(data)

def assemble(r,d,settings):
    script=load(r/'config/review.json')
    checks=analyze(r,script)
    takes=load(settings)
    require(takes['id']==script['id'] and len(takes['cuts'])*2==len(checks),'selection count')
    root=r/'scenes'/script['id']
    cues=[];notes=[];clipdata=[];captions=['WEBVTT',''];txt=[script['name'].upper(),script['subtitle'],'']
    for i,(cn,row) in enumerate(find(r,script),1):
        a,role,intent,line,gap=row
        cut=takes['cuts'][i-1]
        require(cut in ('a','b'),'invalid cut')
        name=f'{i:02d}{cut}';p=root/(name+'.wav')
        pcm,pre,post,audit=clean(p)
        clipdata.append((a,role,intent,line,gap,cn,pcm,pre,post,name))
        notes.append(dict(take=name,source=digest(p),**audit))
    data=bytearray(round(.25*SR)*2)
    for i,(a,role,intent,line,gap,cn,pcm,pre,post,name) in enumerate(clipdata):
        if not i or cn!=clipdata[i-1][5]:
            txt+=['',script['chapters'][cn]['name'].upper(),'']
        start=len(data)//2
        writeaudio(d/f"Audio/line-{i+1}.wav",pcm)
        data.extend(pcm)
        end=len(data)//2
        if i+1<len(clipdata): gapframes=round(gap*SR)-post-clipdata[i+1][7]
        else:gapframes=round(gap*SR)-post
        require(gapframes>=0,'gap needs room for retained audio edges')
        data.extend(bytes(2*gapframes))
        lineinfo=dict(chapter=cn,actor=a,role=role,text=line,start=round(start/SR,5),end=round(end/SR,5),gap=gap,take=name)
        cues.append(lineinfo)
        notes[i].update(startFrame=start,endFrame=end,preFrames=pre,postFrames=post,insertedFrames=gapframes)
        txt.append(f'{ts(start)[3:8]}   {a}, {role}\\n{line}\\n'.replace('\\n','\n'))
        captions.extend([str(i+1),ts(start)+' --> '+ts(end),a+' — '+line,''])
    export=d/'Evidence'
    table(export/'scene-audit.csv',checks)
    table(export/'scene-edits.csv',notes)
    table(export/'scene-lines.csv',cues)
    record=dict(script=script['id'],title=script['name'],subtitle=script['subtitle'],lines=cues,
        chapters=[c['name'] for c in script['chapters']],seconds=len(data)/(2*SR))
    writeaudio(d/'Audio/performance.wav',data)
    (d/'Performance.vtt').write_text('\n'.join(captions)+'\n')
    (d/'Transcript.txt').write_text('\n'.join(txt)+'\n')
    subprocess.run(['ffmpeg','-nostdin','-loglevel','error','-y','-i',str(d/'Audio/performance.wav'),
       '-af','aresample=48000','-c:a','libmp3lame','-b:a','144k','-metadata','title='+script['name'],'-metadata','artist=Voice Lab',
       str(d/'Performance.mp3')],check=True)
    dump(export/'performance.json',record)
    print('Scene',len(cues),'lines',len({c['actor'] for c in cues}),'actors',record['seconds'],'seconds')
    return record
if __name__=='__main__':assemble(Path(sys.argv[1]),Path(sys.argv[2]),Path(sys.argv[3]))
