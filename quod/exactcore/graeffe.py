"""Second, independent Mahler-measure method: Graeffe root squaring in exact integers.

After k steps f_k has the roots of f raised to the power 2^k, so M(f_k) = M(f)^(2^k).
Two classical coefficient inequalities then bound M(f_k), and hence M(f):
    |a_j| <= C(n, j) M(g)        (Mahler 1960)  ->  M(f) >= (max_j |a_j|/C(n,j))^(1/2^k)
    M(g) <= ||g||_2              (Landau 1905)  ->  M(f) <= ||f_k||_2^(1/2^k)
The ratio of the two bounds is at most (C(n, n/2) sqrt(n+1))^(1/2^k), so it tends to 1.
Polynomial products use Kronecker substitution (one big-integer product), as FLINT does.
"""
from fractions import Fraction
from math import comb, isqrt

from .core import Refusal, Result, check_int_poly, deg, refusing

MAX_BITS = 4_000_000


def kronecker_mul(a, b):
    """Exact product of integer polynomials via one big-integer multiplication."""
    if not a or not b:
        return []
    bound = max(abs(x) for x in a) * max(abs(x) for x in b) * min(len(a), len(b))
    B = bound.bit_length() + 2
    A = sum(x << (B * i) for i, x in enumerate(a))
    C = A * sum(x << (B * i) for i, x in enumerate(b))
    out, mask, half = [], (1 << B) - 1, 1 << (B - 1)
    for _ in range(len(a) + len(b) - 1):
        c = C & mask
        if c >= half:
            c -= 1 << B
        out.append(c)
        C = (C - c) >> B
    return out


def graeffe_step(p):
    """Polynomial whose roots are the squares of the roots of p (same degree)."""
    n = deg(p)
    g = kronecker_mul(p, [c if i % 2 == 0 else -c for i, c in enumerate(p)])
    s = -1 if n % 2 else 1
    return [s * g[2 * i] for i in range(n + 1)]


def sqrt_down(x, bits):
    x = Fraction(x)
    e = max(0, bits - (x.numerator.bit_length() - x.denominator.bit_length()) // 2 + 2)
    return Fraction(isqrt((x.numerator << (2 * e)) // x.denominator), 1 << e)


def sqrt_up(x, bits):
    x = Fraction(x)
    e = max(0, bits - (x.numerator.bit_length() - x.denominator.bit_length()) // 2 + 2)
    N = -((-x.numerator << (2 * e)) // x.denominator)          # ceil
    s = isqrt(N)
    return Fraction(s if s * s == N else s + 1, 1 << e)


def graeffe_bounds(p, k, bits=96):
    """(lo, hi, info) with lo <= M(p) <= hi; lo, hi dyadic, outward rounded."""
    n = deg(p)
    if n <= 0:
        return Fraction(abs(p[0])), Fraction(abs(p[0])), {}
    q = list(p)
    for _ in range(k):
        q = graeffe_step(q)
        if max(abs(c) for c in q).bit_length() > MAX_BITS:
            raise Refusal('Graeffe coefficients too large; use fewer steps')
    low = max(Fraction(abs(c), comb(n, j)) for j, c in enumerate(q))
    norm2 = sum(c * c for c in q)
    lo, hi = low, Fraction(norm2)
    for _ in range(k):
        lo = sqrt_down(lo, bits)
    for _ in range(k + 1):
        hi = sqrt_up(hi, bits)
    return lo, hi, {'q_bits': max(abs(c) for c in q).bit_length()}


@refusing
def mahler_graeffe(p, steps=10):
    """BOUNDED [lo, hi] containing M(p), from `steps` Graeffe squarings (independent of root isolation).
    Relative width is about (C(n, n/2) sqrt(n+1))^(1/2^steps): coarse but cheap and simple to check."""
    p = check_int_poly(p)
    if not isinstance(steps, int) or not 0 <= steps <= 20:
        raise Refusal('steps must be an integer in 0..20')
    lo, hi, _ = graeffe_bounds(p, steps)
    cert = {'kind': 'graeffe_mahler', 'p': p, 'steps': steps, 'interval': (lo, hi)}
    return Result('BOUNDED', (lo, hi), cert)
