"""Policy A scopes the mark to the code and preserves explicit reading notes."""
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


mark = 'checked by K1 — only the maths of the code as written'
check('B02 answered as before', rows['B02'].get('status') == 'ANSWERED'
      and rows['B02'].get('answer') == '3' and rows['B02'].get('level') == 'EXHAUSTIVE')
check('B02 naturals convention', 'C1' in rows['B02'].get('conventions', [])
      and not rows['B02'].get('k1_mark'))
for name, answer in dict(B04='9', B05='3', B09='3', B10='1', B11='9', B12='3').items():
    reading = {'B09': 'reading: "between 1 and 3" includes both ends',
               'B10': 'reading: "between 1 and 3" excludes both ends'}.get(name)
    expected = mark + (' | ' + reading if reading else '')
    check(name + ' code as written', k1status.marked(rows[name])
          and rows[name]['answer'] == answer and rows[name].get('k1_mark') == expected)
for name, flag in dict(B01='C1', B06='C42', B07='C29').items():
    check(name + ' convention detected', flag in rows[name].get('conventions', [])
          and not rows[name].get('k1_mark'))
for name, answer in dict(B03='3', B13='3', B14='1', B16='9').items():
    check(name + ' unambiguous', k1status.marked(rows[name]) and rows[name]['answer'] == answer)
check('B15 two readings disagree', not rows['B15'].get('k1_mark') and rows['B15']['answer'] is None)
sys.exit(int(bool(bad)))
