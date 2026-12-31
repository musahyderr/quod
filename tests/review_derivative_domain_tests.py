from fractions import Fraction
from pathlib import Path
import sys

root = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(root), str(root / 'bench')]
from quod import program
from strict_score import Key, verdict

src = (root / 'tests/review/derivative_domain.flk').read_text(encoding='utf8')
expected = dict(Regular=0, P12=None, P13=None, P14=None, P15=None, P17=None,
                ValidPath=Fraction(1, 2), Reverse=Fraction(-1, 2), Safe=1, Ordered=1, Alias=None, High=None)
for k in (1, 2, 3):
    name = f'Pole{k}'
    src += f'\nquestion {name}\nanswer deriv(integral(1/(t-{k}),t,{k-1},x),x,{k+1})\nend\n'
    expected[name] = None
    name = f'Offset{k}'
    src += f'\nquestion {name}\nanswer deriv(x^2+{k}/({k}-{k}),x,{-k})\nend\n'
    expected[name] = None
shared, questions = program.parse_program(src, 'derivative_domain.flk')
assert [q.qid for q in questions] == list(expected)
failed = 0
for q in questions:
    row = program.run_question(q, shared)
    truth = expected[q.qid]
    if truth is None:
        ok = row['status'] == 'INCONCLUSIVE' and row['answer'] is None and not row.get('refuted')
    else:
        ok = row['status'] == 'ANSWERED' and verdict(Key(truth), row) == 'right'
    if q.qid == 'Regular':
        ok = ok and row['level'] == 'EXACT'
    print('ok' if ok else 'FAIL', q.qid, row['status'], row['answer'], row['level'], row.get('detail'))
    failed += not ok

sys.exit(int(bool(failed)))
