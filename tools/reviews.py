"""Aggregate exported listening ballots locally. Do not publish free-form notes."""
from collections import Counter
from spec import load, require

def first(index, salt):
    n = (index+1) ^ salt
    for _ in range(2):
        n = ((n ^ (n >> 16))*0x45d9f3b) & 0xffffffff
    return 'plain' if (n ^ (n >> 16)) & 1 else 'phrased'

def summary(folder, files):
    study = load(folder/'Evidence/study.json')
    pairs = [(v+'/'+t) for v in study['voices'] for t in study['tests']]
    salts, blind, other, casting, flags = set(), Counter(), Counter(), Counter(), Counter()
    require(files, 'Pass exported reviews from one study')
    for file in files:
        review = load(file)
        require(review.get('schema') == 1 and review.get('study') == study['id'], 'Wrong study')
        salt = review.get('salt')
        require(type(salt) is int and 0 <= salt < 2**32 and salt not in salts, 'Invalid or duplicate ballot')
        salts.add(salt)
        for k, v in review['scores'].items():
            require(k in pairs and v['first'] == first(pairs.index(k), salt)
                    and v['pick'] in ('', 'plain', 'phrased', 'both', 'neither')
                    and v['identity'] in ('unchecked', 'yes', 'unsure', 'no')
                    and all(type(v[z]) is bool for z in ('beforeReveal','revealed','mistake'))
                    and isinstance(v['note'], str) and len(v['note']) <= 1500, 'Invalid comparison')
            if v['pick']:
                (blind if v['beforeReveal'] else other)[v['pick']] += 1
            if v['mistake'] or v['identity'] in ('no', 'unsure'):
                flags[k] += 1
        for k, v in review['casting'].items():
            require(k in study['takes'] and v in ('keep', 'retake', 'recast'), 'Invalid casting decision')
            casting[v] += 1
    return dict(study=study['id'], ballots=len(files), beforeReveal=blind, afterReveal=other,
                checkByEar=flags, casting=casting)
