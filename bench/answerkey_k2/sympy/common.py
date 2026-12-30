import time, mpmath as mp
from sympy import Poly, symbols, Rational as R, chebyshevt_poly, factor_list
mp.mp.dps = 80
x = symbols('x')
def T(n): return Poly(chebyshevt_poly(n, x), x, domain='QQ')
def P(e): return Poly(e, x, domain='QQ')
def mpv(c): return mp.mpf(int(c.p))/int(c.q)
def roots(p, lo, hi):
    """all distinct real roots of exact polynomial p in [lo,hi], as mpf (60+ digits)"""
    out = []
    if p.degree() < 1: return out
    for f, _ in p.factor_list()[1]:
        for (a, b), _m in f.intervals(eps=R(1, 10**45)):
            r = mpv((a + b) / 2) if a != b else mpv(a)
            if lo - mp.mpf(10)**-40 <= r <= hi + mp.mpf(10)**-40: out.append(r)
    return sorted(out)
def ev(p, t): return mp.polyval([mpv(c) for c in p.all_coeffs()], t)
def out(q, *a):
    print('Q%s' % q, *a, flush=True)
