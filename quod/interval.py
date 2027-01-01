"""Rigorous interval arithmetic on IEEE doubles with outward rounding.

Trust note (axiom AX-LIBM): the platform's exp/log/sin/cos/tan/atan/asin/acos
are assumed accurate to within 4 ulps; results are widened by 4 ulps.
Basic + - * / sqrt are correctly rounded by IEEE 754 and widened by 1 ulp.
"""
import math
from fractions import Fraction

INF = math.inf
_next = math.nextafter


def _dn(x, n=1):
    if n == 1 and x == x:  # the common case of _step: one step, x not NaN
        return _next(x, -INF)
    return _step(x, -INF, n)


def _up(x, n=1):
    if n == 1 and x == x:
        return _next(x, INF)
    return _step(x, INF, n)


def _step(x, d, n):
    if n > 16 and math.isfinite(x):
        # n single steps move by at most n units in the last place, and a unit is at most
        # 2^-52 |x| (doubled in case a power of two is crossed): one wider step, still outward
        y = x + math.copysign(n * (abs(x) * 2.0 ** -51 + 5e-324), d)
        return math.nextafter(math.nextafter(y, d), d)
    if math.isnan(x):
        return -INF if d < 0 else INF
    if n > 16:  # x is an overflowed value: n single steps from infinity can never finish for large n
        return x if (x > 0) == (d > 0) else math.copysign(1e308, x)
    for _ in range(n):
        x = math.nextafter(x, d)
    return x


class EmptyDomain(Exception):
    """The box contains no point of the function's domain."""


def _f2(q):
    """Enclose a Fraction / int by doubles."""
    if isinstance(q, float):
        return q, q
    try:
        if q.__class__ is Fraction:  # what float(q) does, without the two calls on the way
            n, d = q._numerator, q._denominator
            f = n / d
        else:
            f = float(q)
            n, d = (q, 1) if isinstance(q, int) else (q.numerator, q.denominator)
    except OverflowError:
        return (-INF, -1e308) if q < 0 else (1e308, INF)
    # exact comparison of f with q by integers: both ratios are in lowest terms with a positive denominator
    a, b = f.as_integer_ratio()
    if a == n and b == d:
        return f, f
    return (_dn(f), f) if a * d > n * b else (f, _up(f))


class I:
    __slots__ = ('lo', 'hi')

    def __init__(self, lo, hi=None):
        if hi is None:
            hi = lo
        if lo != lo or hi != hi:  # a NaN end
            lo, hi = -INF, INF
        self.lo, self.hi = lo, hi

    @staticmethod
    def of(x):
        if x.__class__ is I or isinstance(x, I):
            return x
        if isinstance(x, bool):
            raise TypeError('boolean used as number')
        if isinstance(x, (int, Fraction)):
            return I(*_f2(x))
        if isinstance(x, float):
            return I(x, x)
        from .polys import Poly
        if type(x) is Poly:
            raise TypeError('not a real number: a polynomial')
        raise TypeError('not a real number: %r' % (x,))

    def __repr__(self):
        return '[%.17g, %.17g]' % (self.lo, self.hi)

    @property
    def mid(self):
        if self.lo == -INF and self.hi == INF:
            return 0.0
        if self.lo == -INF:
            return min(-1.0, self.hi * 2 - 1)
        if self.hi == INF:
            return max(1.0, self.lo * 2 + 1)
        return self.lo / 2 + self.hi / 2

    @property
    def width(self):
        return self.hi - self.lo

    def contains(self, x):
        return self.lo <= x <= self.hi

    def hull(self, o):
        o = I.of(o)
        return I(min(self.lo, o.lo), max(self.hi, o.hi))

    def isect(self, o):
        lo, hi = max(self.lo, o.lo), min(self.hi, o.hi)
        if lo > hi:
            raise EmptyDomain('empty intersection')
        return I(lo, hi)

    # arithmetic -------------------------------------------------------
    def __add__(self, o):
        if not isinstance(o, I):
            if isinstance(o, (int, float, Fraction)) and not isinstance(o, bool):
                o = I.of(o)
            else:
                return NotImplemented
        return I(_dn(self.lo + o.lo), _up(self.hi + o.hi))

    __radd__ = __add__

    def __neg__(self):
        return I(-self.hi, -self.lo)

    def __pos__(self):
        return self

    def __sub__(self, o):
        if not isinstance(o, I):
            if isinstance(o, (int, float, Fraction)) and not isinstance(o, bool):
                o = I.of(o)
            else:
                return NotImplemented
        return I(_dn(self.lo - o.hi), _up(self.hi - o.lo))

    def __rsub__(self, o):
        return I.of(o) - self

    def __mul__(self, o):
        if not isinstance(o, I):
            if isinstance(o, (int, float, Fraction)) and not isinstance(o, bool):
                o = I.of(o)
            else:
                return NotImplemented
        a, b, c, d = self.lo, self.hi, o.lo, o.hi
        if -INF < a and b < INF and -INF < c and d < INF:  # all ends finite: 0 * inf cannot occur; same order of products
            ps = (a * c, a * d, b * c, b * d)
            return I(_dn(min(ps)), _up(max(ps)))
        ps = []
        for a in (self.lo, self.hi):
            for b in (o.lo, o.hi):
                if (a == 0 and math.isinf(b)) or (b == 0 and math.isinf(a)):
                    ps.append(0.0)
                else:
                    ps.append(a * b)
        return I(_dn(min(ps)), _up(max(ps)))

    __rmul__ = __mul__

    def __truediv__(self, o):
        if not isinstance(o, I):
            if isinstance(o, (int, float, Fraction)) and not isinstance(o, bool):
                o = I.of(o)
            else:
                return NotImplemented
        if o.lo == 0 and o.hi == 0:
            raise EmptyDomain('division by zero')
        brink[0] += o.lo <= 0 <= o.hi
        if o.lo == 0 and o.hi > 0:
            # divisor in (0, hi]: zero itself is outside the domain of division
            return self * I(_dn(1 / o.hi), INF)
        if o.hi == 0 and o.lo < 0:
            return self * I(-INF, _up(1 / o.lo))
        if o.lo < 0 < o.hi:
            return I(-INF, INF)
        r = [1 / o.lo if o.lo != 0 else INF, 1 / o.hi if o.hi != 0 else INF]
        inv = I(_dn(min(r)), _up(max(r)))
        return self * inv

    def __rtruediv__(self, o):
        return I.of(o) / self

    def ipow(self, n):
        if n == 0:
            return I(1.0)
        if n < 0:
            return I(1.0) / self.ipow(-n)
        if self.lo == 0 and self.hi == 0:
            return I(0.0)  # 0^n is exactly 0: no outward rounding, so 1/0^n stays a division by zero
        if n % 2 == 1:
            return I(_dn(_pw(self.lo, n), 2 * n), _up(_pw(self.hi, n), 2 * n))
        lo, hi = abs(self.lo), abs(self.hi)
        if self.lo <= 0 <= self.hi:
            return I(0.0, _up(_pw(max(lo, hi), n), 2 * n))
        a, b = min(lo, hi), max(lo, hi)
        return I(max(0.0, _dn(_pw(a, n), 2 * n)), _up(_pw(b, n), 2 * n))


def _pw(x, n):
    try:
        return x ** n
    except OverflowError:
        return INF if x > 0 or n % 2 == 0 else -INF


PI = I(_dn(math.pi), _up(math.pi))
E = I(_dn(math.e), _up(math.e))
U = 4  # ulps for library functions


def _mono(f, x, lo_dom=-INF, hi_dom=INF, incr=True):
    lo, hi = max(x.lo, lo_dom), min(x.hi, hi_dom)
    if lo > hi:
        raise EmptyDomain(f.__name__)
    brink[0] += x.lo < lo_dom or x.hi > hi_dom  # only a part of x has a value
    a, b = _safe(f, lo), _safe(f, hi)
    if not incr:
        a, b = b, a
    return I(_dn(a, U), _up(b, U))


def _safe(f, x):
    try:
        return f(x)
    except OverflowError:
        return INF
    except ValueError:
        return math.nan


brink = [0]  # how often an argument lay across the edge of a domain, so that only a part of it has a value


def sqrt(x):
    lo, hi = max(x.lo, 0.0), x.hi
    if lo > hi:
        raise EmptyDomain('sqrt of negative')
    brink[0] += x.lo < 0
    return I(max(0.0, _dn(math.sqrt(lo))), _up(math.sqrt(hi)) if hi != INF else INF)


def exp(x):
    return I(max(0.0, _dn(_safe(math.exp, x.lo), U)), _up(_safe(math.exp, x.hi), U))


def log(x):
    lo, hi = max(x.lo, 0.0), x.hi
    if hi <= 0:
        raise EmptyDomain('log of non-positive')
    brink[0] += lo == 0
    a = -INF if lo == 0 else _dn(math.log(lo), U)
    b = INF if hi == INF else _up(math.log(hi), U)
    return I(a, b)


def atan(x):
    return I(max(-2.0, _dn(math.atan(x.lo), U)) if x.lo != -INF else _dn(-math.pi / 2, 2),
             min(2.0, _up(math.atan(x.hi), U)) if x.hi != INF else _up(math.pi / 2, 2))


def asin(x):
    return _mono(math.asin, x, -1.0, 1.0)


def acos(x):
    return _mono(math.acos, x, -1.0, 1.0, incr=False)


def _contains_phase(x, phase):
    """Does x contain phase + 2k*pi for some integer k? (conservative)"""
    tp = 2 * math.pi
    k = math.ceil((x.lo - phase) / tp - 1e-9)
    return phase + k * tp <= x.hi + 1e-9 * max(1.0, abs(x.hi))


def sin(x):
    if x.width >= 6.3 or math.isinf(x.lo) or math.isinf(x.hi):
        return I(-1.0, 1.0)
    a, b = math.sin(x.lo), math.sin(x.hi)
    lo, hi = min(a, b), max(a, b)
    lo, hi = _dn(lo, U), _up(hi, U)
    if _contains_phase(x, math.pi / 2):
        hi = 1.0
    if _contains_phase(x, -math.pi / 2):
        lo = -1.0
    return I(max(-1.0, lo), min(1.0, hi))


def cos(x):
    if x.width >= 6.3 or math.isinf(x.lo) or math.isinf(x.hi):
        return I(-1.0, 1.0)
    a, b = math.cos(x.lo), math.cos(x.hi)
    lo, hi = _dn(min(a, b), U), _up(max(a, b), U)
    if _contains_phase(x, 0.0):
        hi = 1.0
    if _contains_phase(x, math.pi):
        lo = -1.0
    return I(max(-1.0, lo), min(1.0, hi))


def tan(x):
    if (x.width >= 3.2 or math.isinf(x.lo) or math.isinf(x.hi)
            or _contains_phase(x, math.pi / 2) or _contains_phase(x, -math.pi / 2)):
        # An outer operation can map the entire line into a finite interval.
        # It cannot make tangent defined at a pole.
        brink[0] += 1
        return I(-INF, INF)
    return I(_dn(math.tan(x.lo), U), _up(math.tan(x.hi), U))


def floor(x):
    return I(float(math.floor(x.lo)) if x.lo != -INF else -INF,
             float(math.floor(x.hi)) if x.hi != INF else INF)


def iabs(x):
    if x.lo >= 0:
        return x
    if x.hi <= 0:
        return -x
    return I(0.0, max(-x.lo, x.hi))


def imin(a, b):
    return I(min(a.lo, b.lo), min(a.hi, b.hi))


def imax(a, b):
    return I(max(a.lo, b.lo), max(a.hi, b.hi))


def power(x, y):
    """x^y for real exponent interval y, x > 0 required unless y is integral point."""
    return exp(y * log(x))


# tri-state comparisons ---------------------------------------------------
def lt(a, b):
    if a.hi < b.lo:
        return True
    if a.lo >= b.hi:
        return False
    return None


def le(a, b):
    if a.hi <= b.lo:
        return True
    if a.lo > b.hi:
        return False
    return None


def eq(a, b):
    if a.hi < b.lo or b.hi < a.lo:
        return False
    if a.lo == a.hi == b.lo == b.hi:
        return True
    return None
