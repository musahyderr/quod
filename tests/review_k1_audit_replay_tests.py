"""Replay must obey the same question eligibility checks as a new run."""
from copy import deepcopy
from pathlib import Path
import sys

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
from quod import program, k1runner, k1status

src = root / 'tests/review/k1_audit_archive.flk'
base = src.read_text(encoding='utf8')
bad = []


def check(name, ok):
    print('ok' if ok else 'FAIL', name)
    if not ok:
        bad.append(name)


def parse(text):
    shared, (q,) = program.parse_program(text, src.name)
    return shared, q


shared, q = parse(base)
old = program.run_question(q, shared)
check('baseline count', old.get('answer') == '3' and k1status.marked(old))


def replay(name, text, status, convention=None):
    s, edited = parse(text)
    fresh = program.run_question(edited, s)
    check(name + ' fresh', fresh['status'] == status and not fresh.get('k1_mark')
          and (not convention or convention in fresh.get('conventions', [])))
    row = deepcopy(old)
    k1runner.attach(edited, s, row)
    check(name + ' replay', not row.get('k1_mark') and 'k1_receipt' not in row)


for answer in ('c+1', 'c'):
    replay('extra answer ' + answer, base.replace('answer c', 'answer ' + answer + '\nanswer c'),
           'PROGRAM_ERROR')
for tag, note in [('C1', 'Count the natural numbers below 4.'), ('C29', 'terms count from 1'),
                  ('C42', 'C42'), ('C17', 'C17'), ('C32', 'C32')]:
    replay(tag, base.replace('var n', 'note ' + note + '\nvar n'), 'ANSWERED', tag)
for field, replacement in [('answer', '2'), ('value', '2'), ('q', 'other'), ('level', 'TESTED')]:
    row = deepcopy(old)
    row[field] = replacement
    k1runner.attach(q, shared, row)
    check('edited ' + field, not row.get('k1_mark') and 'k1_receipt' not in row)
for new in ('n<3', 'n>=2'):
    s, edited = parse(base.replace('n<=3', new))
    row = deepcopy(old)
    k1runner.attach(edited, s, row)
    check('changed condition ' + new, not row.get('k1_mark') and 'k1_receipt' not in row)
row = deepcopy(old)
row['k1_receipt'] = 'stale'
k1runner.attach(q, shared, row)
check('valid fresh replay', k1status.marked(row) and k1status.coverage(shared, [q], [row])['checked'] == 1)
sys.exit(int(bool(bad)))
