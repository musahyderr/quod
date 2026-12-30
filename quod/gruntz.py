"""Limits of exp-log functions by the algorithm of D. Gruntz, On Computing Limits in a Symbolic Manipulation System, thesis
ETH Zurich No. 11432 (1996), chapter 3. Written from the description; no code taken over.

The idea: among the subexpressions find the class that varies most rapidly, write its members as powers of one w -> 0+, expand
in w, and go on with the leading coefficient, which varies more slowly. All arithmetic is exact: an expression is a sum of
rational multiples of products of atoms (x, pi, ln u, exp u, u^p). The sign of a constant is taken from an enclosure that
excludes 0; if it does not, the limit is refused. A coefficient that is 0 without being recognised is therefore never taken for
a leading one: its sign cannot be proved."""
import math
from fractions import Fraction
from . import interval as iv
from . import symdiff
from .interval import I, EmptyDomain

INF, NEG = 'inf', '-inf'
F1 = Fraction(1)
ROUNDS = (2, 4, 8, 16)


class Unknown(Exception):
    pass


class More(Exception):
    """The expansion has too few terms."""


class Sum:
    """{product: rational}; a product is a frozenset of (atom, exponent). At most one exp, with exponent 1."""
    __slots__ = ('t', 'key', 'h')

    def __init__(self, t):
        self.t = {m: c for m, c in t.items() if c}
        self.key = frozenset(self.t.items())
        self.h = hash(self.key)

    def __hash__(self):
        return self.h

    def __eq__(self, o):
        return isinstance(o, Sum) and self.h == o.h and self.key == o.key

    def rational(self):
        return Fraction(0) if not self.t else self.t.get(frozenset()) if len(self.t) == 1 else None


def rat(q):
    return Sum({frozenset(): Fraction(q)})


def atom(a, p=F1):
    return Sum({frozenset([(a, Fraction(p))]): F1})


ZERO, ONE = rat(0), rat(1)
X = atom(('x',))
PI = atom(('pi',))


def add(a, b, k=F1):
    out = dict(a.t)
    for m, c in b.t.items():
        out[m] = out.get(m, 0) + k * c
    return Sum(out)


def scale(a, k):
    return Sum({m: c * k for m, c in a.t.items()})


def factors(n):
    """n > 0 as {prime: power}; a large rest stays whole."""
    out, p = {}, 2
    while p * p <= n and p < 2000:
        while n % p == 0:
            out[p] = out.get(p, 0) + 1
            n //= p
        p += 1
    if n > 1:
        out[n] = out.get(n, 0) + 1
    return out


def primes(q):
    out = factors(q.numerator)
    for p, e in factors(q.denominator).items():
        out[p] = out.get(p, 0) - e
    return out


def has_x(a):
    """Does the atom or sum contain x?"""
    if isinstance(a, Sum):
        return any(has_x(b) for m in a.t for b, _ in m)
    return a[0] == 'x' or len(a) > 1 and has_x(a[1])


class Limits:
    def __init__(self, tick=lambda: None):
        self.tick, self.depth = tick, 0
        self.lim, self.sgn, self.fast, self.val, self.moved = {X: INF}, {}, {}, {}, {}

    # ------------------------------------------------------------ arithmetic
    def mul(self, a, b):
        out = ZERO
        plain = {}
        if len(a.t) * len(b.t) > 4000:
            raise Unknown
        self.tick()
        for m, c in a.t.items():
            for n, d in b.t.items():
                if not m or not n:
                    k = m or n
                    plain[k] = plain.get(k, 0) + c * d
                    continue
                powers, arg = dict(m), None
                for f, p in n:
                    if f[0] == 'exp':
                        g = next((g for g in powers if g[0] == 'exp'), None)
                        if g is not None:
                            del powers[g]
                            arg = add(f[1], g[1])
                            continue
                    powers[f] = powers.get(f, 0) + p
                whole, k = [], c * d
                if arg is not None:
                    whole.append(self.exp(arg))
                for f, p in list(powers.items()):
                    if p == 0:
                        del powers[f]
                    elif f[0] == 'pow':
                        q = f[1].rational()
                        if q is not None and not 0 < p < 1:
                            k *= q ** math.floor(p)
                            powers[f] = p - math.floor(p)
                            if not powers[f]:
                                del powers[f]
                        elif p.denominator == 1 and p > 0:
                            del powers[f]
                            whole.append(self.pow(f[1], p))
                key = frozenset(powers.items())
                if whole:
                    r = Sum({key: k})
                    for w in whole:
                        r = self.mul(r, w)
                    out = add(out, r)
                else:
                    plain[key] = plain.get(key, 0) + k
        return add(out, Sum(plain)) if out.t else Sum(plain)

    def positive(self, a):
        s = self.sign(a)
        if s <= 0:
            raise EmptyDomain('not real beside the limit point') if s < 0 else Unknown
        return True

    def pow(self, a, p):
        p = Fraction(p)
        if p == 0:
            return ONE
        if p == 1:
            return a
        if not a.t:
            if p < 0:
                raise EmptyDomain('division by zero')
            return ZERO
        if len(a.t) == 1:
            (m, c), = a.t.items()
            if p.denominator == 1:
                out = rat(c ** int(p))
            else:
                if c < 0 and not m:
                    raise EmptyDomain('even root of a negative number')
                if c < 0:
                    self.positive(a)
                    raise Unknown
                out = ONE
                for q, e in primes(c).items():
                    e = e * p
                    out = self.mul(out, scale(atom(('pow', rat(q)), e - math.floor(e)) if e.denominator > 1 else ONE, Fraction(q) ** math.floor(e)))
            for f, e in m:
                if f[0] == 'exp':
                    out = self.mul(out, self.exp(scale(f[1], p)))
                else:
                    if p.denominator != 1 and f[0] == 'ln':
                        self.positive(atom(f))
                    if p.denominator != 1 and f[0] == 'pow' and e.denominator == 1:
                        self.positive(f[1])
                    out = self.mul(out, atom(f, e * p))
            return out
        if p.denominator == 1 and p > 0:
            if p > 24:
                raise Unknown
            out = ONE
            for _ in range(int(p)):
                out = self.mul(out, a)
            return out
        if p.denominator != 1:
            self.positive(a)
        elif self.sign(a) == 0:
            raise Unknown
        return atom(('pow', a), p)

    def ln(self, a):
        if not a.t:
            raise EmptyDomain('log of 0')
        if len(a.t) == 1:
            (m, c), = a.t.items()
            if c < 0:
                self.positive(a)
                raise Unknown
            out = ZERO
            for q, e in primes(c).items():
                out = add(out, scale(atom(('ln', rat(q))), e))
            for f, e in m:
                if f[0] == 'exp':
                    out = add(out, f[1])
                elif f[0] == 'pow':
                    self.positive(f[1])
                    out = add(out, scale(atom(('ln', f[1])), e))
                else:
                    if f[0] == 'ln':
                        self.positive(atom(f))
                    out = add(out, scale(atom(('ln', atom(f))), e))
            return out
        self.positive(a)
        return atom(('ln', a))

    def exp(self, a):
        rest, out = {}, ONE
        for m, c in a.t.items():
            if len(m) == 1:
                (f, p), = m
                if f[0] == 'ln' and p == 1:
                    out = self.mul(out, self.pow(f[1], c))
                    continue
            rest[m] = c
        return self.mul(out, atom(('exp', Sum(rest)))) if rest else out

    # ------------------------------------------------------------ constants
    def value(self, a):
        """An enclosure of a constant."""
        if a not in self.val:
            total = I(0.0)
            for m, c in a.t.items():
                v = I.of(c)
                for f, p in m:
                    if f[0] == 'x':
                        raise Unknown
                    b = iv.PI if f[0] == 'pi' else iv.exp(self.value(f[1])) if f[0] == 'exp' else iv.log(self.value(f[1])) if f[0] == 'ln' else self.value(f[1])
                    v = v * (b.ipow(int(p)) if p.denominator == 1 else iv.power(b, I.of(p)))
                total = total + v
            self.val[a] = total
        return self.val[a]

    # ------------------------------------------------------------ the algorithm
    def limit(self, a):
        """INF, NEG or a constant."""
        if not has_x(a):
            return a
        if a not in self.lim:
            for (e, c), sure in self.leading(a, False):
                s = self.sign(e)
                self.lim[a] = ZERO if s > 0 else self.limit(c) if s == 0 else INF if self.sign_sure(c) > 0 else NEG
        return self.lim[a]

    def sign_sure(self, a):
        s = self.sign(a)
        if s == 0:
            raise Unknown
        return s

    def sign(self, a):
        """The sign for all large x; 0 only for the sum 0 itself."""
        q = a.rational()
        if q is not None:
            return (q > 0) - (q < 0)
        if a not in self.sgn:
            if not has_x(a):
                v = self.value(a)
                if not (v.lo > 0 or v.hi < 0):
                    raise Unknown
                self.sgn[a] = 1 if v.lo > 0 else -1
            elif a == X or len(a.t) == 1 and next(iter(a.t.values())) > 0 and all(f[0] in ('x', 'pi', 'exp') for f, _ in next(iter(a.t))):
                self.sgn[a] = 1
            else:
                for (e, c), sure in self.leading(a, True):
                    self.sgn[a] = self.sign_sure(c)
        return self.sgn[a]

    def leading(self, a, need):
        """[((exponent, coefficient), True)] of the leading term in the most rapidly varying w."""
        self.tick()
        self.depth += 1
        if self.depth > 60:
            self.depth -= 1
            raise Unknown
        try:
            top = self.mrv(a)
            for _ in range(12):
                if ('x',) not in top:
                    break
                a = self.shift(a)
                top = self.mrv(a)
            else:
                raise Unknown
            if not top:
                raise Unknown
            g = min(top, key=lambda f: size(f[1]))
            s = g[1] if self.limit(g[1]) == NEG else scale(g[1], -1)  # w = exp(s) -> 0
            for n in ROUNDS:
                try:
                    terms, order = Expansion(self, top, s, n).sum(a)
                except More:
                    continue
                if terms:
                    return [(terms[0], True)]
                if not need and (order is None or self.sign(order) > 0):
                    return [((ONE, ONE), True)]  # it tends to 0
            raise Unknown
        finally:
            self.depth -= 1

    def shift(self, a):
        """x -> exp(x)"""
        if a not in self.moved:
            out = ZERO
            for m, c in a.t.items():
                r = rat(c)
                for f, p in m:
                    if f[0] == 'x':
                        b = self.exp(scale(X, p))
                    elif not has_x(f):
                        b = atom(f, p)
                    else:
                        u = self.shift(f[1])
                        b = self.pow(u if f[0] == 'pow' else self.ln(u) if f[0] == 'ln' else self.exp(u), p)
                    r = self.mul(r, b)
                out = add(out, r)
            self.moved[a] = out
        return self.moved[a]

    def mrv(self, a):
        """The atoms (x or exp u) of the most rapidly varying class."""
        if a not in self.fast:
            top = frozenset()
            for m in a.t:
                for f, _ in m:
                    if not has_x(f):
                        continue
                    if f[0] == 'x':
                        new = frozenset([f])
                    else:
                        new = self.mrv(f[1])
                        if f[0] == 'exp' and self.limit(f[1]) in (INF, NEG):
                            new = self.faster(frozenset([f]), new)
                    top = self.faster(top, new)
            self.fast[a] = top
        return self.fast[a]

    def faster(self, s, t):
        if not s or not t or s & t:
            return s | t
        for p, q in ((s, t), (t, s)):
            # exp(h) against x, with h -> +-inf a sum of powers of x: |h| > c x^r with r > 0, so exp(h) wins. Everything else
            # comes down to this case after some steps x -> exp(x).
            if ('x',) in q and any(f[0] == 'exp' and all(b[0] == 'x' or not has_x(b) for m in f[1].t for b, _ in m) for f in p):
                return p
        f, g = [X_LN if f[0] == 'x' else f[1] for f in (next(iter(s)), next(iter(t)))]
        r = self.limit(self.mul(f, self.pow(g, -1)))
        return s if r in (INF, NEG) else t if not r.t else s | t


X_LN = atom(('ln', X))


def size(a):
    return sum(1 + sum(1 + (size(f[1]) if len(f) > 1 else 0) for f, _ in m) for m in a.t)


class Expansion:
    """Series in w = exp(s): ([(exponent, coefficient), ...] ascending, order), the order None if nothing is left out."""

    def __init__(self, L, top, s, n):
        self.L, self.top, self.s, self.n, self.memo = L, top, s, n, {}

    def inside(self, f):
        return f in self.top or len(f) > 1 and any(self.inside(g) for m in f[1].t for g, _ in m)

    def less(self, a, b):
        return self.L.sign(add(a, b, -1)) < 0

    def tidy(self, terms, order):
        out = {}
        for e, c in terms:
            out[e] = add(out[e], c) if e in out else c
        kept = []
        for e, c in out.items():
            if c.t and (order is None or self.less(e, order)):
                i = len(kept)
                while i and self.less(e, kept[i - 1][0]):
                    i -= 1
                kept.insert(i, (e, c))
        if len(kept) > 200:
            raise Unknown
        return kept, order

    def low(self, s):
        return s[0][0][0] if s[0] else s[1]

    def first(self, a, b):
        return b if a is None else a if b is None else a if self.less(a, b) else b

    def plus(self, a, b):
        return self.tidy(a[0] + b[0], self.first(a[1], b[1]))

    def times(self, a, b):
        order = None
        for p, q in ((a, b), (b, a)):
            if p[1] is not None:
                low = self.low(q)
                if low is None:
                    return [], None
                order = self.first(order, add(p[1], low))
        return self.tidy([(add(e, f), self.L.mul(c, d)) for e, c in a[0] for f, d in b[0]], order)

    def scaled(self, a, e, c):
        """a times c w^e"""
        return [(add(f, e), self.L.mul(d, c)) for f, d in a[0]], None if a[1] is None else add(a[1], e)

    def split(self, a):
        """a = c w^e (1 + u)"""
        if not a[0]:
            raise EmptyDomain('zero beside the limit point') if a[1] is None else More
        e, c = a[0][0]
        self.L.sign_sure(c)
        down, inv = scale(e, -1), self.L.pow(c, -1)
        return e, c, self.scaled((a[0][1:], a[1]), down, inv)

    def taylor(self, u, coefficient):
        """sum of coefficient(j) u^j for a small u"""
        low = self.low(u)
        if low is None:
            return [(ZERO, rat(coefficient(0)))] if coefficient(0) else [], None
        if self.L.sign(low) <= 0:
            raise More if not u[0] else Unknown
        out, p = ([(ZERO, rat(coefficient(0)))] if coefficient(0) else [], None), ([(ZERO, ONE)], None)
        for j in range(1, self.n + 1):
            p = self.times(p, u)
            out = self.plus(out, self.scaled(p, ZERO, rat(coefficient(j))))
        return self.plus(out, ([], scale(low, self.n + 1)))

    def power(self, a, p):
        if p == 1:
            return a
        e, c, u = self.split(a)

        def binom(j):
            r = F1
            for i in range(j):
                r = r * (p - i) / (i + 1)
            return r
        return self.scaled(self.taylor(u, binom), scale(e, p), self.L.pow(c, p))

    def sum(self, a):
        if a not in self.memo:
            out = [], None
            for m, c in a.t.items():
                r = [(ZERO, rat(c))], None
                for f, p in m:
                    r = self.times(r, self.atom(f, p))
                out = self.plus(out, r)
            self.memo[a] = out
        return self.memo[a]

    def atom(self, f, p):
        L = self.L
        L.tick()
        if not self.inside(f):
            return [(ZERO, atom(f, p))], None
        if f[0] == 'pow':
            return self.power(self.sum(f[1]), p)
        if f[0] == 'ln':
            e, c, u = self.split(self.sum(f[1]))
            log = self.taylor(u, lambda j: Fraction((-1) ** (j + 1), j) if j else Fraction(0))
            return self.power(self.plus(log, ([(ZERO, add(L.ln(c), L.mul(e, self.s)))], None)), p)
        arg = self.sum(f[1])
        if arg[1] is not None and L.sign(arg[1]) <= 0:
            raise More
        head, tail = ZERO, []
        for e, c in arg[0]:
            s = L.sign(e)
            if s < 0:
                raise Unknown
            if s == 0:
                head = c
            else:
                tail.append((e, c))
        k = ZERO
        if f in self.top:
            k = L.limit(L.mul(f[1], L.pow(self.s, -1)))
            if k in (INF, NEG):
                raise Unknown
        return self.scaled(self.taylor((tail, arg[1]), lambda j: Fraction(1, math.factorial(j))), k, L.exp(add(head, L.mul(k, self.s), -1)))


# ---------------------------------------------------------------- from an expression of the language
def read(L, e, x, at):
    go = lambda u: read(L, u, x, at)
    if e[0] == 'num':
        return rat(Fraction(e[1]))
    if e[0] == 'name':
        if e[1] == x:
            return at
        if e[1] in ('pi', 'e'):
            return PI if e[1] == 'pi' else L.exp(ONE)
        raise Unknown
    if e[0] == 'neg':
        return scale(go(e[1]), -1)
    if e[0] == 'bin' and e[1] in '+-':
        return add(go(e[2]), go(e[3]), 1 if e[1] == '+' else -1)
    if e[0] == 'bin' and e[1] in '*/':
        b = go(e[3])
        return L.mul(go(e[2]), b if e[1] == '*' else L.pow(b, -1))
    if e[0] == 'bin' and e[1] == '^':
        a, b = go(e[2]), go(e[3])
        q = b.rational()
        return L.pow(a, q) if q is not None else L.exp(L.mul(b, L.ln(a)))
    if e[0] == 'call' and len(e[2]) == 1:
        f, a = e[1], go(e[2][0])
        if f in ('ln', 'log'):
            return L.ln(a)
        if f == 'exp':
            return L.exp(a)
        if f == 'sqrt':
            return L.pow(a, Fraction(1, 2))
        if f == 'cbrt':
            return L.pow(a, Fraction(1, 3)) if L.sign(a) >= 0 else scale(L.pow(scale(a, -1), Fraction(1, 3)), -1)
        if f == 'abs':
            return a if L.sign(a) >= 0 else scale(a, -1)
        if f in ('sinh', 'cosh', 'tanh'):
            p, m = L.exp(a), L.exp(scale(a, -1))
            s, c = add(p, m, -1), add(p, m)
            return scale(s if f == 'sinh' else c, Fraction(1, 2)) if f != 'tanh' else L.mul(s, L.pow(c, -1))
    if e[0] == 'call' and e[1] in ('ln', 'log') and len(e[2]) == 2:
        return L.mul(L.ln(go(e[2][0])), L.pow(L.ln(go(e[2][1])), -1))
    raise Unknown


def limit(ev, e, x, a, side):
    """The limit from one side as a Fraction, an enclosure, inf or -inf (floats). e: definitions written out, no other unknowns;
    a: a Fraction, math.inf or -math.inf."""
    L = Limits(ev.tick)
    at = X if a == math.inf else scale(X, -1) if a == -math.inf else add(rat(a), scale(atom(('x',), -1), side))
    try:
        r = L.limit(read(L, e, x, at))
        if r in (INF, NEG):
            return math.inf if r == INF else -math.inf
        return r.rational() if r.rational() is not None else L.value(r)
    except (RecursionError, OverflowError, ZeroDivisionError):
        raise Unknown
