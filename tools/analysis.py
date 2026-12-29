"""Compute triage signals. Never treat metrics as a release decision."""
import csv,json,re,math,statistics
from pathlib import Path
from spec import load,build,words,require,digest,fingerprint,take,dump

def normalize(text):
    s=text.casefold().strip()
    # Only explicit renderings of expected symbols and units. Leave ambiguous "120" for review.
    for regex,replacement in [
        (r'\b1\s*[:/]\s*20\b','one to twenty'),(r'\b2\.5\b','two point five'),
        (r'\b3\s*m\b','three metres'),(r'\b150\s*mm\b','one hundred and fifty millimetres'),
        (r'\b150\b','one hundred and fifty'),(r'\b20\b','twenty'),(r'\b1\b','one'),(r'\b2\b','two'),
        (r'\b3\b','three'),(r'\bmeters\b','metres'),(r'\bmillimeters\b','millimetres'),
        (r'\bwall_height\b','wall underscore height'),(r'=',' equals ')
    ]:s=re.sub(regex,replacement,s)
    return words(s)

def indexed(q):
    return f" {' '.join(q)} "

def compare(expected,heard,critical):
    a,b=normalize(expected),normalize(heard)
    absent=[k for k in critical if indexed(normalize(k)) not in indexed(b)]
    return dict(verbatim=words(expected)==words(heard),match=a==b,missing=absent)

def values(rows,mode,variant):
    return [a for a in rows if a['mode']==mode and a['variant']==variant]

def summarize(plan,rows):
    modes=[]
    for m in plan['course']['tests']:
        def by(t):return sorted(values(rows,m['id'],t),key=lambda q:q['actor'])
        aa,bb,cc=by('plain'),by('phrased'),by('repeat')
        delta=lambda r0,r1,key:[round(y[key]-x[key],4) for x,y in zip(r0,r1,strict=True)]
        durations=delta(aa,bb,'voiceSpan')
        redraw=delta(aa,cc,'voiceSpan')
        pauses=delta(aa,bb,'pauseSeconds')
        diff=delta(aa,cc,'pauseSeconds')
        median=lambda a:round(statistics.median(a),3)
        modes.append(dict(id=m['id'],name=m['name'],n=len(aa),spanDelta=median(durations),
            repeatAbs=median([abs(t) for t in redraw]),gapDelta=median(pauses),
            repeatGapAbs=median([abs(t) for t in diff]),
            longer=sum(t>0 for t in durations),largerThanRedraw=sum(abs(x)>abs(y) for x,y in zip(durations,redraw)),
            wordChecks=sum(not a['match'] for a in aa+bb+cc),
            criticalChecks=sum(bool(a['missing']) for a in aa+bb+cc),
            voiceChecks=sum(a['closest']!=a['actor'] for a in aa+bb+cc)))
    common=[a for a in rows if a['mode']=='anchor' and a['variant']=='repeat']
    rs=[a for a in rows if a['mode']!='anchor']
    return dict(modes=modes,rows=len(rows),cases=len(rs)//3,actorCount=len(common),anchorsMatched=sum(a['closest']==a['actor'] for a in common),
        minutes=round(sum(a['seconds'] for a in rows)/60,2),verbatim=sum(a['verbatim'] for a in rows),match=sum(a['match'] for a in rows),
        missing=sum(bool(a['missing']) for a in rows),otherVoice=sum(a['closest']!=a['actor'] for a in rs),
        wordsCheckCases=len({(a['mode'],a['actor']) for a in rs if not a['match']}),
        changedCases=len({(a['mode'],a['actor']) for a in rs if a['closest']!=a['actor']}),
        flaggedCases=len({(a['mode'],a['actor']) for a in rs if a['flags']}))

def table(path,rows):
    with path.open('w',encoding='utf-8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]))
        w.writeheader()
        for a in rows:
            r={}
            for k,v in a.items():
                if isinstance(v,(list,dict)):v=json.dumps(v,ensure_ascii=False)
                if isinstance(v,str) and v.lstrip().startswith(('=','+','@','-')):v="'"+v
                r[k]=v
            w.writerow(r)

def audit(r,d):
    plan=load(r/'plan.json')
    meta=load(r/'provenance.json')
    key=fingerprint(meta)
    require(plan==build(r/'config') and fingerprint(plan)==meta['protocol'],'plan mismatch')
    method=load(r/'check/method.json')
    require(method['experiment']==key and method['model']==meta['models']['ASR'],'method mismatch')
    for asset,z in meta['assets'].items():
        p=r/'samples'/asset
        require(digest(p/'reference.wav')==z['audio'] and digest(p/'reference.json')==z['metadata'],'reference mismatch '+asset)
    screen={}
    for f in sorted((r/'check').glob('check-*.json')):
        q=load(f)
        require(not screen.keys()&q.keys(),'duplicate ASR batch')
        screen.update(q)
    copies=load(r/'listening.json')
    expected={take(v,b['mode'],b['variant']) for b in plan['batches'] for v in b['voices']}
    require(set(copies)==expected and set(screen)=={'raw/'+n+'.wav' for n in expected},'missing or extra recordings')
    tests={t['id']:t for t in plan['course']['tests']}
    names=[a['id'] for a in plan['cast']]
    refs={s:load(r/'raw'/s/'anchor.plain.json')['feature'] for s in names}
    alt={s:load(r/'raw'/s/'anchor.repeat.json')['feature'] for s in names}
    rows=[]; clips={}; unique=set(); rawseconds=[]
    for i,b in enumerate(plan['batches']):
        for j,v in enumerate(b['voices']):
            name=take(v,b['mode'],b['variant'])
            f='raw/'+name+'.wav'
            audio=load((r/f).with_suffix('.json'))
            copy=copies[name]
            c=screen[f]
            h=digest(r/f)
            require(audio['actor']==v and audio['experiment']==key and (audio['index'],audio['slot'])==(i,j),name+' take metadata')
            require(audio['sha256']==h==copy['source']==c['sha256'] and copy['wav']==digest(d/'Audio'/(name+'.wav')),name+' hash')
            require(h not in unique,'duplicated source recording '+name)
            unique.add(h)
            require(abs(audio['seconds']-c['seconds'])<.002 and c['rate']==24000 and c['rms']>0 and c['voiceSpan']>0,name+' signal')
            if j==0:rawseconds.append(audio['batchSeconds'])
            reference=alt if b['mode']=='anchor' and b['variant']=='plain' else refs
            scores={k:math.sumprod(audio['feature'],e)/(math.hypot(*audio['feature'])*math.hypot(*e)) for k,e in reference.items()}
            other=max((s,k) for k,s in scores.items() if k!=v) if len(scores)>1 else (0,'')
            owner=max(scores,key=scores.get)
            flags=[]
            task=tests.get(b['mode'],{})
            text=compare(b['text'],c['heard'],task.get('critical',[]))
            if not text['match']:flags.append('key words' if text['missing'] else 'words')
            if v!=owner:flags.append('voice')
            if c['seconds']>=22 or c['seconds']<1 or c['rms']<.002 or c['peak']>=1:flags.append('signal')
            row=dict(actor=v,mode=b['mode'],variant=b['variant'],flags=flags,text=b['text'],heard=c['heard'],**text,
                seconds=c['seconds'],voiceSpan=c['voiceSpan'],pauseSeconds=c['pauseSeconds'],longestGap=c['longestGap'],
                gaps=c['gaps'],wpm=round(60*len(words(b['text']))/c['voiceSpan']),pitchEstimate=c['pitch'][1],
                lead=c['lead'],tail=c['tail'],rawPeak=c['peak'],rms=c['rms'],closest=owner,other=other[1],
                ownScore=round(scores[v],6),margin=round(scores[v]-other[0],6),batch=i,slot=j,seed=b['seed'],source=h,wav=copy['wav'])
            rows.append(row)
            clips[name]={k:row[k] for k in ('flags','heard','missing','seconds','voiceSpan','pauseSeconds','longestGap','wpm','closest','other','margin','wav')}
            clips[name]['bars']=copy['bars']
    report=summarize(plan,rows)
    report['signalFlags']=sum('signal' in a['flags'] for a in rows)
    report['synthesisSeconds']=round(sum(rawseconds),2)
    out=d/'Evidence'
    out.mkdir(exist_ok=True)
    table(out/'readings.csv',rows);table(out/'delivery.csv',report['modes'])
    dump(out/'summary.json',report)
    catalog=[]
    for a in plan['cast']:
        assets={q:meta['assets'][q] for q in [a['reference'],a.get('tone')] if q}
        recipe={k:a.get(k) for k in ('reference','tone','blend')}
        recipeHash=fingerprint([meta['models']['Base'],recipe,assets,meta['src']['scripts/read.py']])
        catalog.append(dict(a,voiceId='voice.'+a['id'].casefold(),recipeHash=recipeHash,assets=assets,origin='synthetic',scope='private audition'))
    dump(out/'catalog.json',dict(schema=1,voices=catalog,models=meta['models'],settings=plan['settings']))
    dump(out/'delivery-tests.json',plan['course'])
    # Blind labels stay stable for a listener. Auditability comes from the audio digest of every take.
    generation=fingerprint([key,[(p,z['wav']) for p,z in sorted(clips.items())]])
    publicCast=[{k:a[k] for k in ('id','role','status','rev','brief') if k in a} for a in plan['cast']]
    return dict(version=1,id=generation,summary=report,cast=publicCast,course=plan['course'],clips=clips)
