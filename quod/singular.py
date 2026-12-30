"""Integrals with a logarithmic or algebraic singularity at an end, inside, or at infinity.

Beside the singular point p the integrand is written with x = p + t, p - t, 1/t or -1/t as a finite sum

    f = sum over (a, m) of  c(t) * t^a * (ln t)^m,     0 < t <= h,

a rational, m = 0, 1, 2, ..., and c(t) in a known interval for every t (for most terms an exact constant). Taylor's formula
with its remainder gives such sums for +, -, *, /, powers, exp, ln, sin, cos and atan. t^a (ln t)^m keeps its sign on (0, 1),
so each term is integrated in closed form and multiplied by the interval of c. A leading term with a <= -1 and c != 0 proves
that the integral diverges. The rest of the range goes to the adaptive rule of evaluate.py. Nothing here is a sample.

Method from the literature, no code taken over:
- R. E. Moore, Interval Analysis (Prentice-Hall, 1966): Taylor's formula with an enclosed remainder as a quadrature rule.
- G. F. Corliss, L. B. Rall, Adaptive, self-validating numerical quadrature, SIAM J. Sci. Stat. Comput. 8 (1987) 831-847.
- F. Johansson, Numerical integration in arbitrary-precision ball arithmetic, ICMS 2018 (arXiv:1802.07942), section 3.2: end
  singularities and infinite ranges are cut off, and the cut-off part is bounded separately.
The generalized series (powers and logarithms) are the classical ones, e.g. N. G. de Bruijn, Asymptotic Methods in Analysis (1958)."""
import math
from fractions import Fraction
from . import interval as iv
from . import symdiff
from .interval import I, EmptyDomain
from .evaluate import FlkError, Inconclusive, Inexact, creal

ORDER = 14       # powers of t beyond the leading one that are kept apart
STEPS = 40       # terms of a Taylor formula
ZERO, ONE = Fraction(0), Fraction(1)


class Unsupported(Exception):
    """The expression is outside what this module can expand."""


class Smaller(Exception):
    """A Taylor formula needs a smaller neighbourhood."""


class Diverges(Exception):
    pass


# ---------------------------------------------------------------- coefficients: Fraction, a + b*pi, or an enclosure
class Pi:
    __slots__ = ('a', 'b')

    def __init__(self, a, b):
        self.a, self.b = a, b


def box(c):
    return I.of(c.a) + I.of(c.b) * iv.PI if isinstance(c, Pi) else I.of(c)


def cadd(c, d):
    if isinstance(c, I) or isinstance(d, I):
        return box(c) + box(d)
    (a, b), (e, f) = [(x.a, x.b) if isinstance(x, Pi) else (x, ZERO) for x in (c, d)]
    return Pi(a + e, b + f) if b + f else a + e


def cmul(c, d):
    if isinstance(d, Pi):
        c, d = d, c
    if isinstance(c, Pi) and isinstance(d, Fraction):
        return Pi(c.a * d, c.b * d) if d else ZERO
    if isinstance(c, Fraction) and isinstance(d, Fraction):
        return c * d
    if ZERO in [x for x in (c, d) if isinstance(x, Fraction)]:
        return ZERO
    return box(c) * box(d)


def csign(c):
    if isinstance(c, Fraction):
        return (c > 0) - (c < 0)
    v = box(c)
    return 1 if v.lo > 0 else -1 if v.hi < 0 else None


def rpow(x, p):
    """x^p for an enclosure x > 0 and a rational p."""
    return x.ipow(int(p)) if p.denominator == 1 else iv.exp(I.of(p) * iv.log(x))


def weight(d, m, h):
    """The range of t^d (ln t)^m on (0, h], h <= 1/2, for d > 0, or d = m = 0."""
    if d == 0:
        return I(1.0)
    at = lambda t: rpow(t, d) * iv.log(t).ipow(m)
    ends = [at(I(h))]
    if m and Fraction(m) / d > 0:
        peak = iv.exp(I.of(-Fraction(m) / d))
        if peak.lo <= h:
            ends.append(at(I(peak.lo, min(peak.hi, h))))
    big = max(max(abs(v.lo), abs(v.hi)) for v in ends)
    return I(0.0, big) if m % 2 == 0 else I(-big, 0.0)


class Germ:
    """{(a, m): c}: the sum of c t^a (ln t)^m."""

    def __init__(self, terms, h):
        self.h, self.t = h, {k: c for k, c in terms.items() if not (isinstance(c, Fraction) and c == 0)}

    def trimmed(self):
        if self.t:
            top = min(a for a, _ in self.t) + ORDER
            rest, out = None, {}
            for (a, m), c in self.t.items():
                if a > top or a == top and m == 0:
                    part = box(c) * weight(a - top, m, self.h)
                    rest = part if rest is None else rest + part
                else:
                    out[(a, m)] = c
            if rest is not None:
                out[(top, 0)] = rest
            self.t = out
        if len(self.t) > 400:
            raise Unsupported
        return self

    def __add__(self, o):
        out = dict(self.t)
        for k, c in o.t.items():
            out[k] = cadd(out[k], c) if k in out else c
        return Germ(out, self.h).trimmed()

    def scaled(self, c, a=ZERO):
        return Germ({(b + a, m): cmul(c, d) for (b, m), d in self.t.items()}, self.h)

    def __neg__(self):
        return self.scaled(-ONE)

    def __mul__(self, o):
        out = {}
        for (a, m), c in self.t.items():
            for (b, n), d in o.t.items():
                k, v = (a + b, m + n), cmul(c, d)
                out[k] = cadd(out[k], v) if k in out else v
        return Germ(out, self.h).trimmed()

    def size(self):
        """A bound of |w| on (0, h] for a germ that tends to 0."""
        total = 0.0
        for (a, m), c in self.t.items():
            if a <= 0:
                raise Unsupported
            v = box(c) * weight(a, m, self.h)
            total = iv._up(total + max(abs(v.lo), abs(v.hi)))
        return total

    def lead(self):
        """The dominating term, if it is certainly there."""
        if not self.t:
            raise EmptyDomain('zero beside the singular point')
        k = min(self.t, key=lambda k: (k[0], -k[1]))
        s = csign(self.t[k])
        if not s:
            raise Smaller
        return k, self.t[k], s

    def split(self):
        """self = c t^a (1 + w): (a, c, sign of c, w)."""
        (a, m), c, s = self.lead()
        if m:
            raise Unsupported  # powers and logarithms of a logarithm
        inv = 1 / c if isinstance(c, Fraction) else I(1.0) / box(c)
        w = Germ({k: d for k, d in self.t.items() if k != (a, 0)}, self.h).scaled(inv, -a)
        return a, c, s, w

    def limit_part(self):
        """self = (value at 0) + w with w -> 0."""
        if any(a < 0 or a == 0 and m for a, m in self.t):
            raise Unsupported
        return self.t.get((ZERO, 0), ZERO), Germ({k: c for k, c in self.t.items() if k[0] > 0}, self.h)


def const(c, h):
    return Germ({(ZERO, 0): c}, h)


def taylor(w, coefficient, remainder, step=1, first=0):
    """sum of coefficient(j) w^j for j = first, first + step, ... plus remainder(n) w^n."""
    if not w.t:
        return const(coefficient(0), w.h) if first == 0 else Germ({}, w.h)
    low = min(a for a, _ in w.t)
    n = first + step * max(2, min(STEPS, math.ceil((ORDER + 1) / (low * step))))
    move = w if step == 1 else w * w
    out, p = Germ({}, w.h), w if first else const(ONE, w.h)
    for j in range(first, n, step):
        out = out + p.scaled(coefficient(j))
        p = p * move
    return out + p.scaled(remainder(n))


def small(w, limit=0.5):
    r = w.size()
    if r > limit:
        raise Smaller
    return r


def power(g, p):
    if p.denominator == 1 and p >= 0:  # a polynomial: the formula ends by itself
        out, base = const(ONE, g.h), g
        n = int(p)
        while n:
            if n & 1:
                out = out * base
            n >>= 1
            base = base * base if n else base
        return out
    a, c, s, w = g.split()
    if s < 0 and p.denominator % 2 == 0:
        raise EmptyDomain('even root of a negative number')
    r = small(w)
    near = I(1.0) + I(-r, r)

    def binom(j):
        out = ONE
        for i in range(j):
            out = out * (p - i) / (i + 1)
        return out
    if isinstance(c, Fraction) and (p.denominator == 1 or c == 1):
        head = c ** int(p) if p.denominator == 1 else ONE
    else:
        head = rpow(box(c) if s > 0 else -box(c), p)
        head = -head if s < 0 and p.numerator % 2 else head
    return taylor(w, binom, lambda n: I.of(binom(n)) * rpow(near, p - n)).scaled(head, a * p)


def log(g):
    a, c, s, w = g.split()
    if s < 0:
        raise EmptyDomain('log of a negative number')
    r = small(w)
    near = I(1.0) + I(-r, r)
    out = taylor(w, lambda j: Fraction((-1) ** (j + 1), j), lambda n: I.of(Fraction((-1) ** (n + 1), n)) * near.ipow(-n), 1, 1)
    return out + const(ZERO if c == ONE else iv.log(box(c)), g.h) + Germ({(ZERO, 1): a}, g.h)


def exp(g):
    grow = {k: c for k, c in g.t.items() if k[0] < 0}
    if grow:
        # exp(-c/t^b ...) is smaller than every power: at most K t^ORDER
        k, c, s = g.lead()
        if s > 0 and k[1] % 2 == 0 or s < 0 and k[1] % 2:
            raise Unsupported  # grows faster than every power; another factor may still tame it
        if k[1]:
            raise Unsupported
        rest = Germ({q: d for q, d in g.t.items() if q != k}, g.h).scaled(ONE, -k[0])
        r = small(rest, 1e300)
        least = (-box(c) - I(r)).lo  # exponent <= -least * t^k0 on (0, h]
        if least <= 0:
            raise Smaller
        b, h = -k[0], I(g.h)
        at = lambda t: iv.exp(-I(least) * rpow(t, -b) - I.of(ORDER) * iv.log(t))
        peak = rpow(I(least) * I.of(b) / I.of(ORDER), 1 / b)
        top = at(h).hi if peak.lo > g.h else max(at(h).hi, at(peak).hi)
        return Germ({(Fraction(ORDER), 0): I(0.0, top)}, g.h)
    r = ZERO
    logs = {k: c for k, c in g.t.items() if k[0] == 0 and k[1]}
    if logs:
        r = logs.get((ZERO, 1))
        if len(logs) > 1 or not isinstance(r, Fraction):
            raise Unsupported
    c, w = Germ({k: d for k, d in g.t.items() if k not in logs}, g.h).limit_part()
    z = w.size()
    fact = lambda j: Fraction(1, math.factorial(j))
    head = ONE if c == ZERO else iv.exp(box(c))
    return taylor(w, fact, lambda n: I.of(fact(n)) * iv.exp(I(-z, z))).scaled(head, r)


def sine(g, cosine=False):
    if any(a < 0 or a == 0 and m for a, m in g.t):
        return const(I(-1.0, 1.0), g.h)
    c, w = g.limit_part()
    w.size()
    f = lambda j: Fraction((-1) ** (j // 2), math.factorial(j))
    rem = lambda n: I(-1.0, 1.0) * I.of(Fraction(1, math.factorial(n)))
    sin, cos = taylor(w, f, rem, 2, 1), taylor(w, f, rem, 2, 0)
    s, k = quarter(c)
    return cos.scaled(k) + (-sin.scaled(s)) if cosine else cos.scaled(s) + sin.scaled(k)


def quarter(c):
    """sin c and cos c, exactly at the multiples of pi/2."""
    a, b = (c.a, c.b) if isinstance(c, Pi) else (c, ZERO) if isinstance(c, Fraction) else (None, None)
    if a == 0 and (2 * b).denominator == 1:
        q = int(2 * b) % 4
        return Fraction((0, 1, 0, -1)[q]), Fraction((1, 0, -1, 0)[q])
    return iv.sin(box(c)), iv.cos(box(c))


HALF_PI = Pi(ZERO, Fraction(1, 2))


def atan(g):
    if any(a < 0 or a == 0 and m for a, m in g.t):
        (a, m), _, s = g.lead()
        if m:
            raise Unsupported
        return const(HALF_PI, g.h).scaled(Fraction(s)) + (-atan(power(g, -ONE)))
    c, w = g.limit_part()
    if c != ZERO:
        inner = w * power(const(ONE, g.h) + g.scaled(c), -ONE)
        return const(iv.atan(box(c)), g.h) + atan(inner)
    small(w)
    return taylor(w, lambda j: Fraction((-1) ** (j // 2), j), lambda n: I(-1.0, 1.0) * I.of(Fraction(1, n)), 2, 1)


def asin(g):
    c, _ = g.limit_part()
    rest = power(const(ONE, g.h) + (-(g * g)), Fraction(1, 2))
    if csign(cadd(cmul(c, c), -ONE)) == 0 and isinstance(c, Fraction):  # beside 1 or -1
        up = Fraction(csign(c))
        return const(HALF_PI, g.h).scaled(up) + (-atan(rest * power(g, -ONE)))
    return atan(g * power(rest, -ONE))


# ---------------------------------------------------------------- from an expression to its germ
class Expander:
    def __init__(self, ev, x, at, env, h):
        """at: the germ of x itself."""
        self.ev, self.x, self.at, self.env, self.h = ev, x, at, env, h

    def constant(self, e):
        if e[0] == 'num':
            return Fraction(e[1])
        if e == ('name', 'pi') and 'pi' not in self.env:
            return Pi(ZERO, ONE)
        if e[0] == 'neg':
            return cmul(-ONE, self.constant(e[1]))
        if e[0] == 'bin' and e[1] in '+-*/':
            a, b = self.constant(e[2]), self.constant(e[3])
            if e[1] in '+-':
                return cadd(a, b if e[1] == '+' else cmul(-ONE, b))
            if e[1] == '*':
                return cmul(a, b)
            if isinstance(b, Fraction) and b:
                return cmul(a, 1 / b)
        from .converge import number, exact
        v = number(self.ev, e, self.env)
        q = exact(v)
        return q if q is not None else I.of(v)

    def __call__(self, e):
        self.ev.tick()
        if e == ('name', self.x):
            return self.at
        if not symdiff.free_in(e, self.x):
            return const(self.constant(e), self.h)
        if e[0] == 'neg':
            return -self(e[1])
        if e[0] == 'bin':
            op = e[1]
            if op == '^':
                if symdiff.free_in(e[3], self.x):
                    return exp(self(e[3]) * log(self(e[2])))
                p = self.constant(e[3])
                if not isinstance(p, Fraction):
                    return exp(log(self(e[2])).scaled(p))
                return power(self(e[2]), p)
            a, b = self(e[2]), self(e[3])
            return a + b if op == '+' else a + (-b) if op == '-' else a * b if op == '*' else a * power(b, -ONE)
        if e[0] == 'call' and len(e[2]) == 1:
            f, g = e[1], self(e[2][0])
            if f in ('exp', 'log', 'ln', 'atan', 'asin', 'sin'):
                return {'exp': exp, 'log': log, 'ln': log, 'atan': atan, 'asin': asin, 'sin': sine}[f](g)
            if f in ('sqrt', 'cbrt'):
                return power(g, Fraction(1, 2 if f == 'sqrt' else 3))
            if f == 'cos':
                return sine(g, True)
            if f in ('tan', 'cot', 'sec', 'csc', 'cosec'):
                up = sine(g) if f == 'tan' else sine(g, True) if f == 'cot' else const(ONE, self.h)
                return up * power(sine(g, f in ('tan', 'sec')), -ONE)
            if f == 'acos':
                return const(HALF_PI, self.h) + (-asin(g))
            if f in ('sinh', 'cosh'):
                return (exp(g) + (exp(-g) if f == 'cosh' else -exp(-g))).scaled(Fraction(1, 2))
            if f == 'abs':
                (_, m), _, s = g.lead()
                if m or g.split()[3].size() >= 1:  # could g change its sign on (0, h]?
                    raise Smaller
                return g if s > 0 else -g
        if e[0] == 'call' and e[1] in ('log', 'ln') and len(e[2]) == 2:
            return log(self(e[2][0])).scaled(I(1.0) / iv.log(box(self.constant(e[2][1]))))
        raise Unsupported


def end_part(g):
    """The integral of the germ over (0, h]."""
    if not g.t:
        return I(0.0)
    if min(a for a, _ in g.t) <= -1:
        (a, _), _, _ = g.lead()
        raise Diverges('the integral diverges')
    h, total = I(g.h), I(0.0)
    for (a, m), c in g.t.items():
        s = I.of(a + 1)
        base = rpow(h, a + 1)
        j = base / s
        for i in range(1, m + 1):
            j = base * iv.log(h).ipow(i) / s - I.of(i) / s * j
        total = total + box(c) * j
    return total


def beside(ev, e, x, p, side, env, reach):
    """(h, the integral over the part of length h beside p) for the largest h that gives a narrow result. p: Fraction, Pi or
    an enclosure, or +-inf (then x = side/t, and the part is |x| >= 1/h)."""
    best = None
    for j in range(2, 13):
        h = 2.0 ** -j
        if h > reach:
            continue
        t = Germ({(ONE, 0): Fraction(side)}, h)
        try:
            if isinstance(p, float):
                g = Expander(ev, x, Germ({(-ONE, 0): Fraction(side)}, h), env, h)(e).scaled(ONE, Fraction(-2))
            else:
                g = Expander(ev, x, const(p, h) + t, env, h)(e)
            v = end_part(g)
        except Smaller:
            continue
        if math.isnan(v.lo) or math.isnan(v.hi) or v.width == math.inf:
            continue
        if best is None or v.width < best[1].width / 4:
            best = h, v
        if v.width <= 1e-13 * max(1.0, abs(v.mid)):
            break
    if best is None:
        raise Unsupported
    return best


def corners(ev, e, x, env, out):
    """Rational numbers at which a denominator, a radicand or the argument of ln or abs may vanish."""
    if isinstance(e, list):
        for p in e:
            corners(ev, p, x, env, out)
    if not isinstance(e, tuple) or not e or e[0] in ('num', 'name', 'str', 'const'):
        return
    u = e[3] if e[0] == 'bin' and e[1] == '/' else e[2] if e[0] == 'bin' and e[1] == '^' else e[2][0] if e[0] == 'call' and e[1] in ('ln', 'log', 'sqrt', 'cbrt', 'abs') else None
    if u is not None and symdiff.free_in(u, x):
        from . import polys
        from .exactcore import adapter
        try:
            c = polys.coefficients(ev, u, x, {n: v for n, v in env.items() if n != x})
            r = adapter.call('realroots', c)
            out.update(Fraction(lo) for lo, hi in r['value'] or [] if lo == hi)
        except (FlkError, Inexact, Inconclusive, EmptyDomain):
            pass
    for p in e[1:]:
        corners(ev, p, x, env, out)


def integral(ev, body, x, ends, env, middle):
    """The integral of body over the range, which has a singular end or an infinite one. middle(A, B) integrates a regular part.
    ends: the two ends as expressions. Raises Diverges, Unsupported, Smaller or EmptyDomain."""
    from .converge import inlined
    e = inlined(ev, body)
    here = Expander(ev, x, None, env, 0.25)
    point = lambda a: (a.lo if a.lo == -math.inf else a.hi) if isinstance(a, I) and (a.lo == -math.inf or a.hi == math.inf) else a
    a, b = (point(here.constant(p) if not isinstance(p, I) else p) for p in ends)
    inner = set()
    corners(ev, e, x, env, inner)
    low = -math.inf if isinstance(a, float) else box(a).hi
    high = math.inf if isinstance(b, float) else box(b).lo
    stops = [a] + sorted(c for c in inner if low < c < high) + [b]
    if len(stops) == 2 and isinstance(a, float) and isinstance(b, float):
        stops.insert(1, ZERO)
    total = I(0.0)
    for p, q in zip(stops, stops[1:]):
        far = [isinstance(p, float), isinstance(q, float)]
        gap = math.inf if any(far) else (box(q) - box(p)).lo
        near = q if far[0] else p  # beyond 0 and beyond the finite end
        reach = gap / 2 if not any(far) else 1 / (2 + 2 * max(abs(box(near).lo), abs(box(near).hi)))
        h1, v1 = beside(ev, e, x, p, 1 if not far[0] else -1, env, reach)
        h2, v2 = beside(ev, e, x, q, -1 if not far[1] else 1, env, reach)
        left = I(-1 / h1) if far[0] else box(p) + I(h1)
        right = I(1 / h2) if far[1] else box(q) - I(h2)
        total = total + v1 + v2
        if left.hi < right.lo:
            total = total + middle(left, right)
        elif not left.lo == left.hi == right.lo == right.hi:
            raise Unsupported
    return total
