"""Optional policy tests for an unqualified mark on ambiguous wording."""
from pathlib import Path
import sys

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
from quod import program, k1status

src = root / 'tests/review/k1_audit_wording.flk'
shared, qs = program.parse_program(src.read_text(encoding='utf8'), src.name)
rows = {q.qid: program.run_question(q, shared) for q in qs}
bad = []


def check(name, ok):
    print('ok' if ok else 'FAIL', name)
    if not ok:
        bad.append(name)


for name in ('B02', 'B04', 'B05', 'B09', 'B10', 'B11', 'B12'):
    check(name + ' no unqualified mark on one interpretation', not rows[name].get('k1_mark'))
for name, flag in dict(B01='C1', B06='C42', B07='C29').items():
    check(name + ' convention detected', flag in rows[name].get('conventions', [])
          and not rows[name].get('k1_mark'))
for name, answer in dict(B03='3', B13='3', B14='1', B16='9').items():
    check(name + ' unambiguous', k1status.marked(rows[name]) and rows[name]['answer'] == answer)
check('B15 two readings disagree', not rows['B15'].get('k1_mark') and rows['B15']['answer'] is None)
sys.exit(int(bool(bad)))
