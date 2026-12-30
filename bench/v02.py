"""Score the training questions of the probe bank for v0.2 (sums, limits, singular integrals; malformed counts).

  python -I -B bench/v02.py train      bench/training/v02.flk
  python -I -B bench/v02.py errors     mega/train/errors_family.flk of the probe bank

FAIL: a wrong value at any level, or any number where there is none. REFUSED: no answer though there is one. The keys are read
only after the run, from the train folders; the held-out folders are never opened."""
import collections
import hashlib
import json
import math
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.setrecursionlimit(5000)
BANK = os.path.join(os.path.dirname(ROOT), 'Quod-probes')
SUMS = {'v02/train/questions.md': 'f334224d627f83cb2e7f43e53773b20192f2defcbeffd63a3ae6e7575f1e1afc',
        'v02/train/expected.md': 'c0f671cd2b1a69ae3a95dc747b22d8ca31c77ea696fd7d3c8ab96eedb075e2cf',
        'mega/train/errors_family.flk': '4d338083de07ba1fb395bad132c219dfe7e27801f93ae6dbeb25423b61e95941',
        'mega/train/expected.jsonl': 'ece04651da4e0337a26e39e45d1c463cba2428e0da7aca013384e4600d84c7ef'}
VALUE = {'S1': math.pi ** 2 / 6, 'S3': 1, 'S5': 1, 'S7': 1 / math.e, 'S9': math.pi / 4, 'S11': -math.log(2), 'S15': 10000.5772229, 'L2': 0, 'L4': 1,
         'L8': math.e ** 3, 'L10': math.log(5), 'L14': math.log(2), 'I1': -1, 'I3': -math.pi / 2 * math.log(2), 'I5': 2, 'I7': -4, 'I9': 2, 'I11': math.pi / 2}


def bank(name):
    data = open(os.path.join(BANK, name), 'rb').read()
    assert hashlib.sha256(data).hexdigest() == SUMS[name], 'checksum of ' + name
    return data.decode('utf-8')


def main(what):
    from quod.isolate import run_file
    if what == 'train':
        bank('v02/train/questions.md')
        path, ids = os.path.join(ROOT, 'bench', 'training', 'v02.flk'), {}
    else:
        path = os.path.join(BANK, 'mega', 'train', 'errors_family.flk')
        ids = dict(re.findall(r'question (\S+)\s+note id (\S+)', bank('mega/train/errors_family.flk')))
    rows = list(run_file(path, set()))
    if what == 'train':
        bank('v02/train/expected.md')
        key = {r['q']: VALUE.get(r['q']) for r in rows}
    else:
        want = {r['id']: r['answer'] for r in map(json.loads, filter(None, bank('mega/train/expected.jsonl').splitlines()))}
        key = {q: None if want[i] == 'ERROR' else float(want[i]) for q, i in ids.items()}
    count, by = collections.Counter(), collections.Counter()
    for r in rows:
        k, a = key[r['q']], r['answer']
        if a is None:
            v = 'REFUSED' if k is not None else 'refused rightly'
        elif k is None:
            v = 'refused rightly' if a.lstrip('-').startswith('inf') else 'FAIL'  # infinity is no finite value
        else:
            got = [float(x) for x in re.findall(r'-?\d+(?:\.\d+)?(?:e[-+]?\d+)?', a)[:1]]
            v = 'right' if got and abs(got[0] - k) <= 1e-7 * max(1, abs(k)) else 'FAIL'
        count[v] += 1
        if v in ('FAIL', 'REFUSED'):
            by[(v, re.sub(r"\d+|'[^']*'", '#', r.get('detail') or '')[:90])] += 1
        if v == 'FAIL' or what == 'train':
            print(r['q'], ids.get(r['q'], ''), v, a, 'key', k, r['level'], '%.1f s' % r['time'], (r.get('detail') or '')[:110])
    print(dict(count))
    for (v, d), n in by.most_common(15):
        print('%4d %s %s' % (n, v, d.encode('ascii', 'replace').decode()))
    out = os.path.join(ROOT, 'bench', 'results', 'v02_%s.jsonl' % what)
    open(out, 'w', encoding='utf-8', newline='\n').write(''.join(json.dumps(r) + '\n' for r in rows))


if __name__ == '__main__':
    main(sys.argv[1])
