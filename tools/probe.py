"""Sensitivity check. Hold out all takes of the target passage simultaneously."""
from pathlib import Path
import math,sys,collections
from spec import load,require,dump
from analysis import table
def avg(a):
    y=[sum(row)/len(row) for row in zip(*a,strict=True)]
    norm=math.hypot(*y)
    return [i/norm for i in y]
def test(root,out):
    plan=load(root/'plan.json')
    actors=[a['id'] for a in plan['cast']]
    tasks=[a['id'] for a in plan['course']['tests']]
    runs={f'{a}/{m}.{v}':load(root/'raw'/a/(m+'.'+v+'.json'))['feature'] for a in actors for m in tasks+['anchor'] for v in ('plain','phrased','repeat') if m!='anchor' or v!='phrased'}
    def vec(a,m,v):return runs[f'{a}/{m}.{v}']
    require(len(tasks)>1,'holdouts need multiple texts')
    scores=[];sampler=collections.Counter()
    for m in tasks:
        # No alternative seed or rendering of this task enters the held-out prototype.
        systems={
          'first':{a:vec(a,'anchor','plain') for a in actors},
          'second':{a:vec(a,'anchor','repeat') for a in actors},
          'average':{a:avg([vec(a,'anchor',v) for v in ('plain','repeat')]) for a in actors},
          'heldOut':{a:avg([vec(a,t,'plain') for t in tasks if t!=m]) for a in actors}}
        # Rotate the next 1, 3 or 5 available texts in the declared curriculum, wrapping at the end.
        # These sweeps are exploratory, not held-out validation of a chosen threshold.
        for size in (1,3,5):
            group=[tasks[(tasks.index(m)+j+1)%len(tasks)] for j in range(min(size,len(tasks)-1))]
            systems['next'+str(size)]={a:avg([vec(a,t,'plain') for t in group]) for a in actors}
        for ref in systems.values():
            for a in actors:
                z=math.hypot(*ref[a])
                ref[a]=[e/z for e in ref[a]]
        for a in actors:
            for v in ('plain','phrased','repeat'):
                x=vec(a,m,v)
                result={label:max(actors,key=lambda k:math.sumprod(x,ref[k])) for label,ref in systems.items()}
                scores.append(dict(actor=a,mode=m,variant=v,**result))
                for label,k in result.items():
                    if k!=a:sampler[label,a,k]+=1
    out.mkdir(exist_ok=True)
    table(out/'sensitivity.csv',scores)
    totals={label:sum(row['actor']!=row[label] for row in scores) for label in systems}
    dump(out/'sensitivity.json',dict(readings=len(scores),exceptions=totals,counts=[list(k)+[v] for k,v in sampler.items()]))
    print(totals)
if __name__=='__main__':test(Path(sys.argv[1]),Path(sys.argv[2]))
