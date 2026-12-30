"""A floor or ceil whose enclosure lies inside one unit interval is that whole number exactly, so later
arithmetic and comparisons with it are decided; the evidence level stays BOUNDED (it rests on an enclosure)."""
import math, os, sys
from decimal import Decimal, getcontext
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from quod import program
getcontext().prec = 50


def run(body):
    sh, (q,) = program.parse_program('question t\n%s\nend\n' % body, 't')
    return program.run_question(q, sh)


# first n where floor(n sqrt 3) and floor(n * 97/56) differ (97/56 is a convergent of sqrt 3), by Decimal brute force
first = next(n for n in range(1, 10 ** 5) if math.floor(n * Decimal(3).sqrt()) != (n * 97) // 56)
cases = [
    ('answer floor(pi) - 3 != 0', 'false', 'BOUNDED'),
    ('answer floor(2*sqrt(2)) - 2 = 0', 'true', 'BOUNDED'),
    ('answer ceil(e) - floor(e) = 1', 'true', 'BOUNDED'),
    ('answer floor(1*sqrt(2)) - floor(140/99) != 0', 'false', 'BOUNDED'),
    ('answer min(n for n in 1..3000 if floor(n*sqrt(3)) - floor(97n/56) != 0)', str(first), 'BOUNDED'),
    ('answer count(n for n in 1..50 if floor(n*pi) = floor(22n/7))', str(sum(1 for n in range(1, 51) if math.floor(n * Decimal('3.14159265358979323846264338327950288')) == (22 * n) // 7)), 'BOUNDED'),
]
failed = 0
for body, want, level in cases:
    r = run(body)
    ok = r['status'] == 'ANSWERED' and (r['answer'] == want or (want[0].isdigit() and float(r['answer']) == float(want))) and r['level'] == level
    failed += not ok
    print('ok  ' if ok else 'FAIL', body, '' if ok else (r['status'], r.get('answer'), r.get('level'), (r.get('detail') or '')[:70], 'want', want, level))
# never a decision by decimals: a floor at an exact integer stays exact or is refused, never guessed
r = run('answer floor(sqrt(2)^2) - 2 = 0')
ok = r['status'] != 'ANSWERED' or r['answer'] == 'true'
failed += not ok
print('ok  ' if ok else 'FAIL', 'floor at an exact integer', r['status'], r.get('answer'))
# exact zeros stay exact: 0^2 of an exact 0 is 0, so 1/x^2 has no value at x = 0 and that point is no extremum (k42)
from quod.interval import I  # noqa: E402
ok = I(0.0).ipow(2).hi == 0 and I(0.0).ipow(3).lo == 0 == I(0.0).ipow(3).hi
failed += not ok
print('ok  ' if ok else 'FAIL', 'exact zero power', I(0.0).ipow(2), I(0.0).ipow(3))
r = run('f(x) := 1/x^2\nanswer len(localmaxima(f, -1, 2))')
ok = r['status'] == 'ANSWERED' and r['answer'] == '0'
failed += not ok
print('ok  ' if ok else 'FAIL', 'no maximum of 1/x^2 on [-1, 2]', r['status'], r.get('answer'), (r.get('detail') or '')[:60])
print('%d failed' % failed)
sys.exit(1 if failed else 0)
