"""Run as an unprivileged user on the configured speech host. Treat submitted text as private."""
import base64,json,os,sys,tempfile,subprocess,shutil,hashlib
from pathlib import Path

def main():
    os.umask(0o077)
    v=json.load(sys.stdin)
    root=Path(v['runtime']).expanduser().resolve(strict=True)
    req=v['request']
    text='I kept the room quiet for a moment. Then I opened the window, and the whole garden seemed to wake up.'
    passage='words' in req
    if passage:
        if set(req)!={'actor','words','seed'} or not 0<=req['seed']<2**31:raise ValueError()
        text=req['words']
    elif set(req)!={'brief','seed'} or not 0<=req['seed']<2**31 or not 8<=len(req['brief'])<=600:raise ValueError()
    with tempfile.TemporaryDirectory(prefix='original-audition.') as tmp:
        w=Path(tmp)
        for f in ['scripts','samples','logs','scratch']:(w/f).mkdir(mode=0o700)
        for f in ['work','environment','scripts/design.py']:shutil.copyfile(root/f,w/f)
        for f in ['models','manifests']:(w/f).symlink_to(root/f,target_is_directory=True)
        if passage:
            for f in ['scripts/read.py','scripts/passage.py','plan.json']:shutil.copyfile(root/f,w/f)
            (w/'samples').rmdir()
            (w/'samples').symlink_to(root/'samples',target_is_directory=True)
            (w/'request.json').write_text(json.dumps(req))
            result=subprocess.run(['bash','work','preview','gpu','scripts/passage.py','request.json'],
                stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,cwd=w,
                env={**os.environ,'RC_TMP':str(w/'scratch'),'PYTHONDONTWRITEBYTECODE':'1'})
            if result.returncode:sys.exit(result.returncode)
            data=(w/'passage.wav').read_bytes()
            print(json.dumps(dict(actor=req['actor'],words=text,sha256=hashlib.sha256(data).hexdigest(),
                 revision=json.loads((w/'manifests/Base.json').read_text())['sha'],wav=base64.b64encode(data).decode())))
            return
        cfg=dict(reference=text,designs=[dict(id='original',language='English',**req)])
        (w/'input.json').write_text(json.dumps(cfg))
        result=subprocess.run(['bash','work','original','gpu','scripts/design.py','input.json'],
            stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,cwd=w,
            env={**os.environ,'RC_TMP':str(w/'scratch'),'N_DESIGN':'1','PYTHONDONTWRITEBYTECODE':'1'})
        if result.returncode:sys.exit(result.returncode)
        base=w/'samples/original'
        meta=json.loads((base/'reference.json').read_text())
        data=(base/'reference.wav').read_bytes()
        if not 24000<len(data)<2200000 or hashlib.sha256(data).hexdigest()!=meta['sha256']:raise ValueError()
        print(json.dumps(dict(model=json.loads((w/'manifests/VoiceDesign.json').read_text())['id'],revision=meta['modelRevision'],
          words=text,settings=meta['params'],sha256=meta['sha256'],wav=base64.b64encode(data).decode())))
if __name__=='__main__':main()
