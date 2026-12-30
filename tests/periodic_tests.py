"""suminf with floor, ceil and mod of an affine function of k, and with a short finite sum inside:
the exact answer must equal the limit of the partial sums; anything else stays refused."""
import os, sys, math
from fractions import Fraction as F
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from quod import program


def run(e):
    sh, (q,) = program.parse_program('question t\nanswer %s\nend\n' % e, 't')
    return program.run_question(q, sh)


def fl(x):
    return math.floor(x)


def cl(x):
    return math.ceil(x)


def md(x, c):
    return x - c * math.floor(F(x) / c)


cases = [
    ('suminf(floor(k/4)/3^k, k, 0)', lambda k: F(fl(F(k, 4))) / 3 ** k, 0),
    ('suminf(mod(k, 3)/2^k, k, 0)', lambda k: F(md(k, 3)) / 2 ** k, 0),
    ('suminf(k*floor((2k + 1)/3)/5^k, k, 2)', lambda k: k * F(fl(F(2 * k + 1, 3))) / 5 ** k, 2),
    ('suminf(ceil(k/2)*(-1/3)^k, k, 1)', lambda k: cl(F(k, 2)) * F(-1, 3) ** k, 1),
    ('suminf(mod(5k + 2, 7)/2^k + floor(k/6)/4^k, k, 3)', lambda k: F(md(5 * k + 2, 7)) / 2 ** k + F(fl(F(k, 6))) / 4 ** k, 3),
    ('suminf(sum(floor((m + r)/2)/4^m for r in 0..3), m, 1)', lambda m: sum(F(fl(F(m + r, 2))) / 4 ** m for r in range(4)), 1),
]
failed = 0
for e, term, a in cases:
    want = sum(term(k) for k in range(a, a + 400))
    r = run(e)
    ok = r['status'] == 'ANSWERED' and r['level'] == 'EXACT' and abs(F(r['value']) - want) < F(1, 10 ** 30)
    failed += not ok
    print('ok  ' if ok else 'FAIL', e, '' if ok else (r['status'], r.get('value'), r.get('detail'), float(want)))
for e in ('suminf(mod(k/2, 3)/2^k, k, 0)', 'suminf(mod(k, 3/2)/2^k, k, 0)', 'suminf(mod(k + 1/2, 3)/2^k, k, 0)', 'suminf(floor(k^2/3)/2^k, k, 0)', 'suminf(floor(k/2)*2^k, k, 0)', 'suminf(floor(sqrt(k))/2^k, k, 0)'):
    r = run(e)
    ok = r['status'] != 'ANSWERED' or r['level'] != 'EXACT'
    failed += not ok
    print('ok  ' if ok else 'FAIL', 'not exact (mod is for whole numbers only):' if 'mod' in e else 'not exact:', e, '' if ok else (r['status'], r.get('value')))
print('%d failed' % failed)
sys.exit(1 if failed else 0)
