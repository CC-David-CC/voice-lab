"""Read the requested film lines from a reusable synthetic narration reference."""
from design import *
from dataclasses import replace
import math, re, gc
def custom_prompt(model,name,cache):
    if name in cache:return cache[name]
    if not re.fullmatch('[A-Za-z0-9_-]+',name):raise ValueError(name)
    path=Path('samples',name)
    meta=read_conf(path/'reference.json')
    src=path/'reference.wav'
    assert hashlib.sha256(src.read_bytes()).hexdigest()==meta['sha256']
    wave,rate=sf.read(src,dtype='float32')
    assert 1.0<len(wave)/rate<24 and np.isfinite(wave).all()
    ref_item,=model.create_voice_clone_prompt(ref_audio=(wave,rate),ref_text=meta['text'],x_vector_only_mode=False)
    cache[name]=ref_item
    return ref_item
def prompt(model,item,cache):
    a=custom_prompt(model,item['reference'],cache)
    if not item.get('tone'):return a
    b=custom_prompt(model,item['tone'],cache)
    alpha=float(item.get('blend',.5))
    assert 0<=alpha<=1
    mixed=a.ref_spk_embedding.float().lerp(b.ref_spk_embedding.float(),alpha)
    target=torch.lerp(a.ref_spk_embedding.float().norm(),b.ref_spk_embedding.float().norm(),alpha)
    speaker=(mixed*target/mixed.norm()).to(a.ref_spk_embedding.dtype)
    return replace(a,ref_spk_embedding=speaker)
