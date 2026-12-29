"""Versioned input and take identifiers. Pure standard library, no GPU required."""
from pathlib import Path
import hashlib, json, re

def load(p):
    return json.loads(Path(p).read_text(encoding='utf-8'))

def digest(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def fingerprint(obj):
    return hashlib.sha256(json.dumps(obj,sort_keys=True,separators=(',',':')).encode()).hexdigest()

def dump(p,obj):
    p=Path(p)
    tmp=p.with_suffix(p.suffix+'.writing')
    tmp.write_text(json.dumps(obj,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    tmp.replace(p)

def require(ok,why):
    if not ok: raise ValueError(why)

def words(line):
    return re.findall(r"[\w']+",line.casefold())

def identifier(s):
    require(isinstance(s,str) and re.fullmatch(r'[A-Za-z][A-Za-z0-9_-]{0,47}',s),'unsafe ID '+repr(s))
    return s

def build(cfg='config'):
    d=Path(cfg)
    cur,extra,course=[load(d/f) for f in ('installed.json','candidates.json','studio.json')]
    require(course['schema']==1 and course['language']=='English','pilot supports English schema 1')
    require(isinstance(course['width'],int) and 1<=course['width']<=16,'invalid batch size')
    require(isinstance(course['seed'],int) and 0<=course['seed']<2**31,'seed')
    identifier(course['id'])
    cast=[dict(s,status='saved',rev=1) for s in cur['voices']]
    for a in extra['designs']:
        require(a['id'].startswith('U_') and a['language']=='English' and a['brief'].strip(),'invalid audition')
        cast.append(dict(id=a['id'][2:],role=a['role'],reference=a['id'],status='candidate',brief=a['brief'],rev=1))
    ids=[identifier(v['id']) for v in cast]
    require(ids and len(set(i.casefold() for i in ids))==len(ids),'empty or duplicate cast')
    for v in cast:
        identifier(v['reference'])
        if v.get('tone'):
            identifier(v['tone'])
            require(0<=v['blend']<=1,'invalid blend')
    used={'anchor'}
    base=course['common']
    require(0<len(words(base))<=45 and len(base)<=340,'anchor too long or empty')
    scripts=[('anchor','plain',base),('anchor','repeat',base)]
    for v in course['tests']:
        key=identifier(v['id'])
        require(key.casefold() not in used,'duplicate test')
        used.add(key.casefold())
        x,y=v['plain'],v['phrased']
        require(v['listen'].strip() and v['name'].strip() and v['topic'].strip(),'missing listening instructions')
        require(x!=y and words(x)==words(y),key+' needs two readings of exactly the same words')
        require(0<len(words(x))<=45 and max(len(x),len(y))<=340,'split long text')
        require(v['critical'] and all(' '.join(words(w)) in ' '.join(words(x)) for w in v['critical']),key+' check key terms')
        scripts.extend([(key,'plain',x),(key,'phrased',y),(key,'repeat',x)])
    batches=[]
    for mode,variant,line in scripts:
        for i in range(0,len(ids),course['width']):
            seed=int(fingerprint([course['seed'],mode,variant=='repeat',i])[:8],16)
            batches.append(dict(mode=mode,variant=variant,seed=seed,text=line,voices=ids[i:i+course['width']]))
    return dict(schema=1,course=course,cast=cast,settings=dict(cur['settings'],max_new_tokens=284),
                candidateDigest=fingerprint(extra),batches=batches)

def take(actor,mode,variant):
    return f"{actor}/{mode}.{variant}"

if __name__=='__main__':
    s=build()
    print(len(s['cast']),'actors,',len(s['course']['tests']),'tests,',len(s['batches']),'batches,',
          sum(len(b['voices']) for b in s['batches']),'takes. Protocol',fingerprint(s))
