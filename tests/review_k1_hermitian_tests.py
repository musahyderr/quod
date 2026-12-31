"""Fresh, source-bound K1 replay, including coordinated certificate mutations."""
from copy import deepcopy
from fractions import Fraction as F
import json
from pathlib import Path
import sys

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
from quod import program, k1runner, k1status
from quod.k1scalar import printed

src = root / 'tests/review/k1_hermitian.flk'
shared, qs = program.parse_program(src.read_text(encoding='utf8'), src.name)
questions = {q.qid: q for q in qs}
rows = {q.qid: program.run_question(q, shared) for q in qs}
bad = []


def check(name, ok):
    print('ok' if ok else 'FAIL', name)
    if not ok:
        bad.append(name)


def mark(name, value):
    row = rows[name]
    if isinstance(value, str):
        right = row.get('answer') == value
    else:
        a, b = printed(row['answer'])
        right = a <= value <= b
    check(name + ' original answer', right)
    check(name + ' independently replayed', k1status.marked(row))


def damage(name, why, change, answer=None):
    row = deepcopy(rows[name])
    if 'k1' not in row:
        check(why, False)
        return
    prefix = row['k1']['proof'].splitlines()
    step = json.loads(prefix.pop())
    change(step)
    row['k1']['proof'] = '\n'.join(prefix + [json.dumps(step)])
    if answer is not None:
        row.update(answer=answer, value=answer)
    k1runner.attach(questions[name], shared, row)
    check(why, row.get('k1_status') == 'REJECT' and not row.get('k1_mark')
          and 'k1_receipt' not in row)


for name, v in dict(length=5, isometry='true', projection=F(1, 3), direction=F(-1, 3),
                    unitary=1, realDot=14, determinant=-2).items():
    mark(name, v)
a, b = printed(rows['distance']['answer'])
check('distance bounds and mark', 0 < a < b and a*a <= 2 <= b*b and k1status.marked(rows['distance']))
for name in ('notDot', 'zero', 'mismatch'):
    row = dict(q=name, status='ANSWERED', level='EXACT', value='0', answer='0')
    k1runner.attach(questions[name], shared, row)
    check(name + ' no mark', not row.get('k1_mark'))
damage('isometry', 'false norm equality', lambda s: s.update(result='FALSE'), 'false')
damage('projection', 'wrong projection', lambda s: s.update(result=1), '1')
damage('direction', 'wrong conjugation', lambda s: s.update(result='1/3'), '1/3')
damage('distance', 'false enclosure', lambda s: s.update(result=[0, 0]), '0 (+/- 0)')
sys.exit(int(bool(bad)))
