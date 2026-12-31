"""A surviving box need not contain a simultaneous solution."""
from fractions import Fraction
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from quod import program

src = (Path(__file__).parent / 'review' / 'common_root.flk').read_text(encoding='utf8')
# Each positive key is the square of the unique positive root.
expected = dict(T06=None, Shift=None, Extra=None, Common=2, Simple=2, Square=2, Same=1)
for i, (n, sign, digits) in enumerate([(2, '+', 18), (3, '-', 27), (5, '+', 36), (7, '-', 40)]):
    for prefix, rhs, want in [('Bad', f'{n}{sign}1/10^{digits}', None), ('Good', str(n), n)]:
        name = prefix + str(i)
        src += (f'\nquestion {name}\nvar x in [0,{n+1}]\ngiven x*x={n}\n'
                f'given x^2={rhs}\nfind v = value x\nanswer v\nend\n')
        expected[name] = want

shared, questions = program.parse_program(src, 'common_root')
assert [q.qid for q in questions] == list(expected)
failed = 0
for q in questions:
    r = program.run_question(q, shared)
    n = expected[q.qid]
    if n is None:
        ok = (r['status'] == 'INCONCLUSIVE' and not r.get('refuted')
              and r['answer'] is None and r.get('value') is None and 'solution' in r['detail'])
    else:
        m = re.fullmatch(r'(\S+)(?: \(\+/- (\S+)\))?', r.get('answer') or '')
        ok = r['status'] == 'ANSWERED' and bool(m) and r['level'] in ('EXACT', 'BOUNDED')
        if ok:
            mid, rad = Fraction(m[1]), Fraction(m[2] or 0)
            ok = (0 <= rad < Fraction(1, 10**7) and mid > rad and (mid-rad)**2 <= n <= (mid+rad)**2)
    print('ok' if ok else 'FAIL', q.qid, r['status'], r['answer'], r['level'], r.get('detail'))
    failed += not ok
sys.exit(int(bool(failed)))
