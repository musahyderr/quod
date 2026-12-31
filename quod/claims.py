"""Claims that a translator or a solution makes, checked without sampling: proved, refuted, or refused.

A claim l = r on an open interval is proved in three steps. (1) Both sides have a value on the whole interval: denominators are
not 0, arguments of ln are positive, and so on (Range.positive: exact root counts for polynomials, else enclosures with slopes at the
ends). (2) l - r is brought to a normal form (Normal): a polynomial with rational coefficients in x, pi, exp(..), ln(..), sin(..),
cos(..), roots and unknown functions, over a product of denominators that are not 0. The rules used are identities wherever both sides
have a value; those that need a sign ask step (1) for it. Normal form 0 is a proof. A form that is not 0 proves nothing.
(3) Failing that, the slope of l - r is shown to be 0 the same way, and l - r to be 0 at one point.
A claim is refuted only by a point where the enclosures of the two sides are apart."""
import math
from fractions import Fraction
from . import attain, symdiff
from .interval import I, EmptyDomain
from .evaluate import FlkError, Inconclusive, Inexact, creal

BAD = (EmptyDomain, FlkError, Inexact, Inconclusive, ZeroDivisionError, OverflowError, TypeError, ValueError, KeyError, AttributeError,
       symdiff.NotDifferentiable, RecursionError)
F1, HALF = Fraction(1), Fraction(1, 2)
N, PI = symdiff.N, ('name', 'pi')
MAX_TERMS = 1500
INFINITE = (('name', 'inf'), ('neg', ('name', 'inf')))
FUNCTIONS = {'exp', 'ln', 'log', 'log2', 'log10', 'sqrt', 'cbrt', 'abs', 'sgn', 'sin', 'cos', 'tan', 'cot', 'sec', 'csc', 'asin', 'acos', 'atan', 'sinh', 'cosh', 'fact', 'C'}


class Unknown(Exception):
    pass


class Restart(Exception):
    pass


def quiet(ex):
    """Errors of a trial are no result; a time limit is."""
    if 'time limit' in str(ex):
        raise ex


# ------------------------------------------------------------------ where the claim is made
class Range:
    """The open interval lo < x < hi (expressions), or the whole numbers x >= lo."""
    def __init__(self, ev, x, lo, hi, whole=False):
        self.ev, self.x, self.lo, self.hi, self.whole, self.memo = ev, x, lo, hi, whole, {}
        self.A, self.B = self.end(lo), self.end(hi)
        if not self.A.hi < self.B.lo:
            raise FlkError('the range of the claim is empty')

    def end(self, e):
        if e in (('name', 'inf'), ('neg', ('name', 'inf'))):
            return I(math.inf if e[0] == 'name' else -math.inf)
        return self.at(e, {})

    def at(self, e, env):
        return I.of(creal(self.ev.ev(e, env)))

    def positive(self, u):
        """Is u > 0 proved on the whole range (where u has a value)?"""
        if u not in Keys(self.memo):
            self.memo[repr(u)] = False  # a question that comes back to itself is not proved
            try:
                r = self.proved_positive(u) or self.rewritten(u)
            except BAD as ex:
                quiet(ex)
                r = False
            self.memo[repr(u)] = r
        return self.memo[repr(u)]

    def sign(self, u):
        return 1 if self.positive(u) else -1 if self.positive(symdiff.fold(('neg', u))) else None

    def nonzero(self, u):
        if self.sign(u):
            return True
        c = attain.poly(symdiff.fold(u), self.x) if self.whole else None
        if not c or not c[-1]:
            return False
        a = int(self.A.lo)
        top = max(a, math.ceil(1 + max(abs(q / c[-1]) for q in c))) + 1  # all real roots lie below
        return top - a <= 5000 and all(sum(q * k ** j for j, q in enumerate(c)) for k in range(a, top + 1))

    def proved_positive(self, u):
        if not symdiff.free_in(u, self.x):
            return self.at(u, {}).lo > 0
        if self.by_form(u):
            return True
        c = attain.poly(symdiff.fold(u), self.x)
        value = lambda t: sum(a * t ** k for k, a in enumerate(c))
        if c and self.whole:
            a = Fraction(self.A.lo)
            top = max(a, 1 + max(abs(q / c[-1]) for q in c)) + 1
            return top - a <= 5000 and c[-1] > 0 and all(value(a + k) > 0 for k in range(int(top - a) + 1))
        if c and all(math.isinf(q.lo) or symdiff.fold(e)[0] == 'num' for q, e in ((self.A, self.lo), (self.B, self.hi))):
            lo, hi = (None if math.isinf(q.lo) else symdiff.fold(e)[1] for q, e in ((self.A, self.lo), (self.B, self.hi)))
            n = self.ev._child('exact', {}).ev(('call', 'countroots', [u, ('name', self.x), self.lo, self.hi]), {}) if len(c) > 1 else 0
            inner = (lo + hi) / 2 if None not in (lo, hi) else lo + 1 if lo is not None else hi - 1 if hi is not None else Fraction(0)
            return n == sum(q is not None and value(q) == 0 for q in (lo, hi)) and value(inner) > 0
        return self.above(u)

    def rewritten(self, u):
        """u > 0 by its normal form: 1 - sin(t)^2 is cos(t)^2"""
        if self.whole or not symdiff.free_in(u, self.x) or not trig(u):
            return False
        nf = Normal(self, self.x)
        for _ in range(6):
            try:
                P, D = nf.read(u)
            except Restart:
                nf.reset()
                continue
            except Unknown:
                return False
            t = nf.tree(P)
            return not D and t != u and self.positive(t)
        return False

    def by_form(self, u):
        """u > 0 by the signs of its parts"""
        if u[0] == 'call' and u[1] == 'sqrt':
            return self.positive(u[2][0])
        if u[0] == 'call' and u[1] == 'abs':
            return self.sign(u[2][0]) is not None
        if u[0] == 'call' and u[1] in ('exp', 'cosh'):
            arg = creal(self.ev.ev(u[2][0], {self.x: I(self.A.lo, self.B.hi)}))
            return isinstance(arg, (I, Fraction, int)) and not isinstance(arg, bool)
        if u[0] == 'call' and u[1] in ('fact', 'C'):
            return True
        if u[0] == 'bin' and u[1] in '*/':
            s = self.sign(u[2])
            return s is not None and s == self.sign(u[3])
        if u[0] == 'bin' and u[1] == '^' and u[3][0] == 'num':
            s = self.sign(u[2])
            return s == 1 or s == -1 and u[3][1].denominator == 1 and u[3][1] % 2 == 0
        if u[0] == 'bin' and u[1] in '+-':
            a, b = u[2], u[3] if u[1] == '+' else symdiff.fold(('neg', u[3]))
            for v, r in (a, b), (b, a):  # sqrt(w) + v > 0 if w > v^2
                if r[0] == 'call' and r[1] == 'sqrt' and self.positive(symdiff.sub(r[2][0], symdiff.pw(v, N(2)))):
                    return True
        return False

    def strict(self, u, X):
        """1 or -1 if u has this sign on all of X, else None: by factors and terms, then by its enclosure."""
        if u[0] == 'num':
            return (u[1] > 0) - (u[1] < 0) or None
        if u[0] == 'neg':
            s = self.strict(u[1], X)
            return s and -s
        if u[0] == 'call' and u[1] in ('exp', 'cosh'):
            self.at(u[2][0], {self.x: X})
            return 1
        if u[0] == 'bin' and u[1] in '*/':
            s, t = self.strict(u[2], X), self.strict(u[3], X)
            if s and t:
                return s * t
        if u[0] == 'bin' and u[1] in '+-':
            s, t = self.strict(u[2], X), self.strict(u[3], X)
            t = t and (t if u[1] == '+' else -t)
            if s and s == t:
                return s
            weak = attain.side(self.ev, u[3] if s else u[2], {self.x: X}) if s or t else None
            weak = -weak if weak and s and u[1] == '-' else weak
            if weak is not None and weak * (s or t) >= 0:
                return s or t
        v = self.at(u, {self.x: X})
        return 1 if v.lo > 0 else -1 if v.hi < 0 else None

    def above(self, u):
        slope = None if symdiff.has_nonsmooth(u) else symdiff.fold(symdiff.d(u, self.x))
        stack, n = [(self.A.lo, self.B.hi)], 0

        def from_end(e, X, way):
            """0 or more at the end e, and rising from there"""
            v = attain.value(self.ev, u, self.x, e)
            return (v is not None and v >= 0) and self.strict(slope, X) == way

        def sure(a, b):
            X = I(a, b)
            if self.strict(u, X) == 1:
                return True
            if slope is None:
                return False
            if not self.whole and a == self.A.lo and math.isfinite(a) and from_end(self.lo, X, 1) or b == self.B.hi and math.isfinite(b) and from_end(self.hi, X, -1):
                return True
            if math.isinf(b) and math.isfinite(a) or math.isinf(a) and math.isfinite(b):
                p, way = (a, 1) if math.isinf(b) else (b, -1)
                if self.strict(u, I(p)) == 1:
                    s = attain.side_without_factors(self.ev, slope, {self.x: X})
                    return s is not None and s * way >= 0
            return False
        while stack:
            a, b = stack.pop()
            self.ev.tick()
            n += 1
            if n > 1500:
                return False
            try:
                if sure(a, b):
                    continue
            except BAD as ex:
                quiet(ex)
            if math.isinf(a) or math.isinf(b):
                c = 0.0 if math.isinf(a) and math.isinf(b) else max(4.0, 4 * abs(a), 2 * a) if math.isinf(b) else -max(4.0, 4 * abs(b))
                if abs(c) > 1e6:
                    return False
            else:
                c = a / 2 + b / 2
                if not a < c < b or b - a < 1e-12 * max(1.0, abs(c)):
                    return False
            stack += [(a, c), (c, b)]
        return True

    def defined(self, e, smooth=False):
        """Has e a value everywhere on the range (with smooth: and a derivative)? Raises Unknown if that is not proved."""
        def need(ok, what, u):
            if not ok:
                raise Unknown('not proved on the whole range: %s' % what)

        def go(e):
            if isinstance(e, list):
                for q in e:
                    go(q)
                return
            if e[0] in ('num', 'name'):
                return
            if e[0] not in ('neg', 'bin', 'call'):
                raise Unknown('a form that this check does not know')
            if e[0] == 'call' and e[1] == 'smooth':  # a derivative, with the places where it may fail
                if len(e[2]) > 6:
                    raise Unknown('the original derivative body needs a domain check')
                go(e[2][0])
                for (_, us), ok, what in zip(e[2][1:], (self.positive, self.sign, lambda u: None, self.sign, self.positive), ('of a root', 'of a corner', 'of a step', 'of a denominator', 'of a logarithm')):
                    for u in us:
                        need(ok(u), 'a derivative exists (sign %s)' % what, u)
                return
            go(e[1] if e[0] == 'neg' else e[2])
            if e[0] == 'bin':
                go(e[3])
                a, b = e[2], symdiff.fold(e[3])
                if e[1] == '/':
                    need(self.nonzero(b), 'a denominator is not 0', b)
                elif e[1] == '^' and b[0] != 'num':
                    if not (self.whole and symdiff.fold(a)[0] == 'num' and symdiff.fold(a)[1] and whole_slope(b, self.x)):
                        need(self.positive(a), 'the base of a power is positive', a)
                elif e[1] == '^':
                    p = b[1]
                    if p < 0 or p.denominator > 1:
                        ok = self.positive(a) if p.denominator > 1 else self.nonzero(a)  # x^(1/3) for x < 0 has a value only in exact mode: refused; cbrt(x) has one everywhere
                        if not ok and not smooth and p > 0:
                            ok = attain.side(self.ev, a, {self.x: I(self.A.lo, self.B.hi)}) in (0, 1)
                        need(ok, 'the base of a power allows it', a)
                elif e[1] not in '+-*':
                    raise Unknown('a form that this check does not know')
            if e[0] == 'call':
                f, u = e[1], e[2][0]
                if f in ('ln', 'log', 'log2', 'log10'):
                    need(self.positive(u), 'the argument of a logarithm is positive', u)
                    if len(e[2]) == 2:
                        need(self.positive(e[2][1]) and self.sign(symdiff.sub(e[2][1], N(1))), 'the base of a logarithm allows it', e[2][1])
                elif f == 'sqrt':
                    need(self.positive(u) or not smooth and attain.side(self.ev, u, {self.x: I(self.A.lo, self.B.hi)}) in (0, 1), 'the argument of a square root is positive', u)
                elif f in ('asin', 'acos'):
                    need(self.positive(symdiff.sub(N(1), symdiff.pw(u, N(2)))), 'the argument of %s is between -1 and 1' % f, u)
                elif f in ('tan', 'sec'):
                    need(self.sign(('call', 'cos', [u])), 'a cosine is not 0', u)
                elif f in ('cot', 'csc'):
                    need(self.sign(('call', 'sin', [u])), 'a sine is not 0', u)
                elif f in ('abs', 'cbrt', 'sgn'):
                    need(not smooth and f != 'sgn' or self.sign(u), 'the argument of %s is not 0' % f, u)
                elif f in ('fact', 'C') and self.whole:
                    us = e[2] if f == 'fact' else e[2] + [symdiff.sub(*e[2])]
                    need(all(whole_slope(q, self.x) and self.positive(symdiff.add(q, N(1))) for q in us), '%s has whole numbers in order' % f, u)
                elif f not in ('exp', 'sin', 'cos', 'atan', 'sinh', 'cosh'):
                    raise Unknown('%s is not covered by this check' % f)
        try:
            go(e)
        except BAD as ex:
            quiet(ex)
            raise Unknown('no value on the whole range')

    def points(self):
        """Rational points of the range, simple ones first."""
        a, b = self.A.hi, self.B.lo
        if self.whole:
            return [Fraction(a) + k for k in range(30)]
        out = [Fraction(p) for p in (1, 0, -1, 2, HALF, -2, -HALF, 3, 10, -10) if a < p < b]
        if math.isfinite(a) and math.isfinite(b):
            out += [p for p in (Fraction(a + (b - a) * k / 13).limit_denominator(10 ** 6) for k in range(1, 13)) if a < p < b]
        elif math.isfinite(a) or math.isfinite(b):
            out += [Fraction(a) + k if math.isfinite(a) else Fraction(b) - k for k in (Fraction(1, 7), Fraction(3, 5), 2, 7)]
        return list(dict.fromkeys(out))


def trig(e):
    if isinstance(e, list):
        return any(map(trig, e))
    return isinstance(e, tuple) and (e[0] == 'call' and e[1] in ('sin', 'cos', 'tan', 'cot', 'sec', 'csc') or any(map(trig, e[1:])))


class Keys:
    """`e in Keys(memo)` for expressions, which hold lists"""
    def __init__(self, memo):
        self.memo = memo

    def __contains__(self, e):
        return repr(e) in self.memo


def whole_slope(b, x):
    c = attain.poly(b, x)
    return c is not None and all(q.denominator == 1 for q in c)


# ------------------------------------------------------------------ the normal form
def plus(a, b, k=F1):
    r = dict(a)
    for m, c in b.items():
        r[m] = r.get(m, 0) + k * c
        if not r[m]:
            del r[m]
    return r


def join(m, n):
    r = dict(m)
    for a, p in n:
        r[a] = r.get(a, 0) + p
        if not r[a]:
            del r[a]
    return frozenset(r.items())


def primes(n):
    out, p = {}, 2
    while p * p <= n:
        while n % p == 0:
            out[p], n = out.get(p, 0) + 1, n // p
        p += 1
        if p > 10 ** 5:
            raise Unknown('a large number')
    if n > 1:
        out[n] = out.get(n, 0) + 1
    return out


ONE_M = frozenset()
UNIT = {ONE_M: F1}


class Normal:
    """A value is (P, D): P / product of q^n for (q, n) in D. P: {monomial: Fraction}; a monomial holds (atom, exponent) pairs."""
    def __init__(self, dom, x):
        self.dom, self.x, self.den, self.low = dom, x, {}, {}
        self.reset()

    def reset(self):
        self.atoms, self.ids, self.signs = [], {}, {}

    # --- atoms
    def atom(self, kind, key, tree, data=None):
        if (kind, key) not in self.ids:
            self.ids[kind, key] = len(self.atoms)
            self.atoms.append((kind, tree, data))
        return self.ids[kind, key]

    def power_of(self, a, p=F1):
        return {frozenset([(a, Fraction(p))]): F1}

    def sign(self, a):
        if a not in self.signs:
            kind = self.atoms[a][0]
            self.signs[a] = 1 if kind in ('exp', 'pi', 'prime', 'fact') else self.dom.sign(self.atoms[a][1]) if self.dom else None
        return self.signs[a]

    def tree(self, P):
        """P as an expression, for questions about its sign"""
        out = N(0)
        for m, c in P.items():
            t = N(c)
            for a, p in m:
                t = symdiff.mul(t, self.atoms[a][1] if p == 1 else ('bin', '^', self.atoms[a][1], N(p)))
            out = symdiff.add(out, t)
        return symdiff.fold(out)

    # --- polynomials
    def times(self, P, Q):
        if len(P) * len(Q) > 40000:
            raise Unknown('the expression is too large')
        r = {}
        for m, c in P.items():
            for n, d in Q.items():
                k = join(m, n)
                r[k] = r.get(k, 0) + c * d
        return self.tidy({m: c for m, c in r.items() if c})

    def tidy(self, P):
        """sin^2 = 1 - cos^2, whole powers of a root multiplied out, (-1)^(2k) = 1"""
        if len(P) > MAX_TERMS:
            raise Unknown('the expression is too large')
        out = {}
        for m, c in P.items():
            for a, p in m:
                kind, _, data = self.atoms[a]
                if kind == 'minus' and not 0 <= p < 2:
                    n = join(m, [(a, p % 2 - p)])
                    out = plus(out, self.tidy({n: c}))
                elif kind == 'prime' and not 0 <= p < 1:
                    n = join(m, [(a, -math.floor(p))])
                    # A negative integer power of an int would leak a float
                    # into the exact coefficients (e.g. sqrt(1/3)).
                    out = plus(out, self.tidy({n: c * Fraction(data) ** math.floor(p)}))
                elif kind == 'sin' and p >= 2 or kind == 'root' and p >= 1:
                    q = 2 if kind == 'sin' else 1
                    more = data if kind == 'root' else {ONE_M: F1, frozenset([(data, Fraction(2))]): -F1}
                    out = plus(out, self.times({join(m, [(a, -Fraction(q))]): c}, more))
                else:
                    continue
                break
            else:
                out = plus(out, {m: c})
        return out

    def is_zero(self, v):
        """Is the numerator 0? Negative powers of sines and roots are multiplied out first."""
        P = v[0]
        for _ in range(4):
            low = {}
            for m in P:
                for a, p in m:
                    if p < 0 and self.atoms[a][0] in ('sin', 'root'):
                        low[a] = min(low.get(a, 0), p)
            if not low:
                break
            P = self.times(P, {frozenset((a, Fraction(math.ceil(-p))) for a, p in low.items()): F1})
        return not P

    # --- fractions
    def expand(self, D, less={}):
        r = UNIT
        for q, n in D.items():
            for _ in range(n - less.get(q, 0)):
                r = self.times(r, dict(q))
        return r

    def add(self, a, b, k=F1):
        if a[1] == b[1]:
            return plus(a[0], b[0], k), a[1]
        D = {q: max(a[1].get(q, 0), b[1].get(q, 0)) for q in {**a[1], **b[1]}}
        return plus(self.times(a[0], self.expand(D, a[1])), self.times(b[0], self.expand(D, b[1])), k), D

    def mul(self, a, b):
        P = self.times(a[0], b[0])
        return P, {q: a[1].get(q, 0) + b[1].get(q, 0) for q in {**a[1], **b[1]}} if P else {}

    def content(self, P):
        """(c, monomial, rest) with P = c * monomial * rest, c > 0"""
        low = {}
        for a in {a for m in P for a, _ in m}:
            low[a] = min(dict(m).get(a, Fraction(0)) for m in P)
        mono = frozenset((a, p) for a, p in low.items() if p)
        c = abs(P[max(P, key=lambda m: sorted((a, p) for a, p in m))])
        back = frozenset((a, -p) for a, p in mono)
        return c, mono, {join(m, back): q / c for m, q in P.items()}

    def inverse(self, a):
        P, D = a
        if self.is_zero(a):
            raise Unknown('a denominator is 0')
        c, mono, rest = self.content(P)
        top = {frozenset((a, -p) for a, p in mono): 1 / c}
        if rest in (UNIT, {ONE_M: -F1}):
            return self.times(self.times(top, rest), self.expand(D)), {}
        return self.times(self.tidy(top), self.expand(D)), {frozenset(rest.items()): 1}

    def whole(self, a, n):
        if n < 0:
            a, n = self.inverse(a), -n
        if n > 60:
            raise Unknown('a large power')
        r = (UNIT, {})
        while n:
            if n & 1:
                r = self.mul(r, a)
            a, n = self.mul(a, a) if n > 1 else a, n >> 1
        return r

    def number(self, a):
        """the rational value of a, or None"""
        P, D = a
        return None if D or any(P.keys() - {ONE_M}) else P.get(ONE_M, Fraction(0))

    def same(self, kind, a):
        """An atom of this kind whose argument is certainly equal to a, or None"""
        for i, (k, _, data) in enumerate(self.atoms):
            if k == kind and self.is_zero(self.add(data, a, -F1)):
                return i
        return None

    def opaque(self, kind, a, tree):
        i = self.same(kind, a)
        return (self.power_of(self.atom(kind, len(self.atoms), tree, a) if i is None else i), {})

    # --- powers, exp, ln
    def power(self, a, r):
        """a^r for a rational r; a >= 0, or the denominator of r is odd"""
        if r.denominator == 1:
            return self.whole(a, int(r))
        P, D = a
        odd, q = r.denominator % 2, r.denominator
        if not P:
            if r > 0:
                return {}, {}
            raise Unknown('0 to a negative power')
        out = (UNIT, {})
        for d, n in D.items():  # u = P/d^n = P d^(n(q-1)) / d^(nq)
            if not odd and n % 2 and not self.positive(dict(d)):
                raise Unknown('the sign of a denominator')
            for _ in range(n * (q - 1)):
                P = self.times(P, dict(d))
            out = self.mul(out, self.whole((dict(d), {}), int(-n * q * r)))
        c, mono, rest = self.content(P)
        for p, s in ((c.numerator, 1), (c.denominator, -1)):
            for b, n in primes(p).items():
                out = self.mul(out, (self.tidy(self.power_of(self.atom('prime', b, N(b), b), s * n * r)), {}))
        keep = []
        for a, p in mono:
            s = self.sign(a)
            if s == 1 or odd and p.denominator == 1 and self.atoms[a][0] != 'sin' and self.atoms[a][0] != 'root' and s == -1 and (p * r).denominator == 1:
                out = self.mul(out, (self.tidy({frozenset([(a, p * r)]): F1}), {}))
            elif s == -1 and p.denominator == 1 and p % 2 == 0 and (p * r).denominator == 1:  # (x^2)^(1/2) = -x
                out = self.mul(out, (self.tidy({frozenset([(a, p * r)]): Fraction(-1) ** int(p * r)}), {}))
            else:
                keep.append((a, p))
        rest = self.times({frozenset(keep): F1}, rest)
        if any(p < 0 for m in rest for _, p in m):
            raise Unknown('a root of a quotient')
        if rest == UNIT:
            return out
        if rest == {ONE_M: -F1}:
            if not odd:
                raise Unknown('an even root of a negative number')
            return self.mul(out, ({ONE_M: Fraction(-1) ** r.numerator}, {}))
        i = self.atom('root', frozenset(rest.items()), self.tree(rest), rest)
        return self.mul(out, (self.tidy(self.power_of(i, r)), {}))

    def positive(self, P):
        t = self.tree(P)
        return self.dom.positive(t) if self.dom else False

    def exp(self, a):
        P, D = a
        out, key = (UNIT, {}), frozenset(D.items())
        for m, c in P.items():
            only = next(iter(m)) if len(m) == 1 else (None, 0)
            if only[1] == 1 and not D and self.atoms[only[0]][0] == 'ln':  # exp(c ln u) = u^c
                out = self.mul(out, self.power(self.atoms[only[0]][2], c))
                continue
            tree = self.tree({m: F1})
            if D:
                tree = ('bin', '/', tree, self.tree(self.expand(D)))
            out = self.mul(out, (self.power_of(self.atom('exp', (m, key), ('call', 'exp', [tree])), c), {}))
        return out

    def ln(self, a, tree):
        P, D = a
        out = ({}, {})
        if D and all(self.positive(dict(q)) for q in D):
            for q, n in D.items():
                out = self.add(out, self.ln((dict(q), {}), ('call', 'ln', [self.tree(dict(q))])), Fraction(-n))
            return self.add(out, self.ln((P, {}), ('call', 'ln', [self.tree(P)])))
        if not D and P:
            c, mono, rest = self.content(P)
            if all(self.sign(b) == 1 for b, _ in mono) and (mono or c != 1):
                for p, s in ((c.numerator, 1), (c.denominator, -1)):
                    for b, n in primes(p).items():
                        out = self.add(out, self.opaque('ln', ({ONE_M: Fraction(b)}, {}), ('call', 'ln', [N(b)])), Fraction(s * n))
                for b, p in mono:
                    kind, t, data = self.atoms[b]
                    if kind == 'exp':
                        m, D2 = next(k[1] for k, i in self.ids.items() if i == b)
                        part = ({m: F1}, dict(D2))
                    elif kind == 'prime':
                        part = self.ln(({ONE_M: Fraction(data)}, {}), t)
                    elif kind == 'root':
                        part = self.ln((data, {}), ('call', 'ln', [t]))
                    else:
                        part = self.opaque('ln', (self.power_of(b), {}), ('call', 'ln', [t]))
                    out = self.add(out, part, p)
                return out if rest == UNIT else self.add(out, self.ln((rest, {}), ('call', 'ln', [self.tree(rest)])))
            if P == UNIT:
                return out
        return self.opaque('ln', a, tree)

    # --- sines and cosines
    def circle(self, a):
        """(cos a, sin a) by the addition formulas; each angle is a whole multiple of a common part"""
        P, D = a
        C, S = (UNIT, {}), ({}, {})
        key = frozenset(D.items())
        for m, c in sorted(P.items(), key=lambda t: repr(sorted(t[0]))):
            flat = [(self.atoms[a][0], p) for a, p in m]
            if flat == [('pi', 1)] and not D and c.denominator in (1, 2, 3, 4, 6):
                c1, s1 = (self.corner(c), self.corner(c - HALF))
            else:
                part = self.den.get((m, key), 1)
                if part % c.denominator:
                    self.den[m, key] = math.lcm(part, c.denominator)
                    raise Restart
                n = c * part
                if abs(n) > 24:
                    raise Unknown('a large multiple of an angle')
                tree = self.tree({m: Fraction(1, part)})
                tree = ('bin', '/', tree, self.tree(self.expand(D))) if D else tree
                co = self.atom('cos', (m, key), ('call', 'cos', [tree]))
                si = self.atom('sin', (m, key), ('call', 'sin', [tree]), co)
                one = (self.power_of(co), {}), (self.power_of(si), {})
                c1, s1 = (UNIT, {}), ({}, {})
                for _ in range(abs(int(n))):
                    c1, s1 = self.turn(c1, s1, *one)
                if n < 0:
                    s1 = (plus({}, s1[0], -F1), s1[1])
            C, S = self.turn(C, S, c1, s1)
        return C, S

    def turn(self, c, s, c1, s1):
        return self.add(self.mul(c, c1), self.mul(s, s1), -F1), self.add(self.mul(s, c1), self.mul(c, s1))

    def corner(self, q):
        """cos(q pi) for q with denominator 1, 2, 3, 4, 6"""
        q = min(q % 2, 2 - q % 2)
        sg, q = (-1, 1 - q) if q > HALF else (1, q)
        n = {Fraction(0): 4, Fraction(1, 6): 3, Fraction(1, 4): 2, Fraction(1, 3): 1, HALF: 0}[q]  # cos^2 = n/4
        v = self.power(({ONE_M: Fraction(n, 4)}, {}), HALF) if n else ({}, {})
        return plus({}, v[0], Fraction(sg)), v[1]

    # --- from an expression
    def read(self, e):
        go, t = self.read, e[0]
        if self.dom:
            self.dom.ev.tick()
        if t == 'num':
            return ({ONE_M: Fraction(e[1])} if e[1] else {}), {}
        if t == 'name':
            if e[1] == self.x:
                return self.power_of(self.atom('x', 0, e)), {}
            if e[1] == 'pi':
                return self.power_of(self.atom('pi', 0, e)), {}
            if e[1] == 'e':
                return self.exp((UNIT, {}))
            raise Unknown('%s is not a number here' % e[1])
        if t == 'neg':
            a = go(e[1])
            return plus({}, a[0], -F1), a[1]
        if t == 'bin' and e[1] in '+-':
            return self.add(go(e[2]), go(e[3]), F1 if e[1] == '+' else -F1)
        if t == 'bin' and e[1] == '*':
            return self.mul(go(e[2]), go(e[3]))
        if t == 'bin' and e[1] == '/':
            return self.mul(go(e[2]), self.inverse(go(e[3])))
        if t == 'bin' and e[1] == '^':
            if e[2] == ('name', 'e'):
                return self.exp(go(e[3]))
            base = symdiff.fold(e[2])
            if self.dom and self.dom.whole and base[0] == 'num' and base[1] < 0 and symdiff.free_in(e[3], self.x):
                c = attain.poly(symdiff.fold(e[3]), self.x)  # (-n)^p(k) = n^p(k) (-1)^p(k), and k^j is even or odd with k
                if c is None or any(q.denominator != 1 for q in c):
                    raise Unknown('a power of a negative number')
                out = ({ONE_M: Fraction(-1) ** int(c[0] % 2)}, {})
                if sum(c[1:]) % 2:
                    out = self.mul(out, (self.power_of(self.atom('minus', 0, ('bin', '^', N(-1), ('name', self.x)))), {}))
                return out if base[1] == -1 else self.mul(out, go(('bin', '^', N(-base[1]), e[3])))
            b = go(e[3])
            r = self.number(b)
            if r is not None:
                return self.root(e[2], r)
            return self.varying(e, go(e[2]), b)
        if t == 'call':
            f, u = e[1], e[2][0]
            if f == 'abs':
                s = self.dom.sign(u) if self.dom else None
                return self.root(('bin', '^', u, N(2)), HALF) if s is None else go(u if s == 1 else ('neg', u))
            if f == 'smooth':
                return go(u)
            if f == 'C' and len(e[2]) == 2:
                n, k = e[2]
                return self.mul(self.factorial(n), self.inverse(self.mul(self.factorial(k), self.factorial(symdiff.sub(n, k)))))
            if f == 'fact':
                return self.factorial(u)
            if f == 'sgn' and self.dom and self.dom.sign(u):
                return {ONE_M: Fraction(self.dom.sign(u))}, {}
            if f in ('sqrt', 'cbrt'):
                return self.root(u, HALF if f == 'sqrt' else Fraction(1, 3))
            if f in ('ln', 'log', 'log2', 'log10'):
                v = self.ln(go(u), ('call', 'ln', [u]))
                b = e[2][1] if len(e[2]) == 2 else N(2) if f == 'log2' else N(10) if f == 'log10' else None
                return v if b is None else self.mul(v, self.inverse(self.ln(go(b), ('call', 'ln', [b]))))
            if len(e[2]) == 1:
                a = go(u)
                if f == 'exp':
                    return self.exp(a)
                if f in ('sin', 'cos', 'tan', 'cot', 'sec', 'csc'):
                    c, s = self.circle(a)
                    top, low = {'sin': (s, None), 'cos': (c, None), 'tan': (s, c), 'cot': (c, s), 'sec': (None, c), 'csc': (None, s)}[f]
                    return top if low is None else self.inverse(low) if top is None else self.mul(top, self.inverse(low))
                if f in ('sinh', 'cosh'):
                    p, m = self.exp(a), self.exp((plus({}, a[0], -F1), a[1]))
                    s, c = self.add(p, m, -F1), self.add(p, m)
                    return self.mul(s if f == 'sinh' else c, ({ONE_M: HALF}, {}))
                if f == 'acos':  # pi/2 - asin(u)
                    return self.add(({next(iter(self.power_of(self.atom('pi', 0, PI)))): HALF}, {}), go(('call', 'asin', [u])), -F1)
                if f in ('asin', 'atan'):
                    return self.angle(f, a, u)
        raise Unknown('a form that this check does not know')

    def factorial(self, u):
        """(n k + c)! = (n k)! (n k + 1) ... (n k + c), and the same with quotients for c < 0; for whole k with n k + c >= 0"""
        c = attain.poly(symdiff.fold(u), self.x) if self.dom and self.dom.whole else None
        if c is None or len(c) > 2 or any(q.denominator != 1 for q in c) or abs(c[0]) > 60:
            raise Unknown('a factorial')
        if len(c) > 1 and self.dom.A.lo < 0:
            raise Unknown('a factorial from a negative k on')  # (n k)! must exist
        c, n = int(c[0]) if c else 0, int(c[1]) if len(c) > 1 else 0
        if not n:
            return ({ONE_M: Fraction(math.factorial(c))}, {})
        step = symdiff.mul(N(n), ('name', self.x))
        out = self.power_of(self.atom('fact', n, ('call', 'fact', [step]))), {}
        for j in range(min(c, 0) + 1, max(c, 0) + 1):
            factor = self.read(symdiff.add(step, N(j)))
            out = self.mul(out, factor if c > 0 else self.inverse(factor))
        return out

    def root(self, u, r):
        """u^r, where u may itself be an even power: (v^2)^(1/2) = |v|"""
        u = symdiff.fold(u)
        if r.denominator % 2 == 0 and u[0] == 'bin' and u[1] == '^' and u[3][0] == 'num' and u[3][1].denominator == 1 and u[3][1] % 2 == 0 and self.dom:
            s = self.dom.sign(u[2])
            if s:
                return self.power(self.read(u[2] if s == 1 else ('neg', u[2])), r * u[3][1])
        return self.power(self.read(u), r)

    def varying(self, e, a, b):
        return self.exp(self.mul(b, self.ln(a, ('call', 'ln', [e[2]]))))

    def angle(self, f, a, u):
        """asin and atan at the usual values, else an unknown function"""
        third = lambda n, d: self.power(({ONE_M: Fraction(n, d)}, {}), HALF)
        known = {'asin': ((0, {}), (Fraction(1, 6), (1, 4)), (Fraction(1, 4), (1, 2)), (Fraction(1, 3), (3, 4)), (HALF, (1, 1))),
                 'atan': ((0, {}), (Fraction(1, 6), (1, 3)), (Fraction(1, 4), (1, 1)), (Fraction(1, 3), (3, 1)))}[f]
        if all(self.atoms[i][0] == 'prime' for m in a[0] for i, _ in m):
            for q, sq in known:
                v = third(*sq) if sq else ({}, {})
                for s in (1, -1):
                    if self.is_zero(self.add(a, v, Fraction(-s))):
                        return ({frozenset([(self.atom('pi', 0, PI), F1)]): s * q} if q else {}), {}
        return self.opaque(f, a, ('call', f, [u]))

    def zero(self, e):
        for _ in range(12):
            try:
                return self.is_zero(self.read(e))
            except Restart:
                self.reset()
            except BAD as ex:
                quiet(ex)
                return False
        return False


# ------------------------------------------------------------------ claims
def plain(ev, e, env, bound):
    """e with definitions, derivatives and exact numbers written in."""
    e = symdiff.inline(e, ev.defs, ev.lets)
    given = {}
    for n, v in env.items():
        if n in bound:
            continue
        v = Fraction(v.lo) if isinstance(v, I) and v.lo == v.hi and math.isfinite(v.lo) else v
        if isinstance(v, (int, Fraction)) and not isinstance(v, bool):
            given[n] = N(v)
    e = attain.unrolled(symdiff.expand_deriv(symdiff.subst(e, given)))
    left = names(e) - set(bound) - {'pi', 'e'}
    if left:
        raise Unknown('%s is not known exactly' % ', '.join(sorted(left)))
    return e


def names(e):
    if isinstance(e, list):
        return set().union(*map(names, e))
    if not isinstance(e, tuple):
        return set()
    return {e[1]} if e[0] == 'name' else set().union(*map(names, e[1:]))


def refuted(ev, dom, l, r, also=()):
    """Is there a point of the range where the enclosures of l and r are apart? also: expressions that must have a value there."""
    for p in dom.points():
        try:
            env = {dom.x: I.of(p)}
            for q in also:
                dom.at(q, env)
            if dom.whole:  # exactly, if both are rational there
                a, b = (rational(ev, q, {dom.x: p}) for q in (l, r))
                if None not in (a, b):
                    if a != b:
                        return True
                    continue
            a, b = dom.at(l, env), dom.at(r, env)
        except BAD as ex:
            quiet(ex)
            continue
        if a.lo > b.hi or b.lo > a.hi:
            return True
    return False


def equal(ev, dom, l, r, smooth=()):
    """Is l = r proved on the range? smooth: l and r have values where these have derivatives. Raises Unknown if not."""
    for q in smooth:
        dom.defined(q, smooth=True)
    for q in (r,) if smooth else (l, r):
        dom.defined(q)
    e = symdiff.sub(l, r)
    if Normal(dom, dom.x).zero(e):
        return True
    if dom.sign(l) and dom.sign(l) == dom.sign(r) and Normal(dom, dom.x).zero(symdiff.sub(symdiff.pw(l, N(2)), symdiff.pw(r, N(2)))):
        return True  # equal squares and equal signs
    if not dom.whole:  # the slope is 0, and so is the value at one point
        try:
            dom.defined(e, smooth=True)
            if Normal(dom, dom.x).zero(symdiff.d(e, dom.x)):
                for p in dom.points()[:10]:
                    if Normal(Range(ev, dom.x, N(0), N(1)), None).zero(symdiff.subst(e, {dom.x: N(p)})):
                        return True
        except BAD as ex:
            quiet(ex)
    raise Unknown('the two sides were not brought to the same form')


def interval_range(ev, name, args, env):
    """The variable and the open range of `x [, lo, hi]`."""
    if len(args) not in (1, 3) or args[0][0] != 'name':
        raise FlkError('%s: the range is written x or x, lo, hi' % name)
    x = args[0][1]
    lo, hi = args[1:] or INFINITE[::-1]
    return Range(ev, x, end(ev, lo, env), end(ev, hi, env))


def end(ev, e, env):
    """An end of a range, written out"""
    return e if e in INFINITE else symdiff.fold(plain(ev, e, env, ()))


def checked(ev, name, claim):
    """The truth of a claim: claim(ev) says True (proved) or False (refuted) or raises Unknown (refused)."""
    side = ev._child('interval', {})
    try:
        r = claim(side)
    except Unknown as ex:
        raise Inconclusive('%s: not proved (%s)' % (name, ex))
    except symdiff.NotDifferentiable as ex:
        raise Inconclusive('%s: not proved (%s)' % (name, ex))
    if r is False:
        ev.flags.add('BOUNDED')  # enclosures that are apart
    return r


def antiderivative(ev, args, env):
    if len(args) not in (3, 5):
        raise FlkError('antiderivative(F, f, x [, lo, hi])')

    def claim(ev):
        dom = interval_range(ev, 'antiderivative', args[2:], env)
        F, f = (plain(ev, q, env, (dom.x,)) for q in args[:2])
        F = without(F)
        slope = symdiff.d(F, dom.x)
        if refuted(ev, dom, symdiff.derivative(F, dom.x), f, [F]):  # no value where F may have no slope
            return False
        return equal(ev, dom, slope, f, [F])
    return checked(ev, 'antiderivative', claim)


def without(e):
    """log2 and log10 written with ln, whose slope is known"""
    if isinstance(e, list):
        return [without(q) for q in e]
    if not isinstance(e, tuple):
        return e
    e = tuple(without(q) for q in e)
    if e[0] == 'call' and e[1] in ('log2', 'log10'):
        return ('bin', '/', ('call', 'ln', e[2]), ('call', 'ln', [N(2 if e[1] == 'log2' else 10)]))
    return e


def two_sides(args, env, defs, lets):
    """Is identity(...) meant as identity(lhs, rhs, x [, lo, hi]) and not as identity(cond, x1, ..., xk)?"""
    if symdiff.two_sides(args):
        return True
    if len(args) not in (3, 5):
        return False
    e = symdiff.inline(args[0], defs, lets)
    return e[0] in ('num', 'name', 'neg', 'bin') or e[0] == 'call' and e[1] in FUNCTIONS


def _separate(ev, dom, l, r):
    """Refute equality at a rational interior point using disjoint real balls.
    Only the indicated elementary operations on the expanded trees are allowed.
    Overlap, a non-finite ball or an unsupported operation proves nothing.
    """
    try:
        from flint import arb, ctx, fmpq
    except ImportError:
        return False

    def ball(e, p):
        ev.tick()
        if e[0] == 'num' or e == ('name', dom.x):
            q = e[1] if e[0] == 'num' else p
            if type(q) in (int, Fraction):
                return arb(fmpq(q.numerator, q.denominator))
        if e == PI:
            return arb.pi()
        if e[0] == 'neg':
            return -ball(e[1], p)
        if e[0] == 'bin':
            op, a, b = e[1:]
            u = ball(a, p)
            if op == '^' and b[0] == 'num' and b[1].denominator == 1 and 0 < b[1] <= 1024:
                return u ** int(b[1])
            if op in ('+', '-', '*', '/'):
                v = ball(b, p)
                if op == '+':
                    return u + v
                if op == '-':
                    return u - v
                if op == '*':
                    return u * v
                return u / v
        if (e[0] == 'call' and len(e[2]) == 1 and e[1] in ('sqrt', 'sin', 'cos', 'asin', 'atan')
                and e[1] not in ev.defs and e[1] not in ev.odes):
            return getattr(ball(e[2][0], p), e[1])()
        raise Unknown('unsupported refinement')

    # A closed form is constant. For an identity try a few interior witnesses.
    for p in dom.points()[:1 if dom.x == '0' else 4]:
        try:
            for bits in (128, 256, 512):
                with ctx.workprec(bits):
                    a, b = ball(l, p), ball(r, p)
                    if a.is_finite() and b.is_finite() and not a.overlaps(b):
                        return True
        except Unknown:
            return False
        except (ZeroDivisionError, OverflowError, ValueError):
            continue
    return False


def _exact_claim(ev, dom, l, r):
    try:
        return equal(ev, dom, l, r)
    except Unknown:
        if _separate(ev, dom, l, r):
            ev.flags.add('BOUNDED')
            return False
        raise


def identity(ev, args, env):
    def claim(ev):
        dom = interval_range(ev, 'identity', args[2:], env)
        l, r = (cases_on(dom, without(plain(ev, q, env, (dom.x,)))) for q in args[:2])
        return not refuted(ev, dom, l, r) and _exact_claim(ev, dom, l, r)
    return checked(ev, 'identity', claim)


def decided(dom, c):
    """The truth of the condition c at every point of the open range, proved: True, False or None (not decided)."""
    if c[0] == 'not':
        r = decided(dom, c[1])
        return None if r is None else not r
    if c[0] in ('and', 'or'):
        a, b = decided(dom, c[1]), decided(dom, c[2])
        if c[0] == 'and':
            return False if False in (a, b) else True if a is True and b is True else None
        return True if True in (a, b) else False if a is False and b is False else None
    if c[0] != 'cmp' or len(c[1]) != 1:
        return None
    op, (u, v) = c[1][0], c[2]
    # Folding 0/x to 0 must not discard the point x = 0.
    dom.defined(u)
    dom.defined(v)
    d = symdiff.fold(('bin', '-', u, v))
    if d == N(0):
        s, zero = 0, True
    else:
        try:
            s = dom.sign(d)
        except BAD + (Unknown,) as ex:
            quiet(ex)
            return None
        if not s:
            return None
        zero = False
    if op == '=':
        return zero
    if op == '!=':
        return not zero
    if zero:
        return op in ('<=', '>=')
    return {'<': s < 0, '<=': s < 0, '>': s > 0, '>=': s > 0}.get(op)


def cases_on(dom, e):
    """e with every cases(...) whose conditions are decided on the whole open range replaced by its branch there."""
    if isinstance(e, list):
        return [cases_on(dom, q) for q in e]
    if not isinstance(e, tuple) or not e:
        return e
    if e[0] == 'call' and e[1] == 'cases':
        a = e[2]
        for k in range(0, len(a) - 1, 2):
            r = decided(dom, cases_on(dom, a[k]))
            if r is None:
                return e
            if r:
                return cases_on(dom, a[k + 1])
        if len(a) % 2:
            return cases_on(dom, a[-1])
        return e
    return tuple(cases_on(dom, q) for q in e)


def constant_near(ev, expr, x, a, sides, env):
    """The limit of expr at the exact point a when expr is provably one rational constant on each side near a
    (exact identity rules on an open range that leaves a out): {side: value}, or None."""
    out = {}
    side_ev = ev._child('interval', {})
    try:
        e = without(plain(side_ev, expr, env, (x,)))
    except BAD + (Unknown,) as ex:
        quiet(ex)
        return None
    delta = Fraction(1, 1024)
    for s in sides:
        lo, hi = (a, a + delta) if s > 0 else (a - delta, a)
        try:
            dom = Range(side_ev, x, N(lo), N(hi))
            f = cases_on(dom, e)
            v = I.of(creal(side_ev.ev(f, {x: I.of((lo + hi) / 2)})))
            if not (v.width < 1e-9):
                return None
            c = Fraction((v.lo + v.hi) / 2).limit_denominator(10 ** 6)
            if not (v.lo <= c <= v.hi):
                return None
            if refuted(side_ev, dom, f, N(c)) or not equal(side_ev, dom, f, N(c)):
                return None
        except BAD + (Unknown, symdiff.NotDifferentiable) as ex:
            quiet(ex)
            return None
        out[s] = c
    return out


def end_value(ev, dom, u, p, side):
    """lim u at the end p of the range, from inside: an expression, or inf or -inf (floats), or an enclosure"""
    at = Range(ev, dom.x, N(0), N(1))
    value = lambda e: symdiff.subst(e, {dom.x: p})

    def constant(e):
        try:
            at.defined(value(e))
            return True
        except Unknown:
            return False
    if p not in INFINITE:
        if constant(u):  # by continuity: every part of u has a value at p itself
            return value(u)
        v = None
        if u[0] == 'bin' and u[1] == '/':
            v = u[2], u[3]
        elif u[0] == 'call' and u[1] in ('tan', 'cot'):
            v = [('call', f, u[2]) for f in (('sin', 'cos') if u[1] == 'tan' else ('cos', 'sin'))]
        if v and constant(v[0]) and constant(v[1]) and Normal(at, dom.x).zero(value(v[1])):  # a pole: the sign is that of the two parts
            s, t = at.sign(value(v[0])), dom.sign(v[1])
            if s and t:
                return math.inf * s * t
        if u[0] == 'call' and u[1] in ('ln', 'log') and len(u[2]) == 1 and constant(u[2][0]) and Normal(at, dom.x).zero(value(u[2][0])):
            return -math.inf
    if p[0] != 'num' and p not in INFINITE:
        raise Unknown('the value of the substitution at an end')
    from . import gruntz
    try:
        r = gruntz.limit(ev, u, dom.x, p[1] if p[0] == 'num' else math.inf if p == INFINITE[0] else -math.inf, side)
    except (gruntz.Unknown,) + BAD as ex:
        quiet(ex)
        raise Unknown('the limit of the substitution at an end')
    ev.flags.add('TESTED')  # the level of every limit
    return r


def same_end(ev, v, c):
    """Is the end value v certainly c (True), certainly not (False)? Raises Unknown."""
    if isinstance(v, float) or c in INFINITE:
        w = math.inf if c == INFINITE[0] else -math.inf if c == INFINITE[1] else None
        if isinstance(v, float):
            return v == w
        return False  # a finite value is not infinite
    v = N(v) if isinstance(v, (int, Fraction)) else v
    a = v if isinstance(v, I) else I.of(creal(ev.ev(v, {})))
    b = I.of(creal(ev.ev(c, {})))
    if a.lo > b.hi or b.lo > a.hi:
        return False
    if not isinstance(v, I) and Normal(Range(ev, '0', N(0), N(1)), '0').zero(symdiff.sub(v, c)):
        return True
    raise Unknown('an end of the new range')


def substitution(ev, args, env):
    if len(args) != 3:
        raise FlkError('substitution(u, integral(f, x, a, b), integral(g, t, c, d))')

    def claim(ev):
        A, B = (symdiff.inline(q, ev.defs, ev.lets) for q in args[1:])
        for q in A, B:
            if q[0] != 'call' or q[1] != 'integral' or len(q[2]) != 4 or q[2][1][0] != 'name':
                raise FlkError('substitution(u, A, B): A and B are written integral(f, x, a, b)')
        x, t = A[2][1][1], B[2][1][1]
        if x == t:
            raise FlkError('substitution: use different letters in the two integrals, so that it is clear which one u is written in')
        u = without(plain(ev, args[0], env, (x, t)))
        used = names(u) & {x, t}
        if len(used) != 1:
            raise FlkError('substitution: u is written in the letter of one of the two integrals')
        if used == {t}:  # x = u(t)
            A, B, x, t = B, A, t, x
        f, g = plain(ev, A[2][0], env, (x,)), plain(ev, B[2][0], env, (t,))
        a, b, c, d = (end(ev, q, env) for q in A[2][2:] + B[2][2:])
        try:
            dom, way = Range(ev, x, a, b), 1
        except FlkError:
            dom, way = Range(ev, x, b, a), -1
        slope, moved = symdiff.derivative(u, x), symdiff.subst(without(g), {t: u})
        f = without(f)
        if refuted(ev, dom, f, symdiff.mul(moved, slope), [u]):
            return False
        dom.defined(u, smooth=True)
        ends = [same_end(ev, end_value(ev, dom, u, p, s * way), q) for p, q, s in ((a, c, 1), (b, d, -1))]
        if False in ends:
            return False
        dom.defined(moved)
        return equal(ev, dom, f, symdiff.mul(moved, symdiff.d(u, x)))
    return checked(ev, 'substitution', claim)


def rational(ev, e, env):
    """The value of e as a rational number, or None"""
    try:
        v = ev._child('exact', {}).ev(e, env)
    except Inexact:
        return None
    return Fraction(v) if isinstance(v, (int, Fraction)) and not isinstance(v, bool) else None


def telescope(ev, args, env):
    if len(args) not in (3, 4) or args[2][0] != 'name':
        raise FlkError('telescope(F, term, k [, a])')

    def claim(ev):
        k, a = args[2][1], rational(ev, args[3], env) if len(args) == 4 else F1
        if a is None or a.denominator != 1:
            raise FlkError('telescope: the first k is a whole number')
        dom = Range(ev, k, N(a), INFINITE[0], whole=True)
        F, term = (without(plain(ev, q, env, (k,))) for q in args[:2])
        after = symdiff.subst(F, {k: symdiff.add(('name', k), N(1))})
        step = ('bin', '-', after, F)
        return not refuted(ev, dom, step, term) and equal(ev, dom, step, term)
    return checked(ev, 'telescope', claim)


def integrated(e):
    """e with the integrals of polynomials with rational coefficients between finite limits written out"""
    if isinstance(e, list):
        return [integrated(q) for q in e]
    if not isinstance(e, tuple):
        return e
    e = tuple(integrated(q) for q in e)
    if e[0] == 'call' and e[1] == 'integral' and len(e[2]) == 4 and e[2][1][0] == 'name' and 'inf' not in names(e[2][2:]):
        # Recognise a polynomial before folding can erase an undefined factor.
        c = attain.poly(e[2][0], e[2][1][1])
        if c is not None:
            at = lambda p: [symdiff.mul(N(q / (k + 1)), symdiff.pw(p, N(k + 1))) for k, q in enumerate(c)]
            out = N(0)
            for hi, lo in zip(at(e[2][3]), at(e[2][2])):
                out = symdiff.add(out, symdiff.sub(hi, lo))
            return out
    return e


def closed_form(ev, args, env):
    if len(args) not in (2, 3):
        raise FlkError('closed_form(value, expr [, distance])')
    tol = rational(ev, args[2], env) if len(args) == 3 else None
    if len(args) == 3 and (tol is None or tol <= 0):
        raise FlkError('closed_form: the distance is a rational number greater than 0')
    if tol is None:
        try:  # both sides as rational numbers
            side = ev._child('exact', {})
            side.flags = set()
            v = [creal(side.ev(q, env)) for q in args]
            if all(isinstance(q, (int, Fraction)) and not isinstance(q, bool) for q in v) and side.level() == 'EXACT':
                return v[0] == v[1]
        except BAD as ex:
            quiet(ex)
        try:  # by the rules for roots, logarithms and sines
            side = ev._child('interval', {})
            l, r = (without(plain(side, integrated(symdiff.inline(q, side.defs, side.lets)), env, ())) for q in args)
            return _exact_claim(side, Range(side, '0', N(0), N(1)), l, r)
        except (Unknown,) + BAD as ex:
            quiet(ex)
    side = ev._child('interval', {})
    side.flags = set()
    a, b = (I.of(creal(side.ev(q, env))) for q in args[:2])
    if side.level() == 'TESTED':
        raise Inconclusive('closed_form: not proved (a value rests on samples or estimates, so its error bar is no proof)')
    if not all(map(math.isfinite, (a.lo, a.hi, b.lo, b.hi))):
        raise Inconclusive('closed_form: not proved (no finite enclosure)')
    ev.flags |= side.flags | {'BOUNDED'}
    far = max(Fraction(a.hi) - Fraction(b.lo), Fraction(b.hi) - Fraction(a.lo))  # no two points are farther apart
    near = max(Fraction(a.lo) - Fraction(b.hi), Fraction(b.lo) - Fraction(a.hi), Fraction(0))
    if near > (tol or 0):
        return False
    if tol is not None and far <= tol:
        return True
    raise Inconclusive('closed_form: not proved (the enclosures agree to within %.1e, which is no proof of %s)' % (float(far), 'equality' if tol is None else 'the distance'))
