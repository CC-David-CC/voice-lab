#!/usr/bin/env bash
# In a private, empty experiment directory alongside config/ and tools/.
set -euo pipefail
umask 077
A=${1:?Pass the absolute studio runtime directory}
[[ "$A" == /* && -f "$A/environment" && -f config/installed.json ]]
cmp config/installed.json "$A/scripts/voices.json"
mkdir models manifests samples scripts logs
for x in ASR VoiceDesign Base; do
    test -r "$A/models/$x/model.safetensors"
    ln -s "$(realpath "$A/models/$x")" "models/$x"
    cp "$A/manifests/$x.json" manifests/
done
cp "$A"/{environment,work} .
cp "$A"/scripts/{design,read,grade}.py scripts/
if [[ -e "$A/scripts/passage.py" ]]; then cp "$A/scripts/passage.py" scripts/; fi
python3 -B - "$A" <<'PY'
from pathlib import Path
import hashlib,shutil,json,sys,re
a=Path(sys.argv[1])
def copy(k):
    if not re.fullmatch(r'[a-zA-Z0-9_-]+',k):raise ValueError(k)
    d=Path('samples')/k
    if d.exists():return
    d.mkdir()
    for f in ('reference.json','reference.wav'):
        shutil.copyfile(a/d/f,d/f)
    meta=json.loads((d/'reference.json').read_text())
    if hashlib.sha256((d/'reference.wav').read_bytes()).hexdigest()!=meta['sha256']:raise ValueError(k)
    if 'derivedFrom' in meta:copy(meta['derivedFrom'])
for v in json.loads(Path('config/installed.json').read_text())['voices']:
    copy(v['reference'])
    if v.get('tone'): copy(v['tone'])
PY
sha256sum scripts/*.py work environment manifests/*.json config/{installed,candidates}.json > inputs.sha256
