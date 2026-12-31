from fractions import Fraction
from pathlib import Path
import sys

root = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(root), str(root / 'bench')]
from quod import program
from strict_score import Key, verdict

src = (root / 'tests/review/derivative_order.flk').read_text(encoding='utf8')
expected = dict(P08=None, Negative=None, Second=12, Zero=9)
for k in (1, 2, 3):
    name = f'Fractional{k}'
    src += f'\nquestion {name}\nvar x in [-2,2]\ngiven deriv(x^{k+1},x,x,{k}.25) = 1\nfind s = solutions x\nanswer s\nend\n'
    expected[name] = None
shared, questions = program.parse_program(src, 'derivative_order.flk')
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

from quod import jets
from quod.finite_math import Unsupported
from quod.parse import parse_expr

for expr in ['x^3,x,2,2.5', 'x^3,x,1.5,2', '1.5*x^3,x,2,2', 'x^2.5,x,2,2']:
    try:
        jets.solve(jets.parameters(parse_expr('deriv(' + expr + ')')))
    except Unsupported:
        continue
    print('FAIL truncated jet', expr)
    failed += 1
assert jets.solve(jets.parameters(parse_expr('deriv(x^3,x,2,2)'))) == 12

sys.exit(int(bool(failed)))
