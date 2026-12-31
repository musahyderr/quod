from fractions import Fraction
from pathlib import Path
import sys

root = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(root), str(root / 'bench')]
from quod import program
from strict_score import Key, verdict

src = (root / 'tests/review/oscillation.flk').read_text(encoding='utf8')
expected = dict(T29=None, Shift=None, Far=None, Square=None, Tiny=Fraction(1, 10**12),
                Squeeze=0, Decay=0, Cancel=1)
for k in (11, 16, 23):
    name = f'Wave{k}'
    src += f'\nquestion {name}\nanswer limit(-cos(3/x)/10^{k},x,0,-1)\nend\n'
    expected[name] = None
shared, questions = program.parse_program(src, 'oscillation.flk')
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
