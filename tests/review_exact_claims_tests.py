from fractions import Fraction
from pathlib import Path
import sys

root = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(root), str(root / 'bench')]
from flint import ctx
from quod import program
from strict_score import Key, verdict

src = (root / 'tests/review/exact_claims.flk').read_text(encoding='utf8')
expected = dict(Q111='false', Q112='true', Q114='false', Q115='false', Q117='true',
                Q116='false', Q118='false', Q120='true', Q119='false', Q123=1,
                Q124=1, Q210='false', Q211='false', Q410='false', Q412='false',
                Radical='true', TinyTol='true', Negative='true', Range='false', NoPoint='true')
for n, sign in [(17, '+'), (23, '-'), (37, '+'), (65, '-')]:
    for name, body in [('Sine', f'closed_form(sin(pi/6),1/2{sign}1/10^{n})'),
                       ('Root', f'identity(x/sqrt(3),(1/3{sign}1/10^{n})*sqrt(3)*x,x)')]:
        qid = name + str(n)
        src += f'\nquestion {qid}\nanswer {body}\nend\n'
        expected[qid] = 'false'
shared, questions = program.parse_program(src, 'exact_claims.flk')
assert [q.qid for q in questions] == list(expected)
failed = 0
for q in questions:
    precision = ctx.prec
    row = program.run_question(q, shared)
    assert ctx.prec == precision
    truth = expected[q.qid]
    ok = row['status'] == 'ANSWERED' and verdict(Key(truth), row) == 'right'
    if truth == 'false' or q.qid == 'Q123':
        ok = ok and row['level'] == 'BOUNDED'
    elif q.qid in ('Q112', 'Q117', 'Q120'):
        ok = ok and row['level'] == 'EXACT'
    print('ok' if ok else 'FAIL', q.qid, row['status'], row['answer'], row['level'], row.get('detail'))
    failed += not ok

from quod.claims import Normal
from quod.parse import parse_expr

for expr in ('sqrt(1/3)', '1/sqrt(2)', 'sin(pi/6)', 'cos(pi/3)'):
    poly, _ = Normal(None, None).read(parse_expr(expr))
    exact = bool(poly) and all(isinstance(c, Fraction) for c in poly.values())
    print('ok' if exact else 'FAIL', 'rational coefficients', expr, poly)
    failed += not exact

sys.exit(int(bool(failed)))
