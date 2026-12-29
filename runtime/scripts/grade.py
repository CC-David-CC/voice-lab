"""Offline listening aids for pronunciation and timing. A transcription is a screening tool."""
import time,sys,json,hashlib,os,re,subprocess
from pathlib import Path
import numpy as np,soundfile as sf,torch
from scipy import signal
from transformers import AutoProcessor,WhisperForConditionalGeneration
def calc(y,sr):
    # Frame energy and statistics on plausible voiced frames only.
    y=y.astype('float32')
    n=sr//100
    seq=y[:len(y)//n*n].reshape(-1,n)
    en=np.sqrt(np.mean(seq**2,axis=1)+1e-11)
    peak=float(np.max(np.abs(y)))
    act=np.where(en>=max(.0015,float(en.max())*.013))[0]
    if not len(act): raise ValueError('silent')
    leading=act[0]*.01;tail=max(0,len(y)/sr-(act[-1]+1)*.01)
    data=signal.resample_poly(y,8000,sr)
    frames=np.lib.stride_tricks.sliding_window_view(data,416)[::80].copy()
    frames-=np.mean(frames,axis=1,keepdims=True)
    frames*=np.hanning(frames.shape[1])
    ac=np.fft.irfft(np.abs(np.fft.rfft(frames,n=1024,axis=1))**2,n=1024,axis=1)
    ac/=ac[:,0:1]+1e-9
    lag=np.argmax(ac[:,23:87],axis=1)+23
    cond=(ac[np.arange(len(lag)),lag]>.40)&(np.sqrt((frames**2).mean(1))>.008)
    hz=8000/lag[cond]
    if not len(hz):hz=[0]
    return dict(rate=sr,seconds=round(len(y)/sr,3),peak=round(peak,4),rms=round(float(np.sqrt((y**2).mean())),6),pitch=[int(p) for p in np.percentile(hz,[20,50,80])],lead=round(float(leading),2),tail=round(float(tail),2),silenceFraction=round(float(np.mean(en<.003)),3))
def load_asr():
    path=Path('models/ASR')
    decoder=WhisperForConditionalGeneration.from_pretrained(path,torch_dtype=torch.float16,local_files_only=True,attn_implementation='sdpa').eval().to('cuda:0')
    proc=AutoProcessor.from_pretrained(path,local_files_only=True)
    return decoder,proc
@torch.inference_mode()
def grade(paths,out,step=10):
    decoder,proc=load_asr()
    values={}
    for i in range(0,len(paths),step):
        speakers=[];batch=paths[i:i+step]
        for f in batch:
            y,sr=sf.read(f,dtype='float32'); assert len(y)<30*sr and y.ndim==1
            values[str(f)]=calc(y,sr)
            speakers.append(signal.resample_poly(y,16000,sr))
        z=proc(speakers,sampling_rate=16000,return_tensors='pt',padding='max_length',return_attention_mask=True)
        tokens=decoder.generate(z.input_features.to('cuda',dtype=torch.float16),attention_mask=z.attention_mask.to('cuda'),language='en',task='transcribe',max_new_tokens=105,do_sample=False,num_beams=1)
        sentences=proc.batch_decode(tokens,skip_special_tokens=True)
        for f,t in zip(batch,sentences,strict=True):
            row=values[str(f)];row['heard']=t.strip()
            print(str(f),row['seconds'],row['pitch'],row['lead'],row['tail'],t.strip(),flush=True)
        out.write_text(json.dumps(values,indent=2)+'\n')
    return values
if __name__=='__main__':
    import glob
    files=sorted(set(Path(s) for pattern in sys.argv[2:] for s in glob.glob(pattern)))
    assert len(files)
    grade(files,Path(sys.argv[1]))
