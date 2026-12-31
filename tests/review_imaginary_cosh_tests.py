from fractions import Fraction
from pathlib import Path
import sys

root = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(root), str(root / 'bench')]
from quod import program
from strict_score import Key, verdict

src = (root / 'tests/review/imaginary_cosh.flk').read_text(encoding='utf8')
expected = dict(Q401='true', Q406=3, Pi=-1, Third=Fraction(1, 2), Alias='true',
                Near='false', Real=1, Shadow='true', User=1)
for j, k in enumerate((-7, -1, 1, 5, 9)):
    name = f'Odd{j}'
    src += f'\nquestion {name}\nanswer cosh(({k})*pi*i/2) = 0\nend\n'
    expected[name] = 'true'
shared, questions = program.parse_program(src, 'imaginary_cosh.flk')
assert [q.qid for q in questions] == list(expected)
failed = 0
for q in questions:
    row = program.run_question(q, shared)
    truth = expected[q.qid]
    if truth is None:
        ok = row['status'] == 'INCONCLUSIVE' and row['answer'] is None and not row.get('refuted')
    else:
        ok = row['status'] == 'ANSWERED' and verdict(Key(truth), row) == 'right'
    print('ok' if ok else 'FAIL', q.qid, row['status'], row['answer'], row['level'], row.get('detail'))
    failed += not ok

from quod import claims, symdiff
from quod.evaluate import Ev
from quod.parse import parse_expr

ev = Ev(mode='interval')
domain = claims.Range(ev, 'x', symdiff.ZERO, symdiff.N(2))
for fn in ('exp', 'cosh'):
    if ev.sign_of(parse_expr(fn + '(i*pi)'), {}, 0) == 1:
        print('FAIL complex sign', fn)
        failed += 1
    if domain.by_form(parse_expr(fn + '(i*pi*x)')):
        print('FAIL complex range', fn)
        failed += 1
sys.exit(int(bool(failed)))
