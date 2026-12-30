"""The sealed exams (docs/EXAM_SEALED.md): python -I -B bench/sealed.py verify | sums | sample SET | run SET"""
import hashlib
import os
import random
import re
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BANK = os.path.join(os.path.dirname(ROOT), 'Quod-probes')
SETS = {'ladder': 'ladder_heldout.flk expected_heldout.md', 'salem': 'salem_heldout.flk expected_heldout.md', 'disguise': 'disguise_heldout.flk expected_heldout.md',
        'complex': 'questions.md expected.md', 'disguise2': 'questions_heldout.md expected_heldout.md', 'firewall': 'claims.md verdicts.md',
        'research': 'questions.md expected.md', 'translation': 'problems.md expected.md', 'v02': 'questions.md expected.md'}
FROZEN = ['quod', 'run.py', 'tools', 'tests', 'docs/LANGUAGE.md', 'docs/VOCABULARY.md', 'docs/CONVENTIONS.md', 'docs/TRANSLATOR_BRIEF.md']

SEED = 20261224
SAMPLED = ('disguise2', 'firewall', 'translation', 'v02')


def sample(s):
    """10 questions drawn at random from a plain set with more than 15, in the order of the file; no ids (all) for the other sets"""
    ids = re.findall(r'(?m)^question (\S+)', open(program(s), encoding='utf-8').read())
    return sorted(random.Random('%d:%s' % (SEED, s)).sample(ids, 10), key=ids.index) if s in SAMPLED else []


def sha(path):
    return hashlib.sha256(open(path, 'rb').read()).hexdigest()


def program(s):
    q = SETS[s].split()[0]
    return os.path.join(BANK, s, 'heldout', q) if q.endswith('.flk') else os.path.join(ROOT, 'bench', 'sealed', s + '.flk')


what = sys.argv[1]
if what == 'verify':
    r = subprocess.run(['git', 'diff', '--stat', 'v0.2.0', '--'] + FROZEN, cwd=ROOT, capture_output=True, text=True)
    new = subprocess.run(['git', 'status', '--porcelain', '--'] + FROZEN, cwd=ROOT, capture_output=True, text=True).stdout
    print('frozen files unchanged since v0.2.0' if not r.returncode and not r.stdout and not new else 'CHANGED\n' + r.stdout + r.stderr + new)
elif what == 'sums':
    for s, files in SETS.items():
        readme = open(os.path.join(BANK, s, 'README.md'), encoding='utf-8').read()
        for f in files.split():
            want = re.search(r'heldout/' + re.escape(f) + r'\W[^\n]*?([0-9a-f]{64})', readme)
            print('%-28s %s' % (s + '/' + f, 'ok' if want and want[1] == sha(os.path.join(BANK, s, 'heldout', f)) else 'MISMATCH'))
elif what == 'sample':
    print(sys.argv[2], ' '.join(sample(sys.argv[2])))
elif what == 'run':
    s = sys.argv[2]
    out = os.path.join(ROOT, 'bench', 'sealed', s + '.jsonl')
    if os.path.exists(out):
        sys.exit('already run: one run only')
    t = time.time()
    with open(out, 'w', encoding='utf-8') as f:
        r = subprocess.run([sys.executable, '-I', '-B', os.path.join(ROOT, 'run.py'), program(s)] + sample(s), stdout=f, stderr=subprocess.PIPE, text=True)
    print('%s: exit %d, %d rows, %.0f s, program %s' % (s, r.returncode, sum(1 for _ in open(out, encoding='utf-8')), time.time() - t, sha(program(s))[:16]))
