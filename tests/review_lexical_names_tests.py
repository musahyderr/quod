from fractions import Fraction
from pathlib import Path
import sys

root = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(root), str(root / 'bench')]
from quod import program
from strict_score import Key, verdict

src = (root / 'tests/review/lexical_names.flk').read_text(encoding='utf8')
expected = dict(Q109=7, Q209=2, Q306=Fraction(1, 2), Q308=12, Q408=4, Q508=6, Q609=2,
                Nested=1, Outer=11, Builtin=6)
for k in (2, 3, 4):
    name = f'Index{k}'
    src += f'\nquestion {name}\nf(n) := sum(n*j for j in 1..{k})\nanswer suminf(f(j)/2^j,j,1)\nend\n'
    expected[name] = k * (k+1)
shared, questions = program.parse_program(src, 'lexical_names.flk')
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
