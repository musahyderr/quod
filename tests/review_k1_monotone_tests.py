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

src = root / 'tests/review/k1_monotone.flk'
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


for name, v in dict(rootDomain=-1, upper=0, logDomain=1, magnitude=1).items():
    mark(name, v)
for name, wrong in [('negative', '1'), ('zero', '0'), ('nonzero', '2')]:
    row = dict(q=name, status='ANSWERED', level='EXACT', value=wrong, answer=wrong)
    k1runner.attach(questions[name], shared, row)
    check(name + ' no mark', not row.get('k1_mark'))
damage('logDomain', 'missing strict positivity', lambda s: s['inputs'][0][-1].pop(-2))
damage('rootDomain', 'wrong domain maximum',
       lambda s: (s.update(result=[0, 0]), s['inputs'][1].__setitem__(0, 0)), '0')
damage('magnitude', 'sign flip', lambda s: s['inputs'][0][-1][-1].__setitem__(0, '<='))
sys.exit(int(bool(bad)))
