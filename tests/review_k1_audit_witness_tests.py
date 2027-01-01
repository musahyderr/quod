"""A marked result should never display a point that contradicts the proof."""
from copy import deepcopy
from pathlib import Path
import json
import sys

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
from quod import program, k1runner, k1status

src = root / 'tests/review/k1_audit_witness.flk'
shared, qs = program.parse_program(src.read_text(encoding='utf8'), src.name)
bad = []


def check(name, ok):
    print('ok' if ok else 'FAIL', name)
    if not ok:
        bad.append(name)


for q in qs:
    name = q.qid
    old = program.run_question(q, shared)
    check(name + ' original', k1status.marked(old) and old.get('witness')
          and old['answer'] == {'P12': 'false', 'P18': 'true'}[name])
    row = deepcopy(old)
    # At 0, x^2 < 1 holds. At (0,0), x+y=1 fails.
    wrong = {key: '0' for key in old['witness']}
    row['witness'] = dict(wrong)
    try:
        counted = k1status.coverage(shared, [q], [row])['checked'] != 0
    except ValueError:
        counted = False
    check(name + ' saved row with wrong displayed witness', not counted)
    k1runner.attach(q, shared, row)
    check(name + ' replay must remove, repair or decline',
          not row.get('k1_mark') or row.get('witness') != wrong)
    for both in (False, True):
        row = deepcopy(old)
        if both:
            row['witness'] = dict(wrong)
        step = json.loads(row['k1']['proof'])
        step['inputs'][1][1] = [0] * len(wrong)
        row['k1']['proof'] = json.dumps(step)
        k1runner.attach(q, shared, row)
        check(name + (' both points' if both else ' proof point'),
              not row.get('k1_mark') and 'k1_receipt' not in row)
sys.exit(int(bool(bad)))
