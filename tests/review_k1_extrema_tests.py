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

src = root / 'tests/review/k1_extrema.flk'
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


for name, v in dict(quartic=-4, strict=1, ray=2, infinity=1, constrained=3).items():
    mark(name, v)
for name in ('empty', 'missing', 'hole'):
    check(name + ' stays open', not rows[name].get('k1_mark'))
damage('quartic', 'omitted critical cut', lambda s: s['inputs'][1][1].pop(1))
damage('strict', 'sup is not max', lambda s: s['inputs'][0].__setitem__(1, 'max'))
damage('ray', 'wrong bound and candidate',
       lambda s: (s.update(result=[3, 3]), s['inputs'][1].__setitem__(0, 3)), '3')
damage('constrained', 'deleted constraint', lambda s: s['inputs'][0][-1].pop())
sys.exit(int(bool(bad)))
