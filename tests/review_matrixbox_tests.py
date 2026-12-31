"""An unresolved determinant is not a proof that every matrix is singular."""
from fractions import Fraction
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from quod import program
from quod.evaluate import Ev, Inconclusive, NoValue
from quod.interval import I

src = (Path(__file__).parent / 'review' / 'matrixbox.flk').read_text(encoding='utf8')
expected = dict(T04=('true', 0, 1), T05=('false', 0, 1))
for i, (a, b) in enumerate([(-3, -1), (1, 4), (-2, 2)]):
    # The first diagonal entry vanishes only at the lower endpoint.
    matrix = f'[[x-({a}),0],[0,1]]'
    for prefix, claim, want in [('Some', f'exists x < {b}', 'true'), ('All', f'forall x = {b}', 'false')]:
        name = f'{prefix}{i}'
        expected[name] = (want, a, b)
        src += (f'\nquestion {name}\nvar x in [{a},{b}]\ngiven linsolve({matrix}, [1,1])[0] > 0\n'
                f'find t = {claim}\nanswer t\nend\n')

shared, qs = program.parse_program(src, 'matrixbox')
assert [q.qid for q in qs] == list(expected)
failed = 0
for q in qs:
    r = program.run_question(q, shared)
    answer, a, b = expected[q.qid]
    ok = (r['status'] == 'ANSWERED' and r['answer'] == answer and r['level'] == 'EXACT'
          and r.get('witness') is not None and a < Fraction(r['witness']['x']) < b)
    failed += not ok
    print('ok' if ok else 'FAIL', q.qid, r['status'], r['answer'], r['level'], r.get('witness'), r.get('detail'))

ev = Ev(mode='interval')
for x, want in [(I(0), NoValue), (I(0,1), Inconclusive), (I(-2,3), Inconclusive), (I(2), None)]:
    try:
        v, = ev.b_linsolve([[x]], [I(1)])
        value = I.of(v)
        ok = want is None and value.lo <= 0.5 <= value.hi and value.width < 1e-12
    except (NoValue, Inconclusive) as ex:
        ok = type(ex) is want
    failed += not ok
    print('ok' if ok else 'FAIL', 'interval determinant', x)
sys.exit(int(bool(failed)))
