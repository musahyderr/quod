"""Exact arithmetic with one square root: numbers x + y*sqrt(d) with rational x, y and one rational d that is not a square.

Used to decide a floor that rigorous enclosures can never decide, because the value is exactly an integer (enclosures
of equal values always overlap). Everything is exact rational arithmetic; no floating point is involved.

Supported: numbers, + - * /, ^ with an exact integer exponent (at most MAX_POWER in size), sqrt, and lets built from these.
sqrt(r) of a rational r is r's root when r is a rational square, and t*sqrt(d) when r/d is the square t^2 (the first such
square root met fixes d). sqrt(a + b*sqrt(d)) is denested to sqrt(u) +/- sqrt(v) when a^2 - b^2 d is a rational square,
and every square root found is checked exactly: it is >= 0 and its square is the radicand. Anything else, including a
second unrelated square root, raises Unsupported."""
from fractions import Fraction as F
from math import isqrt

MAX_POWER = 10000


class Unsupported(Exception):
    pass


def _qsqrt(r):
    """the rational square root of a rational r >= 0, or None"""
    if r < 0:
        return None
    n, m = isqrt(r.numerator), isqrt(r.denominator)
    return F(n, m) if n * n == r.numerator and m * m == r.denominator else None


class Field:
    """Q(sqrt d), with d chosen by the first square root of a non-square rational"""

    def __init__(self):
        self.d = None

    def sign(self, a):
        """the exact sign of x + y sqrt d"""
        x, y = a
        sx, sy = (x > 0) - (x < 0), (y > 0) - (y < 0)
        if sy == 0 or sx == sy:
            return sx or sy
        if sx == 0:
            return sy
        c = x * x - y * y * self.d  # x and y sqrt d have opposite signs: the larger square wins
        return sx if c > 0 else -sx if c < 0 else 0

    def mul(self, a, b):
        return (a[0] * b[0] + (a[1] * b[1] * self.d if a[1] and b[1] else 0), a[0] * b[1] + a[1] * b[0])

    def inv(self, a):
        x, y = a
        n = x * x - (y * y * self.d if y else 0)
        if n == 0:
            raise ZeroDivisionError('division by zero')
        return (x / n, -y / n)

    def power(self, a, k):
        if abs(k) > MAX_POWER:
            raise Unsupported('exponent too large')
        if k < 0:
            a, k = self.inv(a), -k
        out = (F(1), F(0))
        while k:
            if k & 1:
                out = self.mul(out, a)
            a, k = self.mul(a, a), k >> 1
        return out

    def rational_root(self, r):
        """sqrt of a rational r >= 0 in this field"""
        q = _qsqrt(r)
        if q is not None:
            return (q, F(0))
        if self.d is None:
            self.d = r
            return (F(0), F(1))
        t = _qsqrt(r / self.d)
        if t is None:
            raise Unsupported('a second square root')
        return (F(0), t)

    def sqrt(self, a):
        x, y = a
        if self.sign(a) < 0:
            raise Unsupported('square root of a negative number')
        if y == 0:
            r = self.rational_root(x)
        else:
            s = _qsqrt(x * x - y * y * self.d)
            if s is None or x < 0:
                raise Unsupported('a nested square root that does not denest')
            u, v = (x + s) / 2, (x - s) / 2  # (sqrt u + sign(y) sqrt v)^2 = x + |y| sqrt d sign(y)
            ru, rv = self.rational_root(u), self.rational_root(v)
            r = (ru[0] + (rv[0] if y > 0 else -rv[0]), ru[1] + (rv[1] if y > 0 else -rv[1]))
        if self.sign(r) < 0 or self.mul(r, r) != (x, y):
            raise Unsupported('the square root did not check')
        return r


def _int(v):
    x, y = v
    if y != 0 or x.denominator != 1:
        raise Unsupported('exponent not an integer')
    return int(x)


def value(ast, lets, field=None, seen=()):
    """(x, y): the exact value x + y sqrt(field.d) of a closed expression, or Unsupported"""
    field = Field() if field is None else field
    k = ast[0] if isinstance(ast, tuple) else None
    if k == 'num':
        return (F(ast[1]), F(0))
    if k == 'name':
        n = ast[1]
        if n in lets and n not in seen:
            return value(lets[n], lets, field, seen + (n,))
        raise Unsupported('name %s' % n)
    if k == 'neg':
        x, y = value(ast[1], lets, field, seen)
        return (-x, -y)
    if k == 'bin' and ast[1] in ('+', '-', '*', '/', '^'):
        op = ast[1]
        a = value(ast[2], lets, field, seen)
        b = value(ast[3], lets, field, seen)
        if op == '+':
            return (a[0] + b[0], a[1] + b[1])
        if op == '-':
            return (a[0] - b[0], a[1] - b[1])
        if op == '*':
            return field.mul(a, b)
        if op == '/':
            return field.mul(a, field.inv(b))
        return field.power(a, _int(b))
    if k == 'call' and ast[1] == 'sqrt' and len(ast[2]) == 1:
        return field.sqrt(value(ast[2][0], lets, field, seen))
    raise Unsupported('expression %s' % (k,))


def floor_of(ast, lets):
    """the exact floor of a closed expression of this kind, or None when it is not of this kind"""
    field = Field()
    try:
        v = value(ast, lets, field)
    except (Unsupported, ZeroDivisionError, RecursionError):
        return None
    if v[1] == 0:
        x = v[0]
        return x.numerator // x.denominator
    return None  # irrational: never an integer, so the enclosures decide it given precision
