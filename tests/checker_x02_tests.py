"""Checker soundness, audit 81321db X02, X03, X04, X07: the Python replayer must reject each forged certificate
from the audit and still accept the genuine ones, including legitimate edge cases (repeated +-1 roots,
singleton intervals, exact lower factor 1).

  python -I -B tests/checker_x02_tests.py
"""
import copy
import os
import sys
from fractions import Fraction as F

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from quod.exactcore import check, circle, cplx, real  # noqa: E402
from quod.exactcore.series import series_sum  # noqa: E402

FAILED = []


def expect(name, cond):
    print('%s %s' % ('PASS' if cond else 'FAIL', name))
    if not cond:
        FAILED.append(name)


def ok(c):
    return check.check_certificate(c) is True


# X02: negative lower factors multiplied into a positive lower bound excluded the exact measure M = 2
c = cplx.mahler_measure([-2, -1, 1]).certificate
m = copy.deepcopy(c)
m['interval'] = [F(201, 100), F(3)]
m['factors'][0] = [(F(-2), fh) for fl, fh in m['factors'][0]]
expect('X02 genuine Mahler certificate of (x-2)(x+1) replays', ok(c))
expect('X02 negative lower factors with interval [2.01, 3] rejected', not ok(m))
m = copy.deepcopy(c)
m['interval'] = [m['interval'][1], m['interval'][0]]
expect('X02 reversed Mahler interval rejected', not ok(m) or c['interval'][0] == c['interval'][1])
for p in ([1, 1, 0, -1, -1, -1, -1, -1, 0, 1, 1], [-1, -1, 1], [1, 0, 1]):
    expect('X02 control mahler(%s) replays' % p, ok(cplx.mahler_measure(p).certificate))

# X03: peeling 2 and 1/2 counted two off-circle roots as on-circle
c = circle.count_unit_circle([2, -5, 2]).certificate
m = copy.deepcopy(c)
m['peeled'], m['gp'], m['counts'] = [2, F(1, 2)], [2], {'inside': 0, 'on': 2, 'outside': 0}
expect('X03 genuine unit-circle certificate of 2x^2-5x+2 replays', ok(c))
expect('X03 peel values 2 and 1/2 rejected', not ok(m))
rep = [2, -5, 2]
for f in ([-1, 1], [-1, 1], [1, 1]):           # (x-1)^2 (x+1) (2x^2-5x+2): repeated legitimate +-1 roots
    out = [0] * (len(rep) + 1)
    for i, a in enumerate(rep):
        out[i] += a * f[0]
        out[i + 1] += a * f[1]
    rep = out
r = circle.count_unit_circle(rep)
expect('X03 control with repeated +-1 roots replays (on = 3)', ok(r.certificate) and r.value.get('on', r.value) == 3
       if isinstance(r.value, dict) else ok(r.certificate))

# X04: rational/alternating methods ignored the recorded monomial base s
for term, forged in (('1/k^2', '2^k/k^2'), ('(-1)^k/k', '2^k/k')):
    c = series_sum(term, 1, F(1, 10 ** 8)).certificate
    m = copy.deepcopy(c)
    m['term'] = forged
    m['groups'][0]['mono']['s'] = 2
    expect('X04 genuine series %s replays' % term, ok(c))
    expect('X04 forged divergent %s rejected' % forged, not ok(m))
for term in ('k^2/2^k', 'exp(-k)', '(-1)^k*k/(k^2+1)'):
    expect('X04 control series %s replays' % term, ok(series_sum(term, 0, F(1, 10 ** 8)).certificate))

# X07: a reversed interval verified a negative root count
c = real.count_real_roots([0, 1], -1, 1).certificate
m = copy.deepcopy(c)
m['a'], m['b'], m['counts'], m['count'] = 1, -1, [-1], -1
expect('X07 genuine real-root count replays', ok(c))
expect('X07 reversed interval with count -1 rejected', not ok(m))
expect('X07 control singleton interval [0, 0] replays', ok(real.count_real_roots([0, 1], 0, 0).certificate))
expect('X07 control infinite ends replay', ok(real.count_real_roots([-2, 0, 1]).certificate))

print('FAILED: %d' % len(FAILED) if FAILED else 'ALL PASS')
sys.exit(1 if FAILED else 0)
