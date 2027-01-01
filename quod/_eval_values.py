"""Shared evaluator values, domain errors and exact numeric helpers."""
import math
from fractions import Fraction
from .interval import I, EmptyDomain


class Inexact(Exception):
    pass


class Inconclusive(Exception):
    pass


class FlkError(Exception):
    pass


class NoValue(FlkError):
    """The expression has no value at this point (1/0): a condition is not met there. Every other FlkError is a
    mistake in the program, and is never taken for 'false'."""


NOWHERE = (NoValue, EmptyDomain, ZeroDivisionError)


class Refuted(FlkError):
    """The conditions contradict each other or do not fix the value asked for: the program ran
    correctly and the READING fails (as opposed to a broken program or an undecided search)."""


# ---------------------------------------------------------------- complex
class QC:
    """Exact Gaussian rational."""
    __slots__ = ('re', 'im')

    def __init__(self, re, im):
        self.re, self.im = Fraction(re), Fraction(im)

    def __repr__(self):
        return '(%s + %si)' % (self.re, self.im)


class CI:
    """Rectangular complex interval."""
    __slots__ = ('re', 'im')

    def __init__(self, re, im):
        self.re, self.im = I.of(re), I.of(im)

    def __repr__(self):
        return '(%r + %r i)' % (self.re, self.im)


def is_num(v):
    return isinstance(v, (int, Fraction, I, QC, CI)) and not isinstance(v, bool)


def is_real_exact(v):
    return isinstance(v, (int, Fraction)) and not isinstance(v, bool)


def is_matrix(v):
    return isinstance(v, list) and v and all(isinstance(r, list) for r in v) and len({len(r) for r in v}) == 1 and v[0]


def czero(v):
    if isinstance(v, QC):
        return v.im == 0
    if isinstance(v, CI):
        return v.im.lo == 0 == v.im.hi
    return True


def rational_matrix(a):
    return is_matrix(a) and all(is_real_exact(x) for r in a for x in r)


def creal(v):
    """Collapse complex with zero imaginary part."""
    if isinstance(v, QC) and v.im == 0:
        return v.re
    if isinstance(v, CI) and v.im.lo == 0 == v.im.hi:
        return v.re
    return v


def _conjuncts(c):
    return _conjuncts(c[1]) + _conjuncts(c[2]) if c[0] == 'and' else [c]


def _names(e, out):
    if isinstance(e, tuple):
        if e and e[0] == 'name':
            out.add(e[1])
        if e and e[0] == 'call' and isinstance(e[1], str):
            out.add('()' + e[1])
        for p in e[1:]:
            _names(p, out)
    elif isinstance(e, list):
        for p in e:
            _names(p, out)


def _exact_power(a, b):
    """a^b for two point intervals holding whole numbers, small enough to compute exactly (at most 4096 bits)."""
    if not (a.lo == a.hi and b.lo == b.hi and math.isfinite(a.lo) and math.isfinite(b.lo)
            and a.lo.is_integer() and b.lo.is_integer()):
        return False
    n, base = int(b.lo), int(a.lo)
    return (n >= 0 or base != 0) and abs(n) <= 4096 and abs(base).bit_length() * abs(n) <= 4096


def _iroot(n, q):
    if n < 0:
        return None
    if n in (0, 1):
        return n
    r = int(round(n ** (1.0 / q))) if n < 2 ** 1000 else int(math.exp(math.log(n) / q))
    for c in (r - 1, r, r + 1):
        if c >= 0 and c ** q == n:
            return c
    lo, hi = 0, 1 << (n.bit_length() // q + 1)
    while lo < hi:
        mid = (lo + hi) // 2
        if mid ** q < n:
            lo = mid + 1
        else:
            hi = mid
    return lo if lo ** q == n else None


def _exact_log(x, b):
    if x <= 0 or b <= 0 or b == 1:
        return None
    if x == 1:
        return Fraction(0)
    # x = b^(p/q)?  try small q
    for q in range(1, 13):
        for sgn in (1, -1):
            xq = x ** q
            p, cur = 0, Fraction(1)
            target = xq if sgn == 1 else 1 / xq
            while cur < target and p < 200:
                cur *= b
                p += 1
            if cur == target:
                return Fraction(sgn * p, q)
    return None
