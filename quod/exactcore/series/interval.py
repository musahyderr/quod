"""Rational intervals with outward dyadic rounding, and enclosures of exp and log.

exp: argument halving, Taylor series with the Lagrange remainder, repeated squaring.
log: x = 2^e y, y in [1, 2), ln y = 2 atanh((y-1)/(y+1)) with a geometric remainder bound.
"""
from fractions import Fraction

PREC = 160


def rnd_down(x, prec=PREC):
    x = Fraction(x)
    if x == 0 or x.denominator.bit_length() <= 2 * prec:
        return x
    e = abs(x.numerator).bit_length() - x.denominator.bit_length() - prec
    if e >= 0:
        return Fraction((x / (1 << e)).__floor__() * (1 << e))
    return Fraction((x * (1 << -e)).__floor__(), 1 << -e)


def rnd_up(x, prec=PREC):
    return -rnd_down(-Fraction(x), prec)


class Iv:
    __slots__ = ('lo', 'hi')

    def __init__(self, lo, hi=None):
        self.lo = Fraction(lo)
        self.hi = Fraction(lo if hi is None else hi)
        if self.lo > self.hi:
            raise ValueError('empty interval')

    def exact(self):
        return self.lo == self.hi

    def _r(self, lo, hi):
        return Iv(rnd_down(lo), rnd_up(hi))

    def __add__(self, o):
        o = _iv(o)
        return self._r(self.lo + o.lo, self.hi + o.hi)

    __radd__ = __add__

    def __neg__(self):
        return Iv(-self.hi, -self.lo)

    def __sub__(self, o):
        return self + (-_iv(o))

    def __rsub__(self, o):
        return _iv(o) - self

    def __mul__(self, o):
        o = _iv(o)
        c = (self.lo * o.lo, self.lo * o.hi, self.hi * o.lo, self.hi * o.hi)
        return self._r(min(c), max(c))

    __rmul__ = __mul__

    def inv(self):
        if self.lo <= 0 <= self.hi:
            raise ZeroDivisionError('interval contains 0')
        return self._r(1 / self.hi, 1 / self.lo)

    def __truediv__(self, o):
        return self * _iv(o).inv()

    def __pow__(self, n):
        if n < 0:
            return (self ** (-n)).inv()
        out = Iv(1)
        for _ in range(n):
            out = out * self
        if n % 2 == 0 and self.lo < 0 < self.hi:
            out = Iv(0, out.hi)
        return out

    def mag(self):
        return max(abs(self.lo), abs(self.hi))

    def width(self):
        return self.hi - self.lo

    def __repr__(self):
        return 'Iv(%s, %s)' % (float(self.lo), float(self.hi))


def _iv(x):
    return x if isinstance(x, Iv) else Iv(x)


def _fact(n):
    out = 1
    for i in range(2, n + 1):
        out *= i
    return out


def exp_q(x, prec=PREC):
    """Interval containing e^x for rational x."""
    x = Fraction(x)
    r = 0
    while abs(x) > Fraction(1, 2):
        x /= 2
        r += 1
    s, term, n = Fraction(0), Fraction(1), 0
    eps = Fraction(1, 1 << (prec + 8))
    while True:
        s += term
        n += 1
        term = term * x / n
        if abs(term) < eps:
            break
    rem = 2 * abs(term)                       # |x|^n / n! * e^|x|, e^(1/2) < 2
    out = Iv(rnd_down(s - rem, prec + 16), rnd_up(s + rem, prec + 16))
    for _ in range(r):
        out = out * out
    return out


def exp_iv(v):
    v = _iv(v)
    return Iv(exp_q(v.lo).lo, exp_q(v.hi).hi)


_LN2 = None


def _ln_y(y, prec):
    """ln y for rational y in [1, 2]."""
    u = (y - 1) / (y + 1)
    u2, s, p, n = u * u, Fraction(0), u, 0
    eps = Fraction(1, 1 << (prec + 8))
    while True:
        s += p / (2 * n + 1)
        n += 1
        p *= u2
        if p < eps:
            break
    rem = p / ((2 * n + 1) * (1 - u2))
    return Iv(rnd_down(2 * s, prec + 16), rnd_up(2 * (s + rem), prec + 16))


def log_q(x, prec=PREC):
    """Interval containing ln x for rational x > 0."""
    global _LN2
    x = Fraction(x)
    if x <= 0:
        raise ValueError('log of a non-positive number')
    if x == 1:
        return Iv(0)
    e = x.numerator.bit_length() - x.denominator.bit_length()
    y = x / Fraction(2) ** e
    if y < 1:
        y, e = y * 2, e - 1
    if _LN2 is None:
        _LN2 = _ln_y(Fraction(2), prec)
    return _ln_y(y, prec) + _LN2 * e if e else _ln_y(y, prec)


def log_iv(v):
    v = _iv(v)
    if v.lo <= 0:
        raise ValueError('log of an interval reaching 0')
    return Iv(log_q(v.lo).lo, log_q(v.hi).hi)
