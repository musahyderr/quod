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

src = root / 'tests/review/k1_polyscope.flk'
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


for name, v in dict(parameter=F(-361, 400), boundary=-1, discreteSum=10, signed=2).items():
    mark(name, v)
for name in ('partial', 'undefined'):
    check(name + ' not marked', not rows[name].get('k1_mark'))
damage('discreteSum', 'incorrect constant coefficient', lambda s: s['inputs'][0][2].__setitem__(0, 54))
damage('parameter', 'fake zero', lambda s: (s.update(result=[0, 0]),
       s['inputs'][1].__setitem__(0, 0)), '0')
q = questions['discreteSum']
for replace in ('sum((x-x)^2 for x in 1..5)', 'sum((x-k)^2 for k in 1..4)'):
    source = src.read_text().replace('sum((x-k)^2 for k in 1..5)', replace)
    altered = program.parse_program(source, src.name)[1][2]
    row = deepcopy(rows['discreteSum'])
    k1runner.attach(altered, shared, row)
    check(replace + ' cannot reuse proof', not row.get('k1_mark'))
sys.exit(int(bool(bad)))
