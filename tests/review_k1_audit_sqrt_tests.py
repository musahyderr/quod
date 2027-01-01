"""Engine-only discrepancies. K1 already rejects these wrong answers."""
from fractions import Fraction as F
from pathlib import Path
import sys

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
from quod import program, k1status
from quod.k1scalar import printed

src = root / 'tests/review/k1_audit_sqrt.flk'
shared, qs = program.parse_program(src.read_text(encoding='utf8'), src.name)
rows = {q.qid: program.run_question(q, shared) for q in qs}
bad = []


def check(name, ok):
    print('ok' if ok else 'FAIL', name)
    if not ok:
        bad.append(name)


def correct(row, value):
    if row.get('status') != 'ANSWERED':
        return False
    if value.startswith('['):
        return row['answer'] == value
    lo, hi = printed(row['answer'])
    return lo <= F(value) <= hi


for name, value in dict(Z01='1', Z02='[0]', Z04='2', Z05='[0, 2]', Z07='1',
                        Z08='1', Z10='0').items():
    row = rows[name]
    ok = correct(row, value)
    check(name + ' K1 never endorses a wrong value', ok or not row.get('k1_mark'))
    check(name + ' real domain or refusal', ok or row['status'] != 'ANSWERED')
for name, value in dict(Z03='1', Z06='2', Z09='1', Z11='0', Z12='0').items():
    check(name + ' control', k1status.marked(rows[name]) and correct(rows[name], value))
sys.exit(int(bool(bad)))
