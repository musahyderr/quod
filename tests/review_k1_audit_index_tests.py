"""A negative position needs an explicit convention before K1 can endorse it."""
from pathlib import Path
import sys

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
from quod import program, k1status

src = root / 'tests/review/k1_audit_index.flk'
shared, qs = program.parse_program(src.read_text(encoding='utf8'), src.name)
rows = {q.qid: program.run_question(q, shared) for q in qs}
bad = []


def check(name, ok):
    print('ok' if ok else 'FAIL', name)
    if not ok:
        bad.append(name)


for name in ('F21', 'N01', 'N02', 'N03', 'N08', 'N09', 'N11', 'N12'):
    row = rows[name]
    check(name + ' no silent wraparound, got ' + str(row.get('answer')),
          not row.get('k1_mark') and 'k1_receipt' not in row)
for name in ('N06', 'N07'):
    check(name + ' out of range', not rows[name].get('k1_mark'))
for name, value in dict(N04='0', N05='1', N10='2', N13='6').items():
    check(name + ' valid position', k1status.marked(rows[name]) and rows[name]['answer'] == value)
sys.exit(int(bool(bad)))
