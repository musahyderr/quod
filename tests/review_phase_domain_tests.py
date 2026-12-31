"""A locally constant derivative does not certify a common period."""
from fractions import Fraction
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from quod import attain, program
from quod.parse import parse_expr

src = (Path(__file__).parent / 'review/phase_domain.flk').read_text(encoding='utf8')
want = dict(P03=1, P04=1, P09=1, P19=1, P20=1, Shift=1, Whole=-1,
            Blocked=-1, Shadow=-1)
for i, (op, cut) in enumerate([('>', 12), ('<', -23), ('>=', 100), ('<=', -64)]):
    for fn, kind, angle, other, truth in [('sin', 'max', 'pi/2', '0', 1),
                                           ('cos', 'min', 'pi', '0', -1)]:
        name = fn.upper() + str(i)
        src += f'\nquestion {name}\nvar x in R\nfind m = {kind} {fn}(cases(x {op} {cut},{angle},{other}))\nanswer m\nend\n'
        want[name] = truth
sh, qs = program.parse_program(src, 'phase_domain')
assert [q.qid for q in qs] == list(want)
failed = 0
for q in qs:
    row = program.run_question(q, sh)
    match = re.fullmatch(r'(\S+)(?: \(\+/- (\S+)\))?', row['answer'] or '')
    ok = row['status'] == 'ANSWERED' and row['level'] in ('EXACT', 'BOUNDED') and bool(match)
    if ok:
        mid, radius = Fraction(match[1]), Fraction(match[2] or '0')
        ok = abs(mid - want[q.qid]) <= radius < Fraction(1, 10**7)
    print('ok' if ok else 'FAIL', q.qid, row['status'], row['answer'], row['level'], row.get('detail'))
    failed += not ok

for expr, turns in [('sin(cases(x>10,pi,0))', 0), ('cos(sgn(x-10)-1)', 0),
                    ('sin(x/2+ceil(x/10))', 0), ('cos(floor(x/10))', 0),
                    ('cos(x+0/(x-9))', 0), ('sin(x)+0/(x-2)', 0),
                    ('sin(x/3+pi/4)', 3), ('cos(2*x/5)', 5),
                    ('cos(x/2)+sin(x/3)+0*x', 6)]:
    e = parse_expr(expr)
    if attain.periodic(e, 'x') != bool(turns) or attain.turns([e], 'x') != turns:
        print('Incorrect period decision', expr, turns)
        failed += 1
if attain.turns([parse_expr('sin(x)'), parse_expr('cos(sgn(x-8))>0')], 'x'):
    print('A restriction was omitted from the common period')
    failed += 1
sys.exit(int(bool(failed)))
