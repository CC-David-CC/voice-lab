"""One operator-configured, text-only request. No agent, tools or filesystem grants."""
import json, subprocess, http.client
from urllib.parse import urlsplit
from pathlib import Path
from pictures import checked
from spec import require

def draw(config, prompt):
    url=urlsplit(config['endpoint'])
    require(url.scheme=='https' or (url.scheme=='http' and url.hostname in ('localhost','127.0.0.1','::1')),
            'Use HTTPS or a local model')
    require(url.hostname and not url.username and not url.password and not url.query and not url.fragment,'Invalid provider URL')
    auth={}
    if config.get('token_command'):
        cmd=config['token_command']
        require(isinstance(cmd,list) and cmd and Path(cmd[0]).is_absolute(),'Expected operator credential helper')
        token=subprocess.run(cmd,stdin=subprocess.DEVNULL,capture_output=True,timeout=8,check=True).stdout.decode().strip()
        require(token and not any(c.isspace() for c in token),'Credential unavailable')
        auth['Authorization']='Bearer '+token
    client=http.client.HTTPSConnection if url.scheme=='https' else http.client.HTTPConnection
    c=client(url.hostname,url.port,timeout=140)
    try:
        payload=dict(model=config['model'],messages=[dict(role='user',content=prompt)],max_tokens=3900,stream=False)
        if 'reasoning_effort' in config:payload['reasoning_effort']=config['reasoning_effort']
        c.request('POST',url.path,body=json.dumps(payload).encode(),headers={'Content-Type':'application/json',**auth})
        r=c.getresponse()
        require(r.status==200,f'Illustration request returned HTTP {r.status}')
        response=json.loads(r.read(128*1024))
    finally:c.close()
    answer=response['choices'][0]['message']['content'].strip()
    fence=chr(96)*3
    if answer.startswith((fence+'svg',fence+'xml')) and answer.endswith(fence):
        answer=answer.split('\n',1)[-1][:-3].strip()
    return dict(source=checked(answer),model=config['model'],usage=response.get('usage',{}))
