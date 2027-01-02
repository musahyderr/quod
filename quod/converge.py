"""Infinite sums and limits. A number comes out only with a proof; otherwise Inconclusive.

Sums: every term is a polynomial in k times powers r^k (closed form), or is bounded by such a term with |r| < 1
(the head is added up, the tail is bounded). Limits: bounds that hold on a whole one-sided neighbourhood of the
point. 0/0 and infinity/infinity go through the mean value theorem: the limit points of N/D lie among those of N'/D'."""
import math
from fractions import Fraction
from .interval import I, EmptyDomain
from .evaluate import Inexact, Inconclusive, FlkError, creal, QC, CI
from . import symdiff
from .symdiff import ZERO, ONE, fold, subst

ALL = I(-math.inf, math.inf)
_BODY = {}


class Unknown(Exception):
    """The expression is outside what this module can prove."""


def inlined(ev, body):
    """The body with all definitions written out. Values bound by an outer solver stay names."""
    key = (id(ev.defs), id(body))
    if key not in _BODY:
        lets = {n: e for n, e in ev.lets.items() if e[0] != 'const'}
        e = symdiff.inline(body, ev.defs, lets)
        if calls_linear(e):  # write out a det, or the solution for a constant matrix, so that the limit can be taken
            def closed(expr):
                try:
                    return ('ok', type(ev)(ev.defs, ev.lets, ev.odes, ev.deadline, 'exact').ev(expr, {}))
                except MemoryError:
                    raise
                except Exception:
                    return None
            e = symdiff.peval(e, closed, defs=ev.defs)
        _BODY[key] = (e, body)
    return _BODY[key][0]


def calls_linear(e):
    if isinstance(e, tuple) and e[:2] in (('call', 'linsolve'), ('call', 'det')):
        return True
    return isinstance(e, (tuple, list)) and any(calls_linear(p) for p in e)


def _poly_mul(p, q):
    if not p or not q:
        return []
    if len(p) + len(q) > 80:
        raise Unknown
    r = [Fraction(0)] * (len(p) + len(q) - 1)
    for i, x in enumerate(p):
        for j, y in enumerate(q):
            r[i + j] += x * y
    return r


def _poly_add(p, q, sign=1):
    r = [(p[i] if i < len(p) else 0) + sign * (q[i] if i < len(q) else 0) for i in range(max(len(p), len(q)))]
    while r and not r[-1]:
        r.pop()
    return r


def _order(p, a):
    """(order of the zero of p at a, value at a of what is left). p is not the zero polynomial."""
    k = 0
    while True:
        acc, quot = Fraction(0), []
        for c in reversed(p):
            acc = acc * a + c
            quot.append(acc)
        if acc:
            return k, acc
        p, k = quot[:-1][::-1], k + 1


def rational_function(e, x):
    """e as (numerator, denominator) polynomials in x over Q, coefficients from the constant up; Unknown if it is
    not one. A limit inside e that is itself one of these is taken exactly."""
    t = e[0]
    one = [Fraction(1)]
    if t == 'num':
        return ([Fraction(e[1])] if e[1] else []), one
    if e == ('name', x):
        return [Fraction(0), Fraction(1)], one
    if t == 'neg':
        n, d = rational_function(e[1], x)
        return [-c for c in n], d
    if t == 'bin' and e[1] in ('+', '-', '*', '/'):
        (a, b), (c, d) = rational_function(e[2], x), rational_function(e[3], x)
        if e[1] == '*':
            return _poly_mul(a, c), _poly_mul(b, d)
        if e[1] == '/':
            if not c:
                raise Unknown  # a division by zero everywhere: not for this rule
            return _poly_mul(a, d), _poly_mul(b, c)
        return _poly_add(_poly_mul(a, d), _poly_mul(c, b), 1 if e[1] == '+' else -1), _poly_mul(b, d)
    if t == 'bin' and e[1] == '^':
        k, kd = rational_function(e[3], x)
        if len(k) > 1 or len(kd) != 1:
            raise Unknown
        k = k[0] / kd[0] if k else Fraction(0)
        n, d = rational_function(e[2], x)
        if k.denominator != 1 or abs(k) > 20 or k <= 0 and not n:
            raise Unknown
        if k < 0:
            n, d = d, n
        rn, rd = one, one
        for _ in range(abs(int(k))):
            rn, rd = _poly_mul(rn, n), _poly_mul(rd, d)
        return rn, rd
    if t == 'call' and e[1] == 'limit' and len(e[2]) == 3 and e[2][1][0] == 'name':
        at, atd = rational_function(e[2][2], x)
        if len(at) > 1 or len(atd) != 1:
            raise Unknown
        v = rational_limit(e[2][0], e[2][1][1], at[0] / atd[0] if at else Fraction(0))
        return ([v] if v else []), one
    raise Unknown


def rational_limit(e, x, a):
    """The exact limit at the finite point a of a rational function of x (Unknown if e is none, or has a pole there)."""
    n, d = rational_function(e, x)
    if not n:
        return Fraction(0)
    (i, u), (j, v) = _order(n, a), _order(d, a)
    if i < j:
        raise Unknown
    return u / v if i == j else Fraction(0)


def names_in(e, out):
    if isinstance(e, (tuple, list)):
        if len(e) == 2 and e[0] == 'name':
            out.add(e[1])
        elif not (isinstance(e, tuple) and e and e[0] == 'const'):
            for p in e:
                names_in(p, out)
    return out


def wide(ev, e, env):
    """Does it contain an unknown that still stands for a whole range?"""
    for n in names_in(e, set()):
        v = env.get(n, ev.lets[n][1] if n in ev.lets and ev.lets[n][0] == 'const' else None)
        if isinstance(v, I) and not v.width <= 1e-6 * max(1.0, abs(v.mid)):
            return True
    return False


def exact(v):
    """The rational number v stands for (an enclosure of width 0 is one), or None."""
    if isinstance(v, I) and v.lo == v.hi and math.isfinite(v.lo):
        return Fraction(v.lo)
    return Fraction(v) if isinstance(v, (int, Fraction)) and not isinstance(v, bool) else None


def number(ev, e, env):
    """A constant: exactly if possible, else an enclosure."""
    try:
        v = creal(ev._child('exact', {n: exact(x) for n, x in env.items() if exact(x) is not None}).ev(e, {}))
        if isinstance(v, (int, Fraction)) and not isinstance(v, bool):
            return Fraction(v)
    except (Inexact, FlkError, EmptyDomain, ZeroDivisionError, OverflowError, TypeError, ValueError):
        pass
    save, ev.mode = ev.mode, 'interval'
    try:
        v = creal(ev.ev(e, env))
    finally:
        ev.mode = save
    if isinstance(v, (QC, CI, list, bool)) or v is None:
        raise Unknown
    return I.of(v)


def op(o, a, b):
    if isinstance(a, Fraction) and isinstance(b, Fraction):
        if o == '/' and b == 0:
            raise Unknown
        return a + b if o == '+' else a - b if o == '-' else a * b if o == '*' else a / b
    a, b = I.of(a), I.of(b)
    if o == '/' and b.lo <= 0 <= b.hi:
        raise Unknown
    return a + b if o == '+' else a - b if o == '-' else a * b if o == '*' else a / b


def power(a, n):
    if n < 0:
        return op('/', Fraction(1), power(a, -n))
    if isinstance(a, Fraction):
        if n > 5000:
            raise Unknown
        return a ** n
    return a.ipow(n)


# ------------------------------------------------------------------ sums
def terms(ev, e, k, env):
    """e as a list of (r, [c0, c1, ...]), meaning the sum of (c0 + c1 k + ...) r^k."""
    if k not in names_in(e, set()):
        return [(Fraction(1), [number(ev, e, env)])]
    t = e[0]
    if t == 'name':
        return [(Fraction(1), [Fraction(0), Fraction(1)])]
    if t == 'neg':
        return times([(Fraction(1), [Fraction(-1)])], terms(ev, e[1], k, env))
    if t == 'call' and e[1] == 'exp' and len(e[2]) == 1:
        return expo(ev, ('name', 'e'), e[2][0], k, env)
    if t != 'bin':
        raise Unknown
    if e[1] in '+-':
        b = terms(ev, e[3], k, env)
        return merge(terms(ev, e[2], k, env) + (b if e[1] == '+' else times([(Fraction(1), [Fraction(-1)])], b)))
    if e[1] == '*':
        return times(terms(ev, e[2], k, env), terms(ev, e[3], k, env))
    if e[1] == '/':
        return times(terms(ev, e[2], k, env), invert(terms(ev, e[3], k, env)))
    if e[1] == '^':
        if k in names_in(e[2], set()):
            n = number(ev, e[3], env) if k not in names_in(e[3], set()) else None
            if not isinstance(n, Fraction) or n.denominator != 1 or abs(n) > 12:
                raise Unknown
            b = terms(ev, e[2], k, env)
            out = [(Fraction(1), [Fraction(1)])]
            for _ in range(abs(int(n))):
                out = times(out, b if n > 0 else invert(b))
            return out
        return expo(ev, e[2], e[3], k, env)
    raise Unknown


def expo(ev, base, u, k, env):
    """base^(m k + c)"""
    p = terms(ev, u, k, env)
    if len(p) != 1 or p[0][0] != 1 or len(p[0][1]) > 2:
        raise Unknown
    c, m = (p[0][1] + [Fraction(0)])[:2]
    b = number(ev, base, env)

    def raised(x):
        if isinstance(x, Fraction) and x.denominator == 1 and abs(x) <= 5000:
            return power(b, int(x))
        if not I.of(b).lo > 0:
            raise Unknown
        return I.of(ev._child('interval', {}).ev(('bin', '^', ('const', I.of(b)), ('const', I.of(x))), {}))
    return [(raised(m), [raised(c)])]


def times(a, b):
    out = []
    for r, p in a:
        for s, q in b:
            c = [Fraction(0)] * (len(p) + len(q) - 1)
            for i, x in enumerate(p):
                for j, y in enumerate(q):
                    c[i + j] = op('+', c[i + j], op('*', x, y))
            out.append((op('*', r, s), c))
    return merge(out)


def invert(a):
    if len(a) != 1 or any(c != 0 for c in a[0][1][1:]):
        raise Unknown
    return [(op('/', Fraction(1), a[0][0]), [op('/', Fraction(1), a[0][1][0])])]


def merge(a):
    """Add up terms with the same exact ratio; drop exact zeros."""
    exact, out = {}, []
    for r, p in a:
        if isinstance(r, Fraction):
            q = exact.setdefault(r, [])
            q += [Fraction(0)] * (len(p) - len(q))
            for i, c in enumerate(p):
                q[i] = op('+', q[i], c)
        else:
            out.append((r, p))
    for r, p in exact.items():
        while p and isinstance(p[-1], Fraction) and p[-1] == 0:
            p.pop()
        if p:
            out.append((r, p))
    return out


def closed(ts, a, loose):
    """The sum from k = a on. loose: a ratio may be a range around 1; there the sum exists for |r| < 1 only."""
    total = Fraction(0)
    grows = [t for t in ts if not (I.of(t[0]).lo > -1 and I.of(t[0]).hi < 1) and not (isinstance(t[0], Fraction) and abs(t[0]) < 1)]
    for r, p in grows:
        R = I.of(r)
        surely = abs(r) >= 1 if isinstance(r, Fraction) else R.lo >= 1 or R.hi <= -1
        if surely and (len(grows) == 1 or all(isinstance(t[0], Fraction) for t in grows)) and any(
                c != 0 if isinstance(c, Fraction) else c.lo > 0 or c.hi < 0 for c in p):
            raise EmptyDomain('the infinite sum diverges')
        if not loose or surely or len(grows) > 1:
            raise Unknown
    for r, p in ts:
        if not isinstance(r, Fraction):
            r = I(max(r.lo, -1.0), min(r.hi, 1.0))
        q = []
        for j in range(len(p)):
            v = Fraction(0)
            for c in reversed(p):
                v = op('+', op('*', v, Fraction(a + j)), c)
            q.append(v)
        part, rj = Fraction(0), Fraction(1)
        rest = op('-', Fraction(1), r)
        if isinstance(rest, I) and rest.lo <= 0:
            if len(p) > 1:
                return ALL
            whole = I(1.0 / rest.hi * (1 - 1e-15), math.inf) if rest.hi > 0 else ALL
            part = I.of(q[0]) * whole
        else:
            den = rest
            while q:
                part = op('+', part, op('/', op('*', q[0], rj), den))
                rj, den = op('*', rj, r), op('*', den, rest)
                q = [op('-', y, x) for x, y in zip(q, q[1:])]
        total = op('+', total, op('*', power(r, a), part))
    return total


def bound(ev, e, k, env, start):
    """Nonnegative majorant for every integer k >= start >= 0."""
    try:
        return [(size(r), [size(c) for c in p]) for r, p in terms(ev, e, k, env)]
    except Unknown:
        pass
    if e[0] == 'neg':
        return bound(ev, e[1], k, env, start)
    if e[0] == 'bin' and e[1] in '+-':
        return bound(ev, e[2], k, env, start) + bound(ev, e[3], k, env, start)
    if e[0] == 'bin' and e[1] == '*':
        return times(bound(ev, e[2], k, env, start), bound(ev, e[3], k, env, start))
    if e[0] == 'bin' and e[1] == '/':
        return times(bound(ev, e[2], k, env, start), [(size(r), [size(c) for c in p]) for r, p in invert(terms(ev, e[3], k, env))])
    if e[0] == 'call' and e[1] in ('sin', 'cos') and len(e[2]) == 1:
        # The bound 1 only holds where the argument exists, including beyond the head.
        from . import claims
        side = ev._child('interval', {n: v for n, v in env.items() if n != k})
        try:
            claims.Range(side, k, claims.N(start), claims.INFINITE[0], whole=True).defined(e[2][0])
        except claims.Unknown:
            raise Inconclusive('cannot prove that every term of the infinite sum is defined')
        return [(Fraction(1), [Fraction(1)])]
    raise Unknown


def size(c):
    return abs(c) if isinstance(c, Fraction) else I(0.0, max(abs(c.lo), abs(c.hi)))


def series(ev, body, k, a, env):
    """The sum of body for k = a, a + 1, ... as a Fraction (proved exactly) or an enclosure."""
    e = inlined(ev, body)
    loose = wide(ev, e, env)
    try:
        return closed(terms(ev, e, k, env), a, loose)
    except (Unknown, ZeroDivisionError, OverflowError):
        pass
    try:
        if a < 0:
            raise Unknown
        b = bound(ev, e, k, env, a)
        n = 64
        while True:
            tail = I.of(closed(b, a + n, False)).hi
            if tail < 1e-13 or n >= 4096:
                break
            n *= 4
        if not tail < 1e-6:
            raise Unknown
        total = I(-tail, tail)
        for j in range(a, a + n):
            total = total + I.of(number(ev, e, {**env, k: Fraction(j)}))
        return total
    except (Unknown, EmptyDomain, ZeroDivisionError, OverflowError):
        raise Inconclusive('cannot prove that the infinite sum converges')


# ------------------------------------------------------------------ limits
class OneSided:
    def __init__(self, ev, x, a, side, env):
        self.ev, self.x, self.a, self.side, self.env = ev, x, a, side, env
        if isinstance(a, Fraction):
            f = I.of(a)
            steps = [2.0 ** -j for j in (45, 100, 300)] if a == 0 else [2.0 ** (math.frexp(float(a))[1] - j) for j in (30, 38, 45)]
            self.near = [(f + I(0.0, d)) if side > 0 else (f - I(0.0, d)) for d in steps]
        elif isinstance(a, I):
            d = 1e-12 * max(1.0, abs(a.mid))
            self.near = [a + I(0.0, d)] if side > 0 else [a - I(0.0, d)]
        else:
            self.near = [I(2.0 ** j, math.inf) if side > 0 else I(-math.inf, -2.0 ** j) for j in (40, 200, 1000)]

    def on(self, e, X):
        """Bounds for e on the neighbourhood X."""
        try:
            v = creal(self.ev.ev(e, {**self.env, self.x: X}))
            if isinstance(v, (QC, CI)):
                raise EmptyDomain('not real beside the limit point')
            v = I.of(v)
            return ALL if math.isnan(v.lo) or math.isnan(v.hi) else v
        except Inconclusive as ex:
            if 'time limit' in str(ex):
                raise
            return ALL
        except (FlkError, Inexact, ZeroDivisionError, OverflowError, TypeError, ValueError):
            return ALL

    def direct(self, e):
        v = ALL
        for X in self.near:
            v = both(v, self.on(e, X))
        return v

    def zero(self, e):
        """Is e, a continuous expression, exactly 0 at the limit point?"""
        if not isinstance(self.a, Fraction) or not self.tame(e):
            return False
        f = fold(subst(e, {self.x: ('num', self.a)}))
        if f == ZERO or f[0] == 'bin' and f[1] == '-' and f[2] == f[3]:
            return True
        try:
            return creal(self.ev._child('exact', {}).ev(f, {})) == 0
        except (FlkError, Inexact, Inconclusive, EmptyDomain, ZeroDivisionError, OverflowError, TypeError, ValueError):
            return False

    def tame(self, e):
        """Every part stays finite beside the point (x*exp(1/x) must not count as 0 at 0)."""
        if isinstance(e, list):
            return all(self.tame(p) for p in e)
        if not isinstance(e, tuple) or not e or e[0] in ('num', 'name', 'const'):
            return True
        if e[0] in ('bin', 'call', 'neg'):
            v = self.on(e, self.near[0])
            if math.isinf(v.lo) or math.isinf(v.hi):
                return False
        return all(self.tame(p) for p in e[1:] if isinstance(p, (tuple, list)))

    def sign(self, e, depth=0):
        """The constant sign of e beside the point, or None."""
        v = self.direct(e)
        if v.lo > 0 or v.hi < 0:
            return 1 if v.lo > 0 else -1
        if fold(e) == ZERO:
            return 0
        if depth < 3 and not symdiff.has_nonsmooth(e) and self.zero(e):
            try:
                s = self.sign(symdiff.d(e, self.x), depth + 1)
            except symdiff.NotDifferentiable:
                return None
            return None if s is None else s * self.side
        return None

    def true(self, c):
        """Does the condition hold beside the point (True, False), or None."""
        if c[0] == 'cmp':
            out = True
            for o, l, r in zip(c[1], c[2], c[2][1:]):
                s = self.sign(symdiff.sub(l, r))
                if s is None:
                    return None
                out = out and {'<': s < 0, '<=': s <= 0, '>': s > 0, '>=': s >= 0, '=': s == 0, '!=': s != 0}[o]
            return out
        if c[0] in ('and', 'or'):
            u, v = self.true(c[1]), self.true(c[2])
            stop = c[0] == 'or'
            return stop if stop in (u, v) else None if None in (u, v) else not stop
        if c[0] == 'not':
            u = self.true(c[1])
            return None if u is None else not u
        return None

    def resolve(self, e):
        """Beside the point a case, |u| and a step function are one smooth expression."""
        if isinstance(e, list):
            return [self.resolve(p) for p in e]
        if not isinstance(e, tuple) or not e or e[0] in ('num', 'name', 'const', 'comp', 'str'):
            return e
        if e[0] == 'call' and e[1] == 'cases':
            a, k = e[2], 0
            while k < len(a) - 1:
                t = self.true(a[k])
                if t is None:
                    return e
                if t:
                    return self.resolve(a[k + 1])
                k += 2
            return self.resolve(a[-1])
        e = tuple(self.resolve(p) if isinstance(p, (tuple, list)) else p for p in e)
        if e[0] == 'call' and e[1] in ('abs', 'sgn', 'floor', 'ceil', 'frac') and len(e[2]) == 1:
            u = e[2][0]
            if e[1] in ('abs', 'sgn'):
                s = self.sign(u)
                return e if s is None else ('num', Fraction(s)) if e[1] == 'sgn' else symdiff.mul(('num', Fraction(s)), u)
            v = self.limit(u)
            n = Fraction(round(v.mid)) if math.isfinite(v.lo) and math.isfinite(v.hi) and v.width < 0.5 else None
            if n is not None:
                s = self.sign(symdiff.sub(u, ('num', n)))
                if s is not None:
                    low = n if s >= 0 else n - 1
                    return ('num', low) if e[1] == 'floor' else symdiff.sub(u, ('num', low)) if e[1] == 'frac' else ('num', n if s <= 0 else n + 1)
        return e

    def limit(self, e):
        """An interval that contains every limit point of e."""
        v = self.direct(e)
        if v.width <= 1e-13 * max(1.0, abs(v.mid)):
            return v
        parts = []
        if e[0] == 'neg' or e[0] == 'bin' and e[1] in '+-*/':
            parts = [self.limit(p) for p in e[1:] if isinstance(p, tuple)]
            v = both(v, self.on((e[0],) + (() if e[0] == 'neg' else (e[1],)) + tuple(('const', p) for p in parts), ALL))
        elif e[0] == 'call' and len(e[2]) == 1 and e[1] in ('exp', 'log', 'ln', 'sqrt', 'cbrt', 'sin', 'cos', 'tan', 'atan', 'asin', 'acos'):
            v = both(v, self.on(('call', e[1], [('const', self.limit(e[2][0]))]), ALL))
        if v.width <= 1e-13 * max(1.0, abs(v.mid)):
            return v
        n, d = ratio(e)
        return both(v, self.quotient(n, d)) if d != ONE else v

    def quotient(self, n, d):
        if symdiff.has_nonsmooth(n) or symdiff.has_nonsmooth(d):
            return ALL
        for k in range(5):
            D = self.direct(d)
            if k == 0 and fold(d) == ZERO:
                raise EmptyDomain('division by zero everywhere beside the limit point')
            M = self.direct(n) if k == 0 and D.lo <= 0 <= D.hi and 0 < D.width < 1e-9 else ALL
            if M.lo > 0 or M.hi < 0:
                s = self.sign(d)  # d comes near 0 from one side only, n stays away from 0: the quotient grows without bound
                if s:
                    big = min(abs(M.lo), abs(M.hi)) / max(-D.lo, D.hi) * (1 - 1e-12)
                    return I(big, math.inf) if (M.lo > 0) == (s > 0) else I(-math.inf, -big)
            solid = D.lo > 0 or D.hi < 0
            if solid and (k == 0 and isinstance(self.a, (Fraction, I)) or k > 0):
                # after k steps: d has no zero beside the point, so none of the earlier denominators has one
                w = self.direct(('bin', '/', n, d))
                if isinstance(self.a, (Fraction, I)) or w.width < math.inf:
                    return w
            if isinstance(self.a, I) or isinstance(self.a, Fraction) and not (self.zero(n) and self.zero(d)):
                return ALL
            try:
                n, d = fold(symdiff.d(n, self.x)), fold(symdiff.d(d, self.x))
            except symdiff.NotDifferentiable:
                return ALL
        return ALL


T = ('name', '_t')


class Scale:
    """Rewrites e(x) beside the limit point as t^k * g(t) with x = c + b*t^(+-n) and t -> 0 from the right, so
    that the powers that cancel or grow stand apart: sqrt(x^2 + x) - x = (sqrt(1 + t) - 1)/t with t = 1/x."""

    def __init__(self, x, a, side):
        self.x, self.a, self.side, self.n, self.den = x, a, side, 1, 1

    def power(self, k):
        self.den = math.lcm(self.den, Fraction(k).denominator)
        return ONE if k == 0 else T if k == 1 else symdiff.pw(T, ('num', Fraction(k)))

    def whole(self, kg):
        k, g = kg
        return g if k == 0 or g == ZERO else symdiff.mul(self.power(k), g) if k > 0 else symdiff.div(g, self.power(-k))

    def go(self, e):
        if not isinstance(e, tuple) or not symdiff.free_in(e, self.x):
            return Fraction(0), e
        if e[0] == 'name':
            s = ('num', Fraction(self.side))
            if not isinstance(self.a, Fraction):
                return Fraction(-self.n), ('num', Fraction(1 if self.a > 0 else -1))
            return (Fraction(self.n), s) if self.a == 0 else (Fraction(0), symdiff.add(('num', self.a), symdiff.mul(s, self.power(self.n))))
        if e[0] == 'neg':
            k, g = self.go(e[1])
            return k, ('neg', g)
        if e[0] == 'bin' and e[1] in '+-':
            (k, g), (m, h) = self.go(e[2]), self.go(e[3])
            join = symdiff.add if e[1] == '+' else symdiff.sub
            low = m if g == ZERO else k if h == ZERO else min(k, m)
            r = join(ZERO if g == ZERO else self.whole((k - low, g)), ZERO if h == ZERO else self.whole((m - low, h)))
            return (Fraction(0), ZERO) if fold(r) == ZERO else (low, r)
        if e[0] == 'bin' and e[1] in '*/':
            (k, g), (m, h) = self.go(e[2]), self.go(e[3])
            return (k + m, symdiff.mul(g, h)) if e[1] == '*' else (k - m, symdiff.div(g, h))
        if e[0] == 'bin' and e[1] == '^':
            p = fold(e[3])
            if p[0] == 'num':
                k, g = self.go(e[2])
                return k * p[1], symdiff.pw(g, p)
            return self.go(('call', 'exp', [symdiff.mul(e[3], ('call', 'log', [e[2]]))]))
        if e[0] == 'call' and len(e[2]) == 1:
            k, g = self.go(e[2][0])
            if e[1] in ('sqrt', 'cbrt', 'abs', 'sgn'):
                return k * {'sqrt': Fraction(1, 2), 'cbrt': Fraction(1, 3), 'abs': 1, 'sgn': 0}[e[1]], ('call', e[1], [g])
            return Fraction(0), ('call', e[1], [self.whole((k, g))])
        raise Unknown

    def __call__(self, e):
        for _ in range(3):
            self.den = 1
            r = self.whole(self.go(e))
            if self.den == 1:
                return r
            self.n *= self.den
        raise Unknown


def rescaled(ev, e, x, a, side, env):
    """Bounds for the limit points of e after the change of variable; ALL where that does not help."""
    if isinstance(a, I):
        return ALL
    try:
        at = OneSided(ev, T[1], Fraction(0), 1, env)
        r = at.resolve(Scale(x, a, side)(e))
        inside, _, _, _, logs = symdiff.breaks(r, T[1])
        if any(at.sign(u) == -1 for u in inside + logs):
            raise EmptyDomain('not real beside the limit point')
        return at.limit(r)
    except (Unknown, ZeroDivisionError, OverflowError):
        return ALL


def both(v, w):
    lo, hi = max(v.lo, w.lo), min(v.hi, w.hi)
    return I(lo, hi) if lo <= hi else w


def ratio(e):
    """e as numerator and denominator, fractions inside sums and products included."""
    if e[0] == 'neg':
        n, d = ratio(e[1])
        return ('neg', n), d
    if e[0] == 'bin' and e[1] in '+-*/':
        (n, d), (m, c) = ratio(e[2]), ratio(e[3])
        if e[1] == '*':
            return symdiff.mul(n, m), symdiff.mul(d, c)
        if e[1] == '/':
            return symdiff.mul(n, c), symdiff.mul(d, m)
        join = symdiff.add if e[1] == '+' else symdiff.sub
        return join(symdiff.mul(n, c), symdiff.mul(m, d)), symdiff.mul(d, c)
    if e[0] == 'call' and len(e[2]) == 1 and e[1] in ('csc', 'cosec', 'cot'):
        s = ('call', 'sin', e[2])
        return (('call', 'cos', e[2]) if e[1] == 'cot' else ONE), s
    return e, ONE


def limit(ev, body, x, a, side, env):
    """a: a Fraction, an enclosure, math.inf or -math.inf. side: 1, -1 or 0 (both). First bounds and l'Hopital's rule, then
    Gruntz's algorithm for functions made of exp, ln and powers."""
    if isinstance(a, Fraction) and not env and 'limit' not in ev.defs:
        lets = {n: e for n, e in ev.lets.items() if e[0] != 'const'}
        try:  # linear algebra: the constants of the solution must stay exact, or later terms cannot cancel
            if calls_linear(symdiff.inline(body, ev.defs, lets)):
                return rational_limit(inlined(ev, body), x, a)
        except (Unknown, symdiff.NotDifferentiable):
            pass
    try:
        return plain(ev, body, x, a, side, env)
    except (Unknown, Inconclusive) as ex:
        if isinstance(a, I) or isinstance(ex, Inconclusive) and str(ex) != 'cannot prove that the limit exists':
            raise
        r = power_of_one(ev, inlined(ev, body), x, a, side, env)
        if r is None:
            raise
        return r


def plain(ev, body, x, a, side, env):
    try:
        return enclosed(ev, body, x, a, side, env)
    except (Unknown, Inconclusive) as ex:
        if isinstance(ex, Inconclusive) and ('time limit' in str(ex) or 'differ' in str(ex)) or isinstance(a, I):
            raise
        r = expanded(ev, inlined(ev, body), x, a, side, env)
        if r is None:
            raise
        return r


def power_of_one(ev, e, x, a, side, env):
    """lim f^g of the form 1^inf, or None. If |g| -> inf and g*(f - 1) -> L, then f - 1 -> 0 and g*ln f -> L,
    so the limit is e^L."""
    if e[0] != 'bin' or e[1] != '^':
        return None
    from . import gruntz
    e = subst(e, {n: ('num', exact(v)) for n, v in env.items() if n != x and exact(v) is not None})
    if names_in(e, set()) - {x, 'pi', 'e'}:
        return None
    f, g = e[2], e[3]
    try:
        for s in [1] if a == math.inf else [-1] if a == -math.inf else [side] if side else [1, -1]:
            at = OneSided(ev, x, a, s, env)
            if not (defined(at, f) and defined(at, g) and unbounded(ev, at, g)):
                return None
        w = cancelled(('bin', '*', g, ('bin', '-', f, ONE)), x)
        if w is None:
            return None
        L = I.of(plain(ev, w, x, a, side, env))
    except (gruntz.Unknown, Unknown):
        return None
    except Inconclusive as ex:
        if 'time limit' in str(ex):
            raise
        return None
    if not narrow(L):
        return None
    return I.of(creal(ev.ev(('call', 'exp', [('const', L)]), {})))


def defined(at, e):
    """Is e proved to be defined everywhere close beside the point? Unknown forms count as not."""
    if e[0] in ('num', 'name'):
        return True
    if e[0] == 'neg':
        return defined(at, e[1])
    if e[0] == 'bin' and e[1] in '+-*/^':
        u, v = e[2], e[3]
        if not (defined(at, u) and defined(at, v)):
            return False
        if e[1] == '/':
            return at.sign(v) in (1, -1)
        if e[1] == '^':
            n = fold(v)
            if n[0] == 'num' and Fraction(n[1]).denominator == 1:
                return n[1] >= 0 or at.sign(u) in (1, -1)
            return at.sign(u) == 1
        return True
    if e[0] == 'call' and len(e[2]) == 1:
        u = e[2][0]
        if not defined(at, u):
            return False
        if e[1] in ('sin', 'cos', 'exp', 'atan', 'sinh', 'cosh', 'tanh', 'abs', 'cbrt'):
            return True
        if e[1] == 'sqrt':
            return at.sign(u) in (0, 1)
        return e[1] in ('ln', 'log') and at.sign(u) == 1
    return False


def unbounded(ev, at, g):
    """Is |g| -> inf proved from this side? By Gruntz, or as n/d with d exactly 0 at the point and n kept from 0."""
    from . import gruntz
    try:
        return gruntz.limit(ev, g, at.x, at.a, at.side) in (math.inf, -math.inf)
    except gruntz.Unknown:
        pass
    n, d = ratio(g)
    if d == ONE or not continuous(d) or at.sign(d) not in (1, -1) or not at.zero(d):
        return False
    v = at.direct(n)
    return v.lo > 0 or v.hi < 0


def continuous(e):
    """Sums, products and whole powers of x, constants, sin, cos and exp: continuous everywhere."""
    if e[0] in ('num', 'name'):
        return True
    if e[0] == 'neg':
        return continuous(e[1])
    if e[0] == 'bin' and e[1] in '+-*':
        return continuous(e[2]) and continuous(e[3])
    if e[0] == 'bin' and e[1] == '^':
        n = fold(e[3])
        return n[0] == 'num' and Fraction(n[1]).denominator == 1 and n[1] >= 0 and continuous(e[2])
    return e[0] == 'call' and e[1] in ('sin', 'cos', 'exp') and len(e[2]) == 1 and continuous(e[2][0])


def cancelled(e, x):
    """e as one quotient of expanded polynomials, so that terms equal by algebra alone (in e, pi, x) cancel
    exactly. Any other subexpression is one unknown. None if that could widen the domain or it is too big."""
    atoms = []

    def mul(p, q):
        out = {}
        if len(p) * len(q) > 2000:
            raise OverflowError
        for m, c in p.items():
            for n, d in q.items():
                k = dict(m)
                for i, j in n:
                    k[i] = k.get(i, 0) + j
                k = tuple(sorted(k.items()))
                out[k] = out.get(k, 0) + c * d
        return {m: c for m, c in out.items() if c}

    def plus(p, q, sign):
        out = dict(p)
        for m, c in q.items():
            out[m] = out.get(m, 0) + sign * c
        return {m: c for m, c in out.items() if c}

    def go(u):
        if u[0] == 'num':
            return ({(): Fraction(u[1])} if u[1] else {}), {(): Fraction(1)}
        if u[0] == 'neg':
            n, d = go(u[1])
            return plus({}, n, -1), d
        if u[0] == 'bin' and u[1] in '+-*/':
            (n, d), (m, c) = go(u[2]), go(u[3])
            if u[1] == '*':
                return mul(n, m), mul(d, c)
            if u[1] == '/':
                if not m:
                    raise ZeroDivisionError
                return mul(n, c), mul(d, m)
            return plus(mul(n, c), mul(m, d), 1 if u[1] == '+' else -1), mul(d, c)
        if u not in atoms:
            atoms.append(u)
        return {((atoms.index(u), 1),): Fraction(1)}, {(): Fraction(1)}

    def back(p):
        total = ('num', Fraction(0))
        for m, c in p.items():
            t = ('num', c)
            for i, j in m:
                t = symdiff.mul(t, atoms[i] if j == 1 else symdiff.pw(atoms[i], ('num', Fraction(j))))
            total = symdiff.add(total, t)
        return total

    try:
        n, d = go(e)
    except (ZeroDivisionError, OverflowError, RecursionError):
        return None
    left = {i for p in (n, d) for m in p for i, _ in m}
    if any(i not in left and u not in (('name', x), ('name', 'e'), ('name', 'pi')) for i, u in enumerate(atoms)):
        return None  # a term that cancelled away may be undefined beside the point
    return symdiff.div(back(n), back(d))


def expanded(ev, e, x, a, side, env):
    """The limit by quod/gruntz.py, or None."""
    from . import gruntz
    e = subst(e, {n: ('num', exact(v)) for n, v in env.items() if n != x and exact(v) is not None})
    if names_in(e, set()) - {x, 'pi', 'e'}:
        return None
    try:
        out = [I.of(gruntz.limit(ev, e, x, a, s)) for s in ([side] if side or not isinstance(a, Fraction) else [1, -1])]
    except gruntz.Unknown:
        return None
    if len(out) == 2 and (out[0].lo > out[1].hi or out[1].lo > out[0].hi):
        raise Inconclusive('left and right limits differ (%g, %g)' % (out[1].mid, out[0].mid))
    if any(math.isinf(v.lo) for v in out):
        raise Inconclusive('no finite limit: the values grow without bound')
    return out[0].hull(out[-1])


def enclosed(ev, body, x, a, side, env):
    e = inlined(ev, body)
    v = beside(ev, e, x, a, side, env)
    if wide(ev, e, env) or narrow(v):
        return v
    # is the width only that of the parameters? Then the limit exists for the parameters at their midpoints
    mid = {n: I(p.mid) if isinstance(p, I) else p for n, p in env.items()}
    try:
        if any(isinstance(p, I) and p.width > 0 for p in env.values()) and narrow(beside(ev, e, x, a, side, mid)):
            return v
    except EmptyDomain:
        pass
    raise Inconclusive('cannot prove that the limit exists')


def narrow(v):
    return v.width <= 1e-9 * max(1.0, abs(v.mid))


def _oscillation_checked(at, e):
    """A small enclosure of a wave need not shrink to a point.
    Permit a squeeze only for a bounded factor with provably vanishing scale.
    A surrounding division or power must not undo the squeeze.
    """
    from . import gruntz

    def wave(t):
        return (t[0] == 'call' and t[1] in ('sin', 'cos') and len(t[2]) == 1
                and not math.isfinite(at.direct(t[2][0]).width))

    def contains(t):
        return wave(t) or any(contains(q) for p in t[1:]
                              for q in (p if isinstance(p, list) else [p]) if isinstance(q, tuple))

    def scale(t):
        if wave(t) and defined(at, t):
            return ONE
        if t[0] == 'neg':
            return ('neg', scale(t[1]))
        if t[0] == 'bin' and t[1] in ('*', '/'):
            return ('bin', t[1], scale(t[2]), scale(t[3]) if t[1] == '*' else t[3])
        return t

    if e[0] == 'bin' and e[1] in ('+', '-'):
        return _oscillation_checked(at, e[2]) and _oscillation_checked(at, e[3])
    if not contains(e):
        return True
    if isinstance(at.a, I):
        return False
    factor = scale(e)
    if contains(factor) or names_in(factor, set()) - {at.x, 'pi', 'e'} or not defined(at, factor):
        return False
    try:
        return gruntz.limit(at.ev, factor, at.x, at.a, at.side) == 0
    except gruntz.Unknown:
        return False


def beside(ev, e, x, a, side, env):
    """Bounds for all limit points, from the asked side or from both."""
    e = subst(e, {n: ('num', exact(v)) for n, v in env.items() if n != x and exact(v) is not None})
    sides = [1] if a == math.inf else [-1] if a == -math.inf else [side] if side else [1, -1]
    out = []
    for s in sides:
        at = OneSided(ev, x, a, s, env)
        r = at.resolve(e)
        if not _oscillation_checked(at, r):
            raise Inconclusive('cannot prove that the limit exists')
        inside, _, _, _, logs = symdiff.breaks(r, x)
        if any(at.sign(u) == -1 for u in inside + logs):  # sqrt(x) to the left of 0: enclosures only clip it
            raise EmptyDomain('not real beside the limit point')
        v = at.limit(r)
        out.append(v if narrow(v) else both(v, rescaled(ev, r, x, a, s, env)))
    v = out[0]
    if len(out) == 2:
        if v.lo > out[1].hi or out[1].lo > v.hi:
            raise Inconclusive('left and right limits differ (%g, %g)' % (out[1].mid, v.mid))
        v = v.hull(out[1])
    return v
