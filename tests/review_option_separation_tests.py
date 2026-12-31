"""A surviving option can still be proved wrong using tighter enclosures."""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from quod import program

src = (Path(__file__).parent / 'review/option_separation.flk').read_text(encoding='utf8')
want = dict(T28=None, Shift=None, Pick=None, Exact='2', CloseRight='2', Alias=None)
for j, power in enumerate([25, 70, 110, 240]):
    for side, sign in enumerate(['+', '-']):
        key = 'Near' + str(j) + str(side)
        src += f'\nquestion {key}\nanswer sqrt(7)\noptions 1 | sqrt(7){sign}1/10^{power}\nend\n'
        want[key] = None
sh, qs = program.parse_program(src, 'option_separation')
assert [q.qid for q in qs] == list(want)
failed = 0
for q in qs:
    row = program.run_question(q, sh)
    t = want[q.qid]
    if t is None:
        ok = (row['status'] == 'NO_OPTION' and row['answer'] is None and row.get('option') is None
              and not row.get('elimination') and row.get('refined_bits', 0) > 0)
    else:
        ok = row['status'] == 'ANSWERED' and row['answer'] == t and row.get('option') == int(t)
    print('ok' if ok else 'FAIL', q.qid, row['status'], row['answer'], row['level'], row.get('detail'))
    failed += not ok
sys.exit(int(bool(failed)))
