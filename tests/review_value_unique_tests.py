"""Neither a small gap nor overlapping enclosures proves a unique image."""
from pathlib import Path
from fractions import Fraction
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from quod import program

src = (Path(__file__).parent / 'review' / 'value_unique.flk').read_text(encoding='utf8')
want = dict(T07=None, Overlap=None, Chain=None, Vector=None, Nested=None,
            EqualVector='[[0, 1/3], [1, 2]]', Constant=(2, 2), One=(3, 2),
            Twins=(1, 1), TwoRoots=None, SameImage=(1, 2), TinyRange=None, CloseRoots=None)
for i, (start, sign, power) in enumerate([(1, 1, 11), (3, -1, 20), (8, 1, 32), (7, -1, 44)]):
    for name, expr in [('Scalar', f'{sign}*sqrt(k)/10^{power}'),
                       ('List', f'[k-k, sqrt(3)+{sign}*k/10^{power}]'),
                       ('Fixed', f'k-k+{sign}')]:
        qid = name + str(i)
        src += f'\nquestion {qid}\nvar k in {start}..{start+1}\nfind v = value {expr}\nanswer v\nend\n'
        want[qid] = str(sign) if name == 'Fixed' else None
shared, qs = program.parse_program(src, 'value_unique')
assert [q.qid for q in qs] == list(want)
failed = 0
for q in qs:
    row = program.run_question(q, shared)
    target = want[q.qid]
    if target is None:
        ok = (row['answer'] is None and row.get('value') is None and
              (row['status'] == 'INCONCLUSIVE' and not row.get('refuted')
               or row['status'] == 'ERROR' and row.get('refuted') and 'several values' in row['detail']))
        if q.qid in ('Overlap', 'Chain'):
            ok = ok and row['status'] == 'INCONCLUSIVE'
    else:
        ok = row['status'] == 'ANSWERED' and row['level'] in ('EXACT', 'BOUNDED', 'EXHAUSTIVE')
        if isinstance(target, str):
            ok = ok and row['answer'] == target
        else:
            m = re.fullmatch(r'(\S+)(?: \(\+/- (\S+)\))?', row['answer'] or '')
            ok = ok and bool(m)
            if ok:
                p, t = target
                mid, rad = Fraction(m[1]), Fraction(m[2] or '0')
                ok = 0 <= rad < Fraction(1, 10**7) and mid > rad and (mid-rad)**p <= t <= (mid+rad)**p
    print('ok' if ok else 'FAIL', q.qid, row['status'], row['answer'], row['level'], row.get('detail'))
    failed += not ok
sys.exit(int(bool(failed)))
