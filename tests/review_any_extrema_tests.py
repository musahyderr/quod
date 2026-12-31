"""An item that is true on an entire box proves membership throughout it."""
from pathlib import Path
from fractions import Fraction
import sys
import re
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from quod import program

src = (Path(__file__).parent / 'review/any_extrema.flk').read_text(encoding='utf8')
want = dict(Long=4, Short=Fraction(5, 2), Open=None, Strict=None)
for j, a in enumerate([2, 5, 9]):
    for sign in [1, -1]:
        name = 'Edge' + str(j) + ('Pos' if sign == 1 else 'Neg')
        b = 2*a + 3
        src += f'\nquestion {name}\nvar x in [0,{b}/2]\ngiven any(ln(x-k)>0 for k in {a}..{a+3})\n'
        src += f'find m = {"max x" if sign == 1 else "min -x"}\nanswer m\nend\n'
        want[name] = Fraction(sign*b, 2)
sh, qs = program.parse_program(src, 'any_extrema')
assert [q.qid for q in qs] == list(want)
failed = 0
for q in qs:
    row = program.run_question(q, sh)
    t = want[q.qid]
    if t is None:
        ok = (row['status'] in ('INCONCLUSIVE', 'ERROR') and row['answer'] is None
              and 'engine fault' not in str(row.get('detail')))
    else:
        m = re.fullmatch(r'(\S+)(?: \(\+/- (\S+)\))?', row['answer'] or '')
        ok = row['status'] == 'ANSWERED' and row['level'] in ('EXACT', 'BOUNDED') and bool(m)
        if ok:
            mid, rad = Fraction(m[1]), Fraction(m[2] or 0)
            ok = abs(mid - t) <= rad < Fraction(1, 10**7)
    print('ok' if ok else 'FAIL', q.qid, row['status'], row['answer'], row['level'], row.get('detail'))
    failed += not ok
sys.exit(int(bool(failed)))
