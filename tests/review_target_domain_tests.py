"""The domain of a target cannot prove the constraints inconsistent."""
from fractions import Fraction
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from quod import program

src = (Path(__file__).parent / 'review' / 'target_domain.flk').read_text(encoding='utf8')
want = dict(T09=None, Partial=None, Slow=None, MissingMax=None, MissingMin=None,
            SomeMax=(1, 1), Impossible='empty', Positive=(4, 2), MixedLog=None, Linear=None, Integer=None)
for j, (n, limit) in enumerate([(2, 2), (5, 3), (10, 4), (17, 5)]):
    for label, expr, oracle in [('Negative', f'sqrt(x-{limit})', None),
                                ('Log', f'ln(-x-{limit})', None),
                                ('Defined', 'sqrt(x)', (4, n))]:
        name = label + str(j)
        src += f'\nquestion {name}\nvar x in [0,{limit}]\ngiven x^2 = {n}\nfind v = value {expr}\nanswer v\nend\n'
        want[name] = oracle
shared, qs = program.parse_program(src, 'target_domain')
assert [q.qid for q in qs] == list(want)
failed = 0
for q in qs:
    row = program.run_question(q, shared)
    target = want[q.qid]
    detail = row.get('detail') or ''
    if target is None:
        ok = (row['answer'] is None and row.get('value') is None and not row.get('refuted')
              and row['status'] == 'INCONCLUSIVE' and 'target' in detail)
    elif target == 'empty':
        ok = row['status'] == 'ERROR' and row.get('refuted') and 'no solution' in detail
    else:
        m = re.fullmatch(r'(\S+)(?: \(\+/- (\S+)\))?', row['answer'] or '')
        ok = row['status'] == 'ANSWERED' and row['level'] in ('BOUNDED', 'EXACT', 'EXHAUSTIVE') and bool(m)
        if ok:
            p, t = target
            mid, rad = Fraction(m[1]), Fraction(m[2] or '0')
            ok = 0 <= rad < Fraction(1, 10**7) and mid > rad and (mid-rad)**p <= t <= (mid+rad)**p
    print('ok' if ok else 'FAIL', q.qid, row['status'], row['answer'], row['level'], detail)
    failed += not ok
sys.exit(int(bool(failed)))
