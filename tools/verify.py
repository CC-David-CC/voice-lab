"""Check an assembled listening edition independently of the recording machine."""
import csv
import re
import wave
from pathlib import Path
from spec import load, require, digest

def table(path):
    with path.open(newline='', encoding='utf-8') as f:
        return list(csv.DictReader(f))

def audio(path):
    with wave.open(str(path), 'rb') as wav:
        require(wav.getparams()[:3] == (1, 2, 24000), f'Unexpected format {path.name}')
        size = wav.getnframes()
        data = wav.readframes(size)
        require(len(data) == 2*size and size > 0, f'Truncated audio {path.name}')
        return data

def verify(folder):
    root = Path(folder)
    e = root / 'Evidence'
    study = load(e/'study.json')
    cast, tests = study['voices'], study['tests']
    require(study['schema'] == 1 and re.fullmatch('[0-9a-f]{64}', study['id']), 'Unknown study')
    for names in (cast, tests):
        require(names and len(names) == len(set(names)) and
                all(re.fullmatch('[A-Za-z0-9_-]+', n) for n in names), 'Unexpected IDs')
    expected = {(a, m, v) for a in cast for m in ['anchor', *tests]
                for v in ('plain', 'phrased', 'repeat') if m != 'anchor' or v != 'phrased'}
    count = len(expected)
    for row in table(e/'readings.csv'):
        key = (row['actor'], row['mode'], row['variant'])
        require(key in expected, f'Unexpected reading {key}')
        expected.remove(key)
        path = root/'Audio'/key[0]/f'{key[1]}.{key[2]}.wav'
        require(digest(path) == row['wav'], f'Changed audio {key}')
        audio(path)
    require(not expected, f'{len(expected)} missing readings')
    pending = set(cast)
    for row in table(e/'timing.csv'):
        name = row['actor']
        require(name in pending, 'Unexpected interval pair')
        pending.remove(name)
        cut = 2*(int(row['end1']) - int(row['start1']))
        tail = 2*(int(row['end2']) - int(row['start2']))
        require(cut > 0 and tail > 0, 'Empty interval source')
        pairs = []
        for label, frames in [('brief', 12000), ('think', 72000)]:
            path = root/'Audio'/name/f'interval.{label}.wav'
            require(digest(path) == row[label+'Hash'], f'Changed interval {name}')
            data = audio(path)
            require(int(row[label+'Frames']) == frames and len(data) == cut+2*frames+tail
                    and data[cut:-tail] == bytes(2*frames), f'Incorrect pause {name}')
            pairs.append((data[:cut], data[-tail:]))
        require(pairs[0] == pairs[1], f'Speech differs across intervals for {name}')
    require(not pending, 'Missing interval pair')
    perf = load(e/'performance.json')
    lines = perf['lines']
    require([x['take'] for x in lines] == study['takes'], 'Wrong scene takes')
    samples = len(audio(root/'Audio/performance.wav'))//2
    require(abs(samples/24000 - perf['seconds']) <= .0051, 'Wrong performance duration')
    prior = 0
    for line, edit in zip(lines, table(e/'scene-edits.csv'), strict=True):
        start, end = int(edit['startFrame']), int(edit['endFrame'])
        require(prior <= start < end <= samples and edit['take'] == line['take']
                and line['actor'] in cast and abs(start/24000-line['start']) <= .0051
                and abs(end/24000-line['end']) <= .0051, f"Misaligned line {line['take']}")
        prior = end
    for file in ('Author.html','Studio.html','Start Here.html','Pre-plan.html','Performance.vtt',
                 'Transcript.txt','Performance.mp3','Meet the cast.mp3','Library/pilot.js'):
        require((root/file).stat().st_size > 0, f'Missing {file}')
    print(f'Checked {count} readings, {len(cast)} pause pairs and {len(lines)} timed lines.')
