"""Foreground, loopback-only author preview. One explicitly requested synthetic voice at a time."""
import sys,os,subprocess,secrets,shlex,json,base64,hashlib,re,mimetypes,threading,webbrowser
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from urllib.parse import urlsplit,unquote
from pathlib import Path

def try_voice(cfg,brief,actor=None):
    worker=Path(__file__).with_name('worker.py').read_text()
    seed=secrets.randbits(31)
    task=dict(actor=actor,words=brief,seed=seed) if actor else dict(brief=brief,seed=seed)
    body=json.dumps(dict(runtime=cfg['passage_runtime' if actor else 'runtime'],request=task))
    if cfg.get('host'):
        host=cfg['host']
        if not re.fullmatch(r'[A-Za-z0-9_][A-Za-z0-9_.@-]{0,180}',host):raise ValueError('Invalid host')
        cmd=['ssh','-o','BatchMode=yes','-o','StrictHostKeyChecking=yes','-o','ConnectTimeout=8','-o','ForwardAgent=no']
        for option,key in [('-i','identity'),('-o','known_hosts')]:
            if key in cfg:
                p=str(Path(cfg[key]).expanduser())
                cmd.extend([option,p if option=='-i' else 'UserKnownHostsFile='+p])
        cmd.extend(['-o','IdentitiesOnly=yes',host,'python3 -B -c '+shlex.quote(worker)])
    else:cmd=[sys.executable,'-B','-c',worker]
    p=subprocess.run(cmd,input=body.encode(),capture_output=True,timeout=150)
    if p.returncode==75:raise BlockingIOError()
    if p.returncode:raise RuntimeError('Renderer did not produce a preview')
    a=json.loads(p.stdout)
    data=base64.b64decode(a['wav'],validate=True)
    if not data.startswith(b'RIFF') or len(data)>2200000 or hashlib.sha256(data).hexdigest()!=a['sha256']:raise ValueError()
    return dict(schema=1,seed=seed,brief=brief,**a)

def make_server(d,cfg=None,artist=None,*,port=0):
    root=Path(d).resolve()
    token=secrets.token_urlsafe(24) if cfg or artist else ''
    lock=threading.Lock()
    files={p.relative_to(root).as_posix():p for p in root.rglob('*') if p.is_file() and
           not p.is_symlink() and p.resolve().is_relative_to(root) and
           p.suffix.lower() in {'.html','.css','.js','.txt','.wav','.mp3','.vtt','.json','.csv','.anicraft','.mp4','.webm'} and
           (p.relative_to(root).parts[0] in ('Audio','Library','Evidence','Illustrations') or p.name in
            {'Author.html','Art.html','Studio.html','Start Here.html','Pre-plan.html','Performance.mp3',
             'Transcript.txt','Performance.vtt','Meet the cast.txt','Meet the cast.mp3'})}
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args):pass
        def reply(self,status,kind,body):
            self.send_response(status)
            self.send_header('Content-Type',kind)
            self.send_header('Cache-Control','no-store')
            self.send_header('X-Content-Type-Options','nosniff')
            self.send_header('X-Frame-Options','DENY')
            self.send_header('Referrer-Policy','no-referrer')
            self.send_header('Content-Length',str(len(body)))
            self.end_headers()
            try:self.wfile.write(body)
            except (BrokenPipeError,ConnectionResetError):pass
        def local_host(self):
            hosts=self.headers.get_all('Host',[])
            return hosts[0] if len(hosts)==1 and hosts[0] in self.server.local_hosts else None
        def do_GET(self):
            if not self.local_host():return self.send_error(403)
            name=unquote(urlsplit(self.path).path[1:]) or 'Author.html'
            p=files.get(name)
            if not p or p.resolve()!=p:return self.send_error(404)
            body=p.read_bytes()
            if cfg and cfg.get('passage_runtime') and name=='Author.html':
                body=body.replace(b'content="NO_PASSAGES"',b'content="ON"')
            if (cfg and name=='Author.html') or (artist and name=='Art.html'):body=body.replace(b'content="OFFLINE_TOKEN"',b'content="'+token.encode()+b'"')
            self.reply(200,mimetypes.guess_type(name)[0] or 'application/octet-stream',body)
        def do_POST(self):
            illustrate=self.path=='/illustrate' and bool(artist)
            passage=self.path=='/passage' and cfg and cfg.get('passage_runtime')
            authority=self.local_host()
            if (not authority or not (illustrate or passage or (cfg and self.path=='/audition'))
                    or self.headers.get_all('Origin',[])!=['http://'+authority]
                    or not secrets.compare_digest(self.headers.get('X-Voice-Lab','').encode(),token.encode())):
                return self.send_error(403)
            if self.headers.get('Content-Type')!='application/json':return self.send_error(415)
            try:
                n=int(self.headers.get('Content-Length','0'))
                if not 0<n<=(45000 if illustrate else 4096):raise ValueError()
                v=json.loads(self.rfile.read(n))
                key='prompt' if illustrate else 'brief'
                actor=None
                if passage:
                    actor=v.pop('actor',None) if type(v)==dict else None
                    if not isinstance(actor,str) or not re.fullmatch(r'[A-Za-z0-9_-]{1,64}',actor):raise ValueError()
                if type(v)!=dict or set(v)!={key} or type(v[key])!=str:raise ValueError()
                brief=v[key].strip()
                if passage:
                    if not brief or len(brief)>360 or len(brief.split())>55 or '\x00' in brief:raise ValueError()
                elif not 8<=len(brief)<=(15000 if illustrate else 600) or '\x00' in brief:raise ValueError()
            except (TypeError,ValueError):return self.send_error(400)
            if not lock.acquire(False):return self.send_error(409)
            try:
                if illustrate:
                    from draw import draw
                    result=draw(artist,brief)
                else:result=try_voice(cfg,brief,actor)
                self.reply(200,'application/json',json.dumps(result).encode())
            except BlockingIOError:self.send_error(409)
            except Exception:self.send_error(503)
            finally:lock.release()
    srv=ThreadingHTTPServer(('127.0.0.1',port),Handler)
    suffix='' if srv.server_port==80 else ':'+str(srv.server_port)
    srv.authority='127.0.0.1'+suffix
    srv.local_hosts=(srv.authority,'localhost'+suffix)
    return srv

def main(d,settings=None,open_page=False,illustrator=None,*,port=0):
    cfg=json.loads(Path(settings).read_text()) if settings else None
    artist=json.loads(Path(illustrator).read_text()) if illustrator else None
    with make_server(d,cfg,artist,port=port) as srv:
        url='http://'+srv.authority+'/Author.html'
        print('Voice Lab',url,'·','engine configured' if cfg else 'writing only','· Ctrl+C to close',flush=True)
        if open_page:webbrowser.open(url)
        try:srv.serve_forever()
        except KeyboardInterrupt:pass
