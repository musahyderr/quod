from pathlib import Path
import sys

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
from quod import program

src = (root / 'tests/review/complex_rank.flk').read_text(encoding='utf8')
expected = dict(R4006=2, R4021=2, Multiple=1, Wide=2, Tall=1, Fractions=1,
                Tiny=2, IrrationalRank=None, Zero=0, Imaginary=1)
for k in (-5, -1, 2, 7):
    # [ki,-k^2] = ki * [1,ki]. Adding 1 to the last entry makes det = 1.
    for delta in (0, 1):
        name = 'Family' + ('N' if k < 0 else 'P') + str(abs(k)) + 'D' + str(delta)
        x = f'({k})*i'
        src += f'\nquestion {name}\nanswer rank([[1,{x}],[{x},{delta-k*k}]])\nend\n'
        expected[name] = 1 + delta

shared, questions = program.parse_program(src, 'complex_rank.flk')
assert [q.qid for q in questions] == list(expected)
failed = 0
for q in questions:
    row = program.run_question(q, shared)
    want = expected[q.qid]
    if want is None:
        ok = ((row['status'] == 'INCONCLUSIVE' and row['answer'] is None
               and 'rank' in row.get('detail', '') and 'complex' in row['detail'])
              or (row['status'] == 'ANSWERED' and row['answer'] == '2'
                  and row['level'] in ('EXACT', 'BOUNDED')))
    else:
        ok = row['status'] == 'ANSWERED' and row['answer'] == str(want) and row['level'] == 'EXACT'
    print('ok' if ok else 'FAIL', q.qid, row['status'], row['answer'], row['level'], row.get('detail'))
    failed += not ok

sys.exit(int(bool(failed)))
