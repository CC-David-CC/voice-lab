"""Render just one short passage from a prepared cast into a temporary PCM WAV."""
from pathlib import Path
import json, sys
from design import load, rng, torch, sf, np
from read import prompt

def main():
    req=json.loads(Path(sys.argv[1]).read_text())
    plan=json.loads(Path('plan.json').read_text())
    cast={a['id']:a for a in plan['cast']}
    item=cast[req['actor']]
    text=req['words'].strip()
    if not text or len(text)>360 or len(text.split())>55:
        raise ValueError('Use a short passage')
    with torch.inference_mode():
        model=load('Base')
        ref=prompt(model,item,{})
        rng(req['seed'])
        params={**plan['settings'],'max_new_tokens':495}
        wav,sr=model.generate_voice_clone(text=[text],language=['English'],voice_clone_prompt=[ref],**params)
        samples=np.asarray(wav[0],dtype=np.float32).flatten()
        if sr!=24000 or not (0.20*sr<len(samples)<38*sr and np.isfinite(samples).all()):
            raise ValueError('Check the length of the take')
        peak=np.max(np.abs(samples))
        if not .0001<peak<1.5:
            raise ValueError('Check the signal')
        sf.write('passage.wav',samples*min(1,.92/peak),sr,subtype='PCM_16')
if __name__=='__main__':main()
