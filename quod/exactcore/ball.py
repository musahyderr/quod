"""Midpoint-radius balls with dyadic midpoints, after the design of Arb (Johansson 2017):
the midpoint is kept to `prec` bits, the radius is a small upper bound, and every rounding
error of the midpoint is added to the radius.  A ball (m, r, e) is the interval
[(m - r) 2^e, (m + r) 2^e] with integers m and r >= 0.

Used only to *decide* things quickly (a sign, a derivative enclosure).  An undecided ball
falls back to exact arithmetic, and every claim put in a certificate is still checked exactly.
"""
from fractions import Fraction


class Ball:
    __slots__ = ('m', 'r', 'e')

    def __init__(self, m, r=0, e=0):
        self.m, self.r, self.e = m, r, e

    @staticmethod
    def exact(x, prec):
        """Ball containing the rational x (exact if x is a short dyadic)."""
        x = Fraction(x)
        n, d = x.numerator, x.denominator
        if d & (d - 1) == 0 and abs(n).bit_length() <= prec:
            return Ball(n, 0, -(d.bit_length() - 1))
        e = n.bit_length() - d.bit_length() - prec
        m = (n << -e) // d if e < 0 else n // (d << e)            # floor: error < 1 ulp
        return Ball(m, 1, e)

    def norm(self, prec):
        k = abs(self.m).bit_length() - prec
        if k > 0:
            self.m >>= k                                           # floor: error < 1 ulp
            self.r = (self.r >> k) + 2                             # old radius (rounded up) + rounding
            self.e += k
        return self

    def add(self, o, prec):
        if self.e < o.e:
            s = o.e - self.e
            return Ball(self.m + (o.m << s), self.r + (o.r << s), self.e).norm(prec)
        s = self.e - o.e
        return Ball((self.m << s) + o.m, (self.r << s) + o.r, o.e).norm(prec)

    def add_int(self, c, prec):
        return self.add(Ball(c), prec)

    def mul(self, o, prec):
        r = abs(self.m) * o.r + abs(o.m) * self.r + self.r * o.r
        return Ball(self.m * o.m, r, self.e + o.e).norm(prec)

    def sign(self):
        """+1 / -1 if the whole ball has that sign, 0 if undecided."""
        if self.m - self.r > 0:
            return 1
        if self.m + self.r < 0:
            return -1
        return 0

    def lower(self):
        return Fraction(self.m - self.r) * Fraction(2) ** self.e

    def upper(self):
        return Fraction(self.m + self.r) * Fraction(2) ** self.e


def horner(p, x, prec):
    """Ball enclosure of p(x) for an integer polynomial p and a Ball x."""
    acc = Ball(p[-1])
    for c in reversed(p[:-1]):
        acc = acc.mul(x, prec).add_int(c, prec)
    return acc


def interval_ball(lo, hi, prec):
    """Ball containing [lo, hi] (rationals)."""
    mid = Ball.exact((lo + hi) / 2, prec)
    half = (hi - lo) / 2 + abs(Fraction(mid.m) * Fraction(2) ** mid.e - (lo + hi) / 2) \
        + Fraction(mid.r) * Fraction(2) ** mid.e
    rad = (half / Fraction(2) ** mid.e).__ceil__()
    return Ball(mid.m, rad, mid.e)


def sign_fast(p, x, exact_sign, precs=(96, 384, 1536)):
    """Sign of p(x): decided by balls of growing precision, else by the exact fallback."""
    xb_cache = None
    for prec in precs:
        xb_cache = Ball.exact(x, prec)
        s = horner(p, xb_cache, prec).sign()
        if s:
            return s
    return exact_sign(p, x)
