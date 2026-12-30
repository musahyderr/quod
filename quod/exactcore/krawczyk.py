"""Complex root refinement with a Krawczyk test in exact integer arithmetic.

For a disc X = D(c, rho) and a Gaussian rational Y ~ 1/q'(c), the Krawczyk operator
    K(X) = c - Y q(c) + (1 - Y q'(X)) (X - c)
lies in the disc D(c - Y b0, beta rho), b_k the Taylor coefficients of q at c and
    beta >= |1 - Y b1| + |Y| sum_{k>=2} k |b_k| rho^(k-1).
If |Y b0| + beta rho < rho then K(X) lies inside X and X holds exactly one root of q
(Krawczyk 1969; Moore 1977; Rump 2010 for the complex case).

Scaled form used here (exact integers): c = (X + iY)/D, P_k = D^(n-k) b_k (Gaussian integers),
rho = R/D with R = S/T, and Y = D^(n-1) (a + ib)/2^s.  Then the test reads
    |(a+ib) P0| + beta' R < 2^s R,   beta' = |2^s - (a+ib) P1| + |a+ib| sum_{k>=2} k |P_k| R^(k-1).
"""
from fractions import Fraction
from math import isqrt

from .core import Refusal, Result, check_int_poly, deg, primitive, refusing
from .cplx import gauss_shift, pellet_one, _start_bits
from .real import sturm_data


def _ub(re, im):
    N = re * re + im * im
    s = isqrt(N)
    return s if s * s == N else s + 1


def krawczyk_int(hr, hi, a, b, s, S, T):
    """The scaled Krawczyk inequality; every bound rounded the safe way."""
    n = len(hr) - 1
    yP0 = _ub(a * hr[0] - b * hi[0], a * hi[0] + b * hr[0])
    one = _ub((1 << s) - (a * hr[1] - b * hi[1]), -(a * hi[1] + b * hr[1]))
    ya = _ub(a, b)
    # multiply everything by T^(n-1): R^(k-1) = S^(k-1)/T^(k-1)
    tail = sum(k * _ub(hr[k], hi[k]) * S ** (k - 1) * T ** (n - k) for k in range(2, n + 1))
    lhs = yP0 * T ** (n - 1) * T + (one * T ** (n - 1) + ya * tail) * S
    rhs = (S << s) * T ** (n - 1)
    return lhs < rhs


def _inv(hr1, hi1, bits=64):
    """(a, b, s): (a + ib)/2^s close to 1/P1 (any choice is sound; closeness makes the test pass)."""
    N = hr1 * hr1 + hi1 * hi1
    s = max(0, N.bit_length() // 2 + bits)
    return round(Fraction(hr1 << s, N)), round(Fraction(-hi1 << s, N)), s


def pellet_given(q, cr, ci, r):
    """Pellet test on the given disc (any rational centre and radius)."""
    D = 1
    for v in (cr, ci, r):
        D = D * v.denominator // __import__('math').gcd(D, v.denominator)
    hr, hi = gauss_shift(q, int(cr * D), int(ci * D), D)
    sv = r * D
    return pellet_one(hr, hi, sv.numerator, sv.denominator)


@refusing
def refine_complex_root(p, disc, width, max_steps=200):
    """Shrink an isolating disc (re, im, r) of p to radius <= width, proved by a Krawczyk test.

    The given disc must hold exactly one distinct root (checked by the Pellet test; any disc from
    isolate_complex_roots qualifies).  BOUNDED: that root lies in the returned disc (re', im', r')."""
    p = check_int_poly(p)
    cr0, ci0, r0 = (Fraction(v) for v in disc)
    width = Fraction(width)
    if width <= 0 or r0 <= 0:
        raise Refusal('need radius > 0 and width > 0')
    if deg(p) < 1:
        raise Refusal('constant polynomial has no roots')
    ch, T = sturm_data(p)
    q = primitive(T[0])
    if not pellet_given(q, cr0, ci0, r0):
        raise Refusal('cannot prove that the given disc holds exactly one root')
    rho = min(width, r0)
    # grid 2^-e well below rho: the Krawczyk disc needs |Y b0| (~ distance to the root) << rho
    e = max(_start_bits(cr0, ci0), rho.denominator.bit_length() - rho.numerator.bit_length() + 32)
    D = 1 << e
    X, Y = round(cr0 * D), round(ci0 * D)
    Rq = rho * D
    S, Tq = Rq.numerator, Rq.denominator
    for _ in range(max_steps):
        hr, hi = gauss_shift(q, X, Y, D)
        N1 = hr[1] * hr[1] + hi[1] * hi[1]
        if N1 == 0:
            raise Refusal('derivative vanishes at the centre')
        cr, ci = Fraction(X, D), Fraction(Y, D)
        inside = (cr - cr0) ** 2 + (ci - ci0) ** 2 <= (r0 - rho) ** 2
        a, b, s = _inv(hr[1], hi[1])
        if inside and krawczyk_int(hr, hi, a, b, s, S, Tq):
            cert = {'kind': 'complex_refine', 'p': p, 'chain': ch, 'q': q, 'given': (cr0, ci0, r0),
                    'center': (X, Y, D), 'radius': (S, Tq), 'Y': (a, b, s)}
            return Result('BOUNDED', (cr, ci, rho), cert)
        # Newton step in grid units: u* = -P0/P1
        ux = Fraction(-(hr[0] * hr[1] + hi[0] * hi[1]), N1)
        uy = Fraction(-(hi[0] * hr[1] - hr[0] * hi[1]), N1)
        if abs(ux) < 1 and abs(uy) < 1:
            raise Refusal('Krawczyk test failed at full grid precision')
        X, Y = X + round(ux), Y + round(uy)
    raise Refusal('Krawczyk refinement did not converge')
