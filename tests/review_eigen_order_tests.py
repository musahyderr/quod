from fractions import Fraction
from pathlib import Path
import sys

root = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(root), str(root / 'bench')]
from quod import program
from strict_score import Key, verdict

src = (root / 'tests/review/eigen_order.flk').read_text(encoding='utf8')
expected = dict(Q501=0, Lower=0, Higher=0, Tie=-1, Repeat=1)
for j, a in enumerate(['-1/3', '2/7', '1/11', '-4/5']):
    for k, truth in enumerate([-2, 0, 2]):
        name = f'Tie{j}At{k}'
        src += (f'\nquestion {name}\nA := [[{a},-2,0],[2,{a},0],[0,0,{a}]]\n'
                f'answer im(eigenvalues(A)[{k}])\nend\n')
        expected[name] = truth
shared, questions = program.parse_program(src, 'eigen_order.flk')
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

sys.exit(int(bool(failed)))
