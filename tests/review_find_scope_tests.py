from fractions import Fraction
from pathlib import Path
import sys

root = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(root), str(root / 'bench')]
from quod import program
from strict_score import Key, verdict

src = (root / 'tests/review/find_scope.flk').read_text(encoding='utf8')
from flint import arb, ctx

with ctx.workprec(180):
    distance = arb(17).sqrt()
expected = dict(Q110=[0, 1], Q206=[0, 4], Q207=4, Q208=[0, 4], Q209=[1, 4], Q212=1,
                Q213=8, Q306=[1, distance], Q309=distance, Q406=[0, 16], Q407=0, Q413='true',
                Q512=[Fraction(7, 3), 4], Q509=Fraction(7, 3), Q513=[0, Fraction(25, 4)],
                Q514=0, Q612=['true', 'true', 'false'], Q615='false',
                VarianceMin=0, OpenMean=None, OpenMax=None, OpenSup=3, OpenMin=None, OpenInf=-3, Period=['true', 'true'],
                LaterExists='true', FirstForall=['true', 'true'])
for width in (2, 4, 7):
    for order in ('LH', 'HL'):
        name = f'Box{width}{order}'
        lines = {'L': 'find lo = min x', 'H': 'find hi = max x'}
        src += (f'\nquestion {name}\nvar n in 0..{width}\nvar x in [-10,10]\n'
                f'given n-9 <= x <= 9-n\n{lines[order[0]]}\n{lines[order[1]]}\nanswer [lo,hi]\nend\n')
        expected[name] = [-9, 9]
shared, questions = program.parse_program(src, 'find_scope.flk')
assert [q.qid for q in questions] == list(expected)
failed = 0
for q in questions:
    row = program.run_question(q, shared)
    truth = expected[q.qid]
    if truth is None:
        ok = (row['status'] == 'INCONCLUSIVE' and row['answer'] is None
              and not row.get('refuted') and 'reached' in row.get('detail', ''))
    else:
        ok = row['status'] == 'ANSWERED' and verdict(Key(truth), row) == 'right'
    print('ok' if ok else 'FAIL', q.qid, row['status'], row['answer'], row['level'], row.get('detail'))
    failed += not ok

sys.exit(int(bool(failed)))
