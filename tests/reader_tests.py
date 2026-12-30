"""quod/reader.py turns a result into lines a reader can use: the answer, whether it is proved, whether an independent
program confirmed it, or why there is no answer. It only rewords evidence the result already holds: it never says
"proved" for a tested answer or a refusal, never "independently confirmed" without that confirmation, and never shows
more digits than the proved bound supports."""
import os, re, sys, json, glob
from decimal import Decimal
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from quod import reader

failed = 0
sys.stdout.reconfigure(encoding='utf-8')


def report(ok, what, extra=''):
    global failed
    failed += not ok
    print('ok  ' if ok else 'FAIL', what, '' if ok else extra)


def R(**kw):
    base = {'q': 'X', 'status': 'ANSWERED', 'level': 'EXACT', 'confirmed': 'engine-only', 'answer': '1/4', 'option': None}
    base.update(kw)
    return base


cases = [
    (R(answer='1/4', confirmed='independent'), ['1/4', 'Proved exactly', 'Independently confirmed']),
    (R(answer='388', level='EXHAUSTIVE'), ['388', 'Proved by checking every case']),
    (R(answer='2.34683945201 (+/- 1.4e-4)', level='BOUNDED', confirmed='independent'),
     ['≈ 2.347', 'Proved to 3 decimal places', 'Independently confirmed']),
    (R(answer='27.2213151776 (+/- 3.3e-11)', level='TESTED'), ['≈ 27.2213151776', 'Numerically tested, not proved']),
    (R(answer='0.25 (+/- 2.5e-15)', level='BOUNDED'), ['≈ 0.25', 'Proved to 12 decimal places']),
    (R(answer='3.1 (+/- 0.3)', level='BOUNDED'), ['≈ 3', 'Proved to the nearest whole number']),
    (R(answer='0 (+/- 6.0e-15) + 6.28318530718 (+/- 4.3e-13) i', level='BOUNDED', conventions=['C32']),
     ['0 (+/- 6.0e-15) + 6.28318530718 (+/- 4.3e-13) i', 'Proved within the bounds shown', 'Depends on convention C32']),
    (R(answer='1/9', option=3, options=['2/27', '4/27', '1/9', '2/9'], level='EXACT'), ['Option C', 'Proved exactly']),
    (R(status='ERROR', answer=None, refuted=True, detail='FlkError: the conditions give several values: -36 (+/- 7.6e-8), 36 (+/- 7.6e-8)'),
     ['No unique answer', 'The conditions give several values: -36 (+/- 7.6e-8), 36 (+/- 7.6e-8)', 'Proved']),
    (R(status='ERROR', answer=None, refuted=True, confirmed='independent', detail='FlkError: the conditions have no solution'),
     ['No solution', 'The conditions cannot all hold at once.', 'Proved', 'Independently confirmed']),
    (R(status='ERROR', answer=None, refuted=True, detail='answer check failed: check false'),
     ['No valid answer', 'Answer check failed: check false', 'Proved']),
    (R(status='ERROR', answer=None, confirmed=None, detail="FlkError: unknown name 'not_expressible'"),
     ['Cannot be expressed', "The question could not be written in Quod's language."]),
    (R(status='INCONCLUSIVE', answer=None, confirmed=None, detail='the readings do not settle it (A: 2/11; B: 1/6)'),
     ['Ambiguous question', 'The readings do not settle it (A: 2/11; B: 1/6)']),
    (R(status='INCONCLUSIVE', answer=None, detail='cannot prove that the least value is reached: the values come up to -inf (inf asks for that bound)'),
     ['Could not establish an answer', 'Could not show that a least value is reached.']),
    (R(status='TIMEOUT', answer=None, level=None, detail='stopped from outside after 80 s: the engine did not stop by itself'),
     ['Calculation interrupted', 'Stopped after 80 s, before an answer was established.']),
    (R(status='INCONCLUSIVE', answer=None, detail='time limit'), ['Calculation interrupted', 'The time limit was reached before an answer was established.']),
    (R(status='INCONCLUSIVE', answer=None, detail='search budget exhausted (60000 boxes)'),
     ['Could not establish an answer', 'The search limit was reached before every case was settled.']),
    (R(status='PROGRAM_ERROR', answer=None, detail="question D92: no 'answer' or 'pick' line"),
     ['Program error', "Question D92: no 'answer' or 'pick' line"]),
    (R(answer='117', level='BOUNDED', basis='whole number by the question\'s promise: the value lies within 1e-4 of 117'),
     ['117', "Whole number by the question's promise (the value lies within 1e-4 of 117)"]),
    (R(answer='4', option=2, options=['2', '4', '6', '8'], elimination=True, level='BOUNDED'),
     ['Option B', 'Chosen because every other option fails; not shown to hold directly']),
]
for res, want in cases:
    got = reader.lines(res)
    report(got == want, '%s -> %s' % (want[0], ' | '.join(want[1:])), got)

# properties over every saved result of the blind tests
rows = []
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for f in glob.glob(os.path.join(ROOT, 'bench', 'v*', 'run_*.jsonl')) + glob.glob(os.path.join(ROOT, 'bench', 'break', 'run_*.jsonl')):
    rows += [json.loads(l) for l in open(f, encoding='utf-8')]
bad = []
for r in rows:
    text = ' '.join(reader.lines(r))
    claims = r.get('status') == 'ANSWERED' or bool(r.get('refuted'))
    proved = claims and r.get('level') != 'TESTED' and not r.get('elimination') and not r.get('basis')
    if ('Proved' in text) != proved:
        bad.append(('proved', r['q']))
    if ('Independently confirmed' in text) != (claims and r.get('confirmed') == 'independent' and r.get('level') != 'TESTED'):
        bad.append(('confirmed', r['q']))
    ans = r.get('answer') or ''
    if r.get('status') == 'ANSWERED' and re.fullmatch(r'-?[\d.e+-]+ \(\+/- [\d.e+-]+\)', ans):
        mid, rad = ans.split(' (+/- ')
        lo, hi = Decimal(mid) - Decimal(rad[:-1]), Decimal(mid) + Decimal(rad[:-1])
        shown = reader.lines(r)[0].replace('≈ ', '')
        d = len(shown.split('.')[1]) if '.' in shown else 0
        half = Decimal(1).scaleb(-d) / 2
        if not (Decimal(shown) - half <= lo and hi <= Decimal(shown) + half):
            bad.append(('digits', r['q'], shown, ans))
report(not bad and len(rows) > 300, 'on %d saved results: proved, confirmed and digits never overstated' % len(rows), bad[:5])
# run.py --read prints the reader view; plain run.py still prints the JSON lines that every gate reads
import subprocess, tempfile
here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
with tempfile.TemporaryDirectory() as d:
    f = os.path.join(d, 'q.flk')
    with open(f, 'w', encoding='utf-8') as h:
        h.write('question R1\nanswer 1/4 + 1/12\nend\n')
    env = dict(os.environ, PYTHONIOENCODING='utf-8')
    run = lambda *a: subprocess.run([sys.executable, '-B', os.path.join(here, 'run.py'), f] + list(a), capture_output=True, text=True, encoding='utf-8', env=env, timeout=120).stdout
    out = run('--read')
    report(out.splitlines()[:2] == ['R1  1/3', '    Proved exactly'], 'run.py --read prints the reader view', out)
    js = run()
    report(json.loads(js.splitlines()[0]).get('answer') == '1/3', 'run.py without --read still prints JSON', js)
    plain = dict(os.environ); plain.pop('PYTHONIOENCODING', None); plain.pop('PYTHONUTF8', None)
    with open(f, 'w', encoding='utf-8') as h:
        h.write('question R2\nanswer sqrt(2)\nend\n')
    p = subprocess.run([sys.executable, '-B', os.path.join(here, 'run.py'), f, '--read'], capture_output=True, env=plain, timeout=120)
    report(p.returncode == 0 and p.stdout.decode('utf-8').startswith('R2  \u2248 1.41421356237'), 'run.py --read prints \u2248 on a console without UTF-8', p.stdout[:80] + p.stderr[-200:])
print('%d failed' % failed)
sys.exit(1 if failed else 0)
