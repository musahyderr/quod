"""The independent final check: recompute the engine's claim by other code, and compare.

Shared with the engine: the parser and the question object (parse.py, program.variant, stdlib.flk as text). Not
used: the evaluator, the solver, claims, guard. Numbers here are exact rationals and python-flint (Arb) balls.

Each reading is recomputed as ('value', ...) / ('refuted', why) / Cannot(why). The record the engine emits is then
confirmed (`confirmed: independent`), marked `confirmed: engine-only` (not re-checkable here: the engine's level stands,
but such a refutation rules no reading out), or refused. Never upgraded.

What can be re-checked: finite arithmetic, sets and counts, vectors and matrices, elementary functions (Arb), integer
unknowns by full enumeration, real unknowns fixed by linear equations, integrals over finite intervals (Arb's
integrator), derivatives at a point (Taylor series), inverses and linear systems (FLINT), real roots of rational
polynomials, values of a differential equation's solution (validated Taylor steps). Everything else is Cannot."""
import itertools
import math
import re
import time
from fractions import Fraction

from .parse import parse_expr
from .k1status import display_mark, marked

try:
    import flint
except ImportError:  # without it nothing irrational can be re-checked
    flint = None

PREC = 200
SECONDS = 8.0
MAX_ITEMS = 1_000_000


class Cannot(Exception):
    """This checker cannot decide. It says nothing about the claim."""


class NonLinear(Cannot):
    pass


class Lin:
    """const + sum of coef*unknown, all rational: what a real unknown is while linear equations are collected."""

    def __init__(self, const, coef=None):
        self.const, self.coef = const, coef or {}

    def plus(self, other, sign=1):
        o = other if isinstance(other, Lin) else Lin(rational(other))
        coef = dict(self.coef)
        for k, v in o.coef.items():
            coef[k] = coef.get(k, 0) + sign * v
        coef = {k: v for k, v in coef.items() if v}
        const = self.const + sign * o.const
        return Lin(const, coef) if coef else const

    def times(self, c):
        return Lin(self.const * c, {k: v * c for k, v in self.coef.items()}) if c else Fraction(0)


def rational(v):
    if isinstance(v, Fraction):
        return v
    raise NonLinear('not linear with rational coefficients')


def isnum(v):
    return isinstance(v, Fraction) or flint is not None and isinstance(v, flint.arb)


def ball(v):
    if flint is None:
        raise Cannot('python-flint is not installed')
    if isinstance(v, Fraction):
        return flint.arb(flint.fmpq(v.numerator, v.denominator))
    if isinstance(v, flint.arb):
        return v
    raise Cannot('a number was expected')


def finite(x):
    if not x.is_finite():
        raise Cannot('not a finite number (outside a domain?)')
    return x


def integer(v):
    if isinstance(v, Fraction) and v.denominator == 1:
        return v.numerator
    raise Cannot('an exact integer was expected')


def arith(op, a, b):
    if isinstance(a, list) or isinstance(b, list):
        return list_arith(op, a, b)
    if isinstance(a, Lin) or isinstance(b, Lin):
        if op in '+-':
            return a.plus(b, 1 if op == '+' else -1) if isinstance(a, Lin) else Lin(rational(a)).plus(b, 1 if op == '+' else -1)
        if op == '*' and not (isinstance(a, Lin) and isinstance(b, Lin)):
            x, c = (a, b) if isinstance(a, Lin) else (b, a)
            return x.times(rational(c))
        if op == '/' and isinstance(a, Lin) and rational(b):
            return a.times(1 / b)
        raise NonLinear('not linear')
    if not (isnum(a) and isnum(b)):
        raise Cannot('arithmetic on something that is not a number')
    if op == '^':
        return power(a, b)
    if not (isinstance(a, Fraction) and isinstance(b, Fraction)):
        a, b = ball(a), ball(b)
    if op == '+':
        return a + b
    if op == '-':
        return a - b
    if op == '*':
        return a * b
    if isinstance(b, Fraction) and not b:
        raise Cannot('division by zero')
    return finite(a / b) if not isinstance(b, Fraction) else a / b


def power(a, b):
    if isinstance(b, Fraction) and b.denominator == 1:
        n = b.numerator
        if abs(n) > 10000:
            raise Cannot('exponent too large')
        if isinstance(a, Fraction):
            if not a and n <= 0:
                raise Cannot('0 to a power that is not positive')
            if n * max(a.numerator.bit_length(), a.denominator.bit_length()) > 200000:
                raise Cannot('number too large')
            return a ** n
        return finite(a ** n)
    base = ball(a)
    if not base > 0:
        raise Cannot('a fractional power of something not certainly positive')
    return finite((base.log() * ball(b)).exp())


def is_matrix(a):
    return isinstance(a, list) and bool(a) and all(isinstance(r, list) and r and len(r) == len(a[0])
                                                   and not any(isinstance(x, list) for x in r) for r in a)


def total(xs):
    r = Fraction(0)
    for x in xs:
        r = arith('+', r, x)
    return r


def dot(u, v):
    if not (isinstance(u, list) and isinstance(v, list)) or len(u) != len(v):
        raise Cannot('dot needs two vectors of one length')
    return total(arith('*', a, b) for a, b in zip(u, v))


def list_arith(op, a, b):
    la, lb = isinstance(a, list), isinstance(b, list)
    if op == '*' and la and lb:
        if is_matrix(a) and is_matrix(b) and len(a[0]) == len(b):
            return [[dot(r, list(c)) for c in zip(*b)] for r in a]
        if is_matrix(a):
            return [dot(r, b) for r in a]
    elif op == '^' and la and is_matrix(a) and len(a) == len(a[0]) and integer(b) >= 0:
        if b > 64:
            raise Cannot('matrix power too large')
        r = identity(len(a))
        for _ in range(int(b)):
            r = list_arith('*', r, a)
        return r
    elif op in '+-' and la and lb and len(a) == len(b):
        return [arith(op, x, y) for x, y in zip(a, b)]
    elif op == '*' and la != lb:
        s, v = (a, b) if lb else (b, a)
        return [arith('*', s, x) for x in v]
    elif op == '/' and la and not lb:
        return [arith('/', x, b) for x in a]
    raise Cannot('this operation on lists')


def identity(n):
    return [[Fraction(int(i == j)) for j in range(n)] for i in range(n)]


def det(a):
    if not is_matrix(a) or len(a) != len(a[0]) or len(a) > 6:
        raise Cannot('det needs a small square matrix')
    if len(a) == 1:
        return a[0][0]
    return total(arith('*', arith('*', Fraction((-1) ** c), a[0][c]), det([r[:c] + r[c + 1:] for r in a[1:]]))
                 for c in range(len(a)))


def adj(a):
    n = len(a)
    if n == 1:
        return [[Fraction(1)]]
    return [[arith('*', Fraction((-1) ** (i + j)), det([r[:i] + r[i + 1:] for k, r in enumerate(a) if k != j]))
             for j in range(n)] for i in range(n)]


def equal(a, b):
    """True / False / None."""
    if isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            return False
        return conjunction(equal(x, y) for x, y in zip(a, b))
    if isinstance(a, Fraction) and isinstance(b, Fraction) or isinstance(a, bool) and isinstance(b, bool):
        return a == b
    if isnum(a) and isnum(b):
        return None if ball(a).overlaps(ball(b)) else False
    raise Cannot('values that cannot be compared')


def conjunction(values):
    out = True
    for v in values:
        if v is False:
            return False
        if v is None:
            out = None
        elif v is not True:
            raise Cannot('a truth value was expected')
    return out


def negate(v):
    if v is None:
        return None
    if isinstance(v, bool):
        return not v
    raise Cannot('a truth value was expected')


def compare(op, a, b):
    if op == '=':
        return equal(a, b)
    if op == '!=':
        return negate(equal(a, b))
    if op == 'in':
        if not isinstance(b, list):
            raise Cannot('membership in something that is not a list')
        return negate(conjunction(negate(equal(a, x)) for x in b))
    if not (isnum(a) and isnum(b)):
        raise Cannot('order of values that are not real numbers')
    if not (isinstance(a, Fraction) and isinstance(b, Fraction)):
        a, b = ball(a), ball(b)
    if op in ('>', '>='):
        a, b, op = b, a, op.replace('>', '<')
    if isinstance(a, Fraction):
        return a < b if op == '<' else a <= b
    if a < b if op == '<' else a <= b:
        return True
    if a >= b if op == '<' else a > b:
        return False
    return None


def root(x):
    if isinstance(x, Fraction) and x >= 0:
        p, q = math.isqrt(x.numerator), math.isqrt(x.denominator)
        if p * p == x.numerator and q * q == x.denominator:
            return Fraction(p, q)
    b = ball(x)
    if isinstance(x, Fraction) and x < 0 or not isinstance(x, Fraction) and not b >= 0:
        raise Cannot('square root of something not certainly non-negative')
    return finite(b.sqrt())


def real_fn(name, zero_at=None, positive=False):
    def f(x):
        if isinstance(x, Fraction) and x == zero_at:
            return Fraction(0)
        b = ball(x)
        if positive and not b > 0:
            raise Cannot('log of something not certainly positive')
        return finite(getattr(b, name)())
    return f


def as_list(v):
    if isinstance(v, list):
        return v
    raise Cannot('a list was expected')


def spread(xs):
    return as_list(xs[0]) if len(xs) == 1 else list(xs)


def extreme(xs, which):
    if not xs:
        raise Cannot('maximum or minimum of nothing')
    best = xs[0]
    for x in xs[1:]:
        r = compare('>' if which == 'max' else '<', x, best)
        if r is None:
            if isinstance(x, Fraction) and isinstance(best, Fraction):
                raise Cannot('order undecided')
            best = getattr(ball(best), which)(ball(x))
        elif r:
            best = x
    return best


def distinct(xs):
    out = []
    for x in xs:
        dup = False
        for y in out:
            r = equal(x, y)
            if r is None:
                raise Cannot('cannot tell two values apart')
            dup = dup or r
        if not dup:
            out.append(x)
        if len(out) > 5000:
            raise Cannot('set too large')
    return out


def small(n, limit=5000):
    n = integer(n)
    if not 0 <= n <= limit:
        raise Cannot('integer out of range')
    return n


def choose(n, k):
    n, k = integer(n), integer(k)
    if n < 0 or n > 5000:
        raise Cannot('binomial outside 0..5000')
    return Fraction(math.comb(n, k) if 0 <= k <= n else 0)


def bounded(it, count):
    if count > MAX_ITEMS:
        raise Cannot('too many cases to enumerate')
    return [list(c) for c in it]


def subsets(s, k=None):
    s = as_list(s)
    if k is None:
        if len(s) > 18:
            raise Cannot('too many cases to enumerate')
        return [list(c) for r in range(len(s) + 1) for c in itertools.combinations(s, r)]
    k = small(k)
    return bounded(itertools.combinations(s, k), math.comb(len(s), k))


def permutations(s, k=None):
    s = as_list(s)
    k = len(s) if k is None else small(k)
    return bounded(itertools.permutations(s, k), math.perm(len(s), k))


def tuples(s, n):
    s, n = as_list(s), small(n, 40)
    return bounded(itertools.product(s, repeat=n), len(s) ** n)


# ---------------------------------------------------------------- matrices, by FLINT, then multiplied back here

def exact_matrix(a):
    if flint is None:
        raise Cannot('python-flint is not installed')
    if not (is_matrix(a) and 0 < len(a) == len(a[0]) <= 30 and all(isinstance(x, Fraction) for r in a for x in r)):
        raise Cannot('a small square matrix of rationals was expected')
    return flint.fmpq_mat([[flint.fmpq(x.numerator, x.denominator) for x in r] for r in a])


def matrix_solve(a, rhs):
    """X with a X = rhs, one row of rhs per row of a. The product is formed again here, in Fractions."""
    m = exact_matrix(a)
    if not m.det():
        raise Cannot('the matrix is singular')
    x = m.solve(flint.fmpq_mat([[flint.fmpq(v.numerator, v.denominator) for v in r] for r in rhs]))
    x = [[Fraction(int(v.p), int(v.q)) for v in r] for r in x.table()]
    if [[sum(u * v for u, v in zip(row, col)) for col in zip(*x)] for row in a] != rhs:
        raise Cannot('the solution does not satisfy the system')
    return x


def inverse(a):
    exact_matrix(a)
    return matrix_solve(a, identity(len(a)))


def linsolve(a, b):
    if not (isinstance(b, list) and is_matrix(a) and 0 < len(b) == len(a) == len(a[0]) <= 30):
        raise Cannot('a square system was expected')
    if flint is not None and not all(isinstance(v, Fraction) for v in b + [x for r in a for x in r]):
        # irrational entries: Arb's rigorous enclosure, which it gives only where the matrix is certainly invertible
        try:
            x = flint.arb_mat([[ball(v) for v in r] for r in a]).solve(flint.arb_mat([[ball(v)] for v in b]))
        except ZeroDivisionError:
            raise Cannot('the matrix may be singular')
        return [finite(r[0]) for r in x.table()]
    exact_matrix(a)
    return [r[0] for r in matrix_solve(a, [[v] for v in b])]


# ---------------------------------------------------------------- integrals and derivatives: the body as a function of x

def used_names(e):
    if isinstance(e, tuple) and len(e) == 2 and e[0] == 'name':
        yield e[1]
    elif isinstance(e, (tuple, list)):
        for x in e:
            yield from used_names(x)


class Curve:
    """The expression as a function of the variables in `bound`. A bound value is an acb ball (integral: `series`
    False) or a truncated Taylor series (derivative). `analytic` is Arb's flag: where set, a result is given only if
    the function is holomorphic on the whole ball. A part that does not use a bound name goes to the exact evaluator."""

    def __init__(self, ev, series):
        self.ev, self.series, self.analytic, self.constants = ev, series, False, {}

    def constant(self, v):
        v = ball(v)
        return flint.arb_series([v]) if self.series else flint.acb(v)

    def head(self, v):
        """The real number that decides a branch: the value itself at the point, or the real part on the ball."""
        if not self.series:
            return v.real
        c = v.coeffs()
        return c[0] if c else flint.arb(0)

    def nothing(self):
        if self.series:
            raise Cannot('not differentiable there, or outside the domain')
        return flint.acb(flint.arb('nan'), flint.arb('nan'))

    def at(self, e, env, bound):
        if time.time() > self.ev.deadline:
            raise Cannot('the final check ran out of time')
        if not any(n in bound for n in used_names(e)):
            if any(n in env for n in used_names(e)):
                return self.constant(self.ev.ev(e, env))
            if id(e) not in self.constants:
                self.constants[id(e)] = self.ev.ev(e, env)
            return self.constant(self.constants[id(e)])
        kind = e[0]
        if kind == 'name':
            return bound[e[1]]
        if kind == 'neg':
            return -self.at(e[1], env, bound)
        if kind == 'bin':
            op = e[1]
            if op == '^':
                return self.raised(e[2], e[3], env, bound)
            a, b = self.at(e[2], env, bound), self.at(e[3], env, bound)
            if op == '+':
                return a + b
            if op == '-':
                return a - b
            if op == '*':
                return a * b
            if op == '/':
                if self.series and not (self.head(b) > 0 or self.head(b) < 0):
                    raise Cannot('division by something that may be zero')
                return a / b
        if kind == 'call':
            return self.call(e[1], e[2], env, bound)
        if kind == 'comp' and e[1] in ('sum', 'prod') and e[4] is None and len(e[3]) == 1:
            _, agg, body, ((names, it),), _ = e
            if isinstance(names, list) or any(n in bound for n in used_names(it)):
                raise Cannot('a range that moves with the variable')
            out = self.constant(Fraction(int(agg == 'prod')))
            inner = {k: v for k, v in bound.items() if k != names}
            for item in as_list(self.ev.ev(it, env)):
                v = self.at(body, {**env, names: item}, inner)
                out = out + v if agg == 'sum' else out * v
            return out
        raise Cannot('expression kind %r in a function is not re-checked' % kind)

    def positive(self, v, closed=False):
        """v as the argument of a root or logarithm. False: not allowed here."""
        h = self.head(v)
        if self.series:
            return bool(h > 0)
        return not (v.imag == 0 and (h < 0 or not closed and h <= 0))

    def raised(self, base, exponent, env, bound):
        fixed = None
        if not any(n in bound for n in used_names(exponent)):
            fixed = self.ev.ev(exponent, env)
        if isinstance(fixed, Fraction) and fixed.denominator == 1:
            n = fixed.numerator
            if abs(n) > 1000:
                raise Cannot('exponent too large')
            v = self.at(base, env, bound)
            if not self.series:
                return v ** n
            if n < 0 and not (self.head(v) > 0 or self.head(v) < 0):
                raise Cannot('division by something that may be zero')
            out = self.constant(Fraction(1))
            for _ in range(abs(n)):
                out = out * v
            return out if n >= 0 else self.constant(Fraction(1)) / out
        v = self.at(base, env, bound)
        y = self.constant(fixed) if fixed is not None else self.at(exponent, env, bound)
        # e^y and c^y for a positive constant c have no edge to watch
        if self.series:
            return (self.log(v) * y).exp()
        if not any(n in bound for n in used_names(base)):
            return (self.log(v) * y).exp()
        h = v.real
        if fixed is not None and fixed > 0 and not self.analytic and v.imag == 0 and h.contains(0):
            top = (h.abs_upper().log() * ball(fixed)).exp()
            return flint.acb(flint.arb(0).union(top))
        return (self.log(v) * y).exp()

    def log(self, v):
        if not self.positive(v):
            return self.nothing()
        return v.log() if self.series else v.log(analytic=self.analytic)

    def root(self, v):
        if not self.positive(v, closed=True):
            return self.nothing()
        if self.series:
            return v.sqrt()
        if not self.analytic and v.imag == 0 and v.real.contains(0):
            return flint.acb(flint.arb(0).union(v.real.abs_upper().sqrt()))
        return v.sqrt(analytic=self.analytic)

    def side(self, v):
        """+1, -1 where v certainly has that sign, else None."""
        h = self.head(v)
        return 1 if h > 0 else -1 if h < 0 else None

    def truth(self, e, env, bound):
        """True, False or None (undecided on this ball) of a condition on the variable."""
        if not any(n in bound for n in used_names(e)):
            return self.ev.ev(e, env)
        if e[0] == 'not':
            return negate(self.truth(e[1], env, bound))
        if e[0] == 'and':
            return conjunction([self.truth(x, env, bound) for x in e[1:]])
        if e[0] == 'or':
            return negate(conjunction([negate(self.truth(x, env, bound)) for x in e[1:]]))
        if e[0] == 'cmp' and set(e[1]) <= {'<', '<=', '>', '>='}:
            vals = [self.at(x, env, bound) for x in e[2]]
            out = []
            for op, a, b in zip(e[1], vals, vals[1:]):
                s = self.side(a - b)
                out.append(None if s is None else (s < 0) == (op[0] == '<'))
            return conjunction(out)
        raise Cannot('a condition on the variable that is not re-checked')

    def call(self, name, args, env, bound):
        if name in self.ev.defs:
            params, body = self.ev.defs[name]
            if len(params) != len(args):
                raise Cannot('wrong number of arguments for %s' % name)
            self.ev.depth += 1
            if self.ev.depth > 60:
                raise Cannot('nested too deeply')
            inner_env, inner_bound = {}, {}
            for p, a in zip(params, args):
                if any(n in bound for n in used_names(a)):
                    inner_bound[p] = self.at(a, env, bound)
                else:
                    inner_env[p] = self.ev.ev(a, env)
            out = self.at(body, inner_env, inner_bound)
            self.ev.depth -= 1
            return out
        if name == 'cases' and len(args) % 2:
            for k in range(0, len(args) - 1, 2):
                c = self.truth(args[k], env, bound)
                if c is True:
                    return self.at(args[k + 1], env, bound)
                if c is None:
                    if self.series or self.analytic:
                        return self.nothing()
                    rest = self.call('cases', args[k + 2:], env, bound)
                    return self.at(args[k + 1], env, bound).union(rest)
            return self.at(args[-1], env, bound)
        vals = [self.at(a, env, bound) for a in args]
        if name in ('max', 'min') and len(vals) >= 2:
            out = vals[0]
            for v in vals[1:]:
                if not self.series:
                    out = getattr(out, 'real_' + name)(v, analytic=self.analytic)
                    continue
                s = self.side(out - v)
                if s is None:
                    return self.nothing()
                out = out if (s > 0) == (name == 'max') else v
            return out
        if len(vals) != 1:
            raise Cannot('%s of the variable is not re-checked' % name)
        v = vals[0]
        if name in ('exp', 'sin', 'cos', 'tan'):
            return getattr(v, name)()
        if name in ('ln', 'log'):
            return self.log(v)
        if name == 'sqrt':
            return self.root(v)
        if name == 'abs':
            if not self.series:
                return v.real_abs(analytic=self.analytic)
            s = self.side(v)
            return self.nothing() if s is None else v if s > 0 else -v
        if name in ('floor', 'ceil'):
            if not self.series:
                return getattr(v, 'real_' + name)(analytic=self.analytic)
            h = self.head(v)
            w = h.floor() if name == 'floor' else h.ceil()
            if w.unique_fmpz() is None or h.overlaps(w):
                return self.nothing()
            return self.constant(Fraction(int(w.unique_fmpz())))
        if name == 'atan':
            if not self.series and self.analytic and not v.imag.abs_upper() < 1:
                return self.nothing()
            return v.atan()
        if name in ('asin', 'acos'):
            h = self.head(v)
            if self.series:
                if not abs(h) < 1:
                    return self.nothing()
            elif self.analytic and not h.abs_upper() < 1 or v.imag == 0 and (h > 1 or h < -1):
                return self.nothing()
            return getattr(v, name)()
        raise Cannot('%s of the variable is not re-checked' % name)


def variable(args):
    if len(args) < 2 or args[1][0] != 'name':
        raise Cannot('a variable name was expected')
    return args[1][1]


def integral(ev, args, env):
    """The integral over a finite interval by Arb's own rigorous integrator. Where the function is unbounded or
    undefined Arb returns no finite ball, and nothing is claimed."""
    x = variable(args)
    if len(args) != 4 or flint is None:
        raise Cannot('integral is not re-checked in this form')
    lo, hi = (flint.acb(ball(ev.ev(a, env))) for a in args[2:])
    curve, inner, fault = Curve(ev, False), {k: v for k, v in env.items() if k != x}, []

    def f(z, analytic):
        curve.analytic = analytic
        try:
            return curve.at(args[0], inner, {x: z})
        except Exception as ex:  # carried out of Arb's callback
            fault.append(ex)
            return flint.acb(flint.arb('nan'))

    def guarded(z, analytic):
        return flint.acb(flint.arb('nan')) if fault else f(z, analytic)

    goal = flint.arb(2) ** -110
    out = flint.acb.integral(guarded, lo, hi, rel_tol=goal, abs_tol=goal, eval_limit=20000)
    if fault:
        raise fault[0]
    if not (out.real.is_finite() and out.imag.is_finite() and out.imag.contains(0) and out.real.rad() < flint.arb(10) ** -25 * (1 + abs(out.real.mid()))):
        raise Cannot('the integral has no sharp enclosure (a singular point?)')
    return out.real


def derivative(ev, args, env):
    """The derivative at a point from the Taylor series of the function there."""
    x = variable(args)
    if len(args) not in (3, 4) or flint is None:
        raise Cannot('deriv is not re-checked in this form')
    p = ball(ev.ev(args[2], env))
    n = small(ev.ev(args[3], env), 8) if len(args) == 4 else 1
    old = flint.ctx.cap
    flint.ctx.cap = n + 1
    try:
        curve = Curve(ev, True)
        out = curve.at(args[0], {k: v for k, v in env.items() if k != x}, {x: flint.arb_series([p, 1])})
        c = out.coeffs()
    finally:
        flint.ctx.cap = old
    return finite((c[n] if n < len(c) else flint.arb(0)) * math.factorial(n))


# ---------------------------------------------------------------- real roots of a rational polynomial

def polynomial(ev, e, x, env, inner):
    """e as an exact polynomial (flint.fmpq_poly) in x. `inner` holds the polynomials bound to parameters."""
    ev.steps += 1
    if not ev.steps & 255 and time.time() > ev.deadline:
        raise Cannot('the final check ran out of time')
    if not any(n == x or n in inner for n in used_names(e)):
        v = ev.ev(e, env)
        if not isinstance(v, Fraction):
            raise Cannot('a polynomial with rational coefficients was expected')
        return flint.fmpq_poly([flint.fmpq(v.numerator, v.denominator)])
    again = lambda f: polynomial(ev, f, x, env, inner)
    if e[0] == 'name':
        return inner[e[1]] if e[1] in inner else flint.fmpq_poly([0, 1])
    if e[0] == 'neg':
        return -again(e[1])
    if e[0] == 'bin':
        op = e[1]
        if op == '^':
            n = small(ev.ev(e[3], env), 60)
            base = again(e[2])
            if base.degree() * n > 200:
                raise Cannot('degree too high')
            return base ** n
        a, b = again(e[2]), again(e[3])
        if op == '+':
            return a + b
        if op == '-':
            return a - b
        if op == '*' and a.degree() + b.degree() <= 200:
            return a * b
        if op == '/' and b.degree() == 0:
            return a * flint.fmpq_poly([1 / b.coeffs()[0]])
    if e[0] == 'call' and e[1] in ev.defs:
        params, body = ev.defs[e[1]]
        if len(params) == len(e[2]):
            ev.depth += 1
            if ev.depth > 60:
                raise Cannot('nested too deeply')
            values = {p: polynomial(ev, a, x, env, inner) for p, a in zip(params, e[2])}
            out = polynomial(ev, body, None, {}, values)
            ev.depth -= 1
            return out
    raise Cannot('only a polynomial with rational coefficients is re-checked')


def fraction(v):
    return Fraction(int(v.p), int(v.q))


def roots(ev, args, env):
    """Every real root, once each, in increasing order: FLINT factors the polynomial and isolates each root."""
    x = variable(args)
    if len(args) not in (2, 4) or flint is None:
        raise Cannot('roots is not re-checked in this form')
    p = polynomial(ev, args[0], x, {k: v for k, v in env.items() if k != x}, {})
    if p.degree() < 0:
        raise Cannot('every number is a root')
    out = []
    for factor, _ in p.numer().factor()[1] if p.degree() else []:
        if factor.degree() == 1:
            c0, c1 = (int(c) for c in factor.coeffs())
            out.append(Fraction(-c0, c1))
            continue
        for z, _ in factor.complex_roots():
            if z.imag == 0:
                out.append(finite(z.real))
            elif z.imag.contains(0):
                raise Cannot('a root could not be told from a real one')
    out.sort(key=lambda r: float(ball(r).mid()))
    if any(not ball(a) < ball(b) for a, b in zip(out, out[1:])):
        raise Cannot('two roots could not be told apart')
    if len(args) == 4:
        lo, hi = ev.ev(args[2], env), ev.ev(args[3], env)
        inside = [conjunction([compare('<=', lo, r), compare('<=', r, hi)]) for r in out]
        if None in inside:
            raise Cannot('a root at the end of the range could not be decided')
        out = [r for r, keep in zip(out, inside) if keep]
    return out


BINDERS = {'integral': integral, 'deriv': derivative, 'roots': roots}


# ---------------------------------------------------------------- differential equations: validated integration

ODE_ORDER = 24  # terms of each Taylor step
ODE_STEP = Fraction(1, 16)  # the longest step
ODE_STEPS = 3000


def ode_coefficients(ev, spec, x, state, n):
    """Taylor coefficients 0..n in s of the solution with y(x + s), y'(x + s) = state at s = 0, for every x and
    state in the given balls: each round of Picard's iteration on the truncated series fixes one more."""
    names = [spec.name, spec.name + "'"][:spec.order]
    series = [[v] for v in state]
    old = flint.ctx.cap
    try:
        for k in range(n):
            flint.ctx.cap = k + 1
            bound = {spec.var: flint.arb_series([x, 1])}
            bound.update({name: flint.arb_series(c) for name, c in zip(names, series)})
            f = Curve(ev, True).at(spec.rhs, {}, bound).coeffs()
            f = list(f) + [flint.arb(0)] * (k + 1 - len(f))
            if not all(c.is_finite() for c in f[:k + 1]):
                raise Cannot('the right side has no finite value there')
            slopes = ([series[1]] if spec.order == 2 else []) + [f]
            series = [[v] + [slope[j] / (j + 1) for j in range(k + 1)] for v, slope in zip(state, slopes)]
    finally:
        flint.ctx.cap = old
    return series


def ode_box(ev, spec, x, h, state):
    """A box that the solution through `state` at x provably stays in from x to x + h (Picard), or None."""
    span = x.union(x + h)
    reach = flint.arb(0).union(h)

    def image(box):
        return [v + reach * s[1] for v, s in zip(state, ode_coefficients(ev, spec, span, box, 1))]

    box = state
    for _ in range(8):
        new = image(box)
        if all(b.contains(v) for b, v in zip(box, new)):
            return span, box
        wide = [b.union(v) for b, v in zip(box, new)]
        box = [w + flint.arb(0, w.rad() / 8 + flint.arb(10) ** -20) for w in wide]
    return None


def ode_value(ev, name, t):
    """An enclosure of y(t) from the initial values: steps of a Taylor method whose remainder is taken over a box
    that the solution cannot leave. Where no such box is found (a singular point, a blow-up, a corner of the right
    side, no uniqueness) nothing is claimed."""
    spec = ev.odes[name]
    if flint is None:
        raise Cannot('python-flint is not installed')
    if spec.order not in (1, 2) or len(spec.inits) != spec.order:
        raise Cannot('this differential equation is not re-checked')
    start = ev.ev(spec.x0, {})
    state = [ev.ev(v, {}) for v in spec.inits]
    if isinstance(t, Fraction) and t == start:
        return state[0]
    if (name, str(t)) in ev.seen_ode:
        return ev.seen_ode[name, str(t)]
    x, end = ball(start), ball(t)
    state = [ball(v) for v in state]
    sign = 1 if end > x else -1 if end < x else 0
    if not sign:
        raise Cannot('the point cannot be told apart from the initial point')
    longest, small_enough = sign * ball(ODE_STEP), flint.arb(10) ** -36
    h = longest
    for _ in range(ODE_STEPS):
        if time.time() > ev.deadline:
            raise Cannot('the final check ran out of time')
        rest = end - x
        last = not (rest - h) * sign > 0
        step = rest if last else h
        try:
            found = ode_box(ev, spec, x, step, state)
            if found:
                tail = ode_coefficients(ev, spec, found[0], found[1], ODE_ORDER)
                remainder = [c[ODE_ORDER] * step ** ODE_ORDER for c in tail]
                if not all(abs(r) < small_enough * (1 + abs(v)) for r, v in zip(remainder, state)):
                    found = None
        except (Cannot, ZeroDivisionError, ValueError, OverflowError):
            found = None
        if not found:
            h = step / 2
            if abs(h) < flint.arb(10) ** -6:
                raise Cannot('the solution could not be followed (a singular point, a blow-up or a corner?)')
            continue
        head = ode_coefficients(ev, spec, x, state, ODE_ORDER - 1)
        state = [finite(r + sum((c[k] * step ** k for k in range(ODE_ORDER)), flint.arb(0))) for c, r in zip(head, remainder)]
        if last:
            ev.seen_ode[name, str(t)] = state[0]
            return state[0]
        x = x + step
        h = longest if abs(h * 2) > abs(longest) else h * 2
    raise Cannot('too many steps to follow the solution')


# ---------------------------------------------------------------- small exact functions

def natural_log(x, base=None):
    log = real_fn('log', zero_at=None, positive=True)
    one = Fraction(1)
    v = Fraction(0) if x == one else log(x)
    if base is None:
        return v
    if base == one:
        _no()
    return finite(ball(v) / ball(log(base)))


def is_prime(n):
    n = integer(n)
    if not abs(n) < 10 ** 12:
        _no()
    return n > 1 and all(n % p for p in range(2, math.isqrt(n) + 1))


def valuation(n, p):
    n, p = integer(n), integer(p)
    if not n or p < 2:
        _no()
    k = 0
    while n % p == 0:
        n, k = n // p, k + 1
    return Fraction(k)


def position(p, w):
    for k, x in enumerate(as_list(p)):
        if equal(x, w) is True:
            return Fraction(k)
    _no()


def mean(xs):
    if not as_list(xs):
        _no()
    return arith('/', total(xs), Fraction(len(xs)))


def variance(xs):
    m = mean(xs)
    return mean([power(arith('-', v, m), Fraction(2)) for v in xs])


def rank(a):
    if not (is_matrix(a) and all(isinstance(x, Fraction) for r in a for x in r) and flint is not None):
        raise Cannot('a matrix of rationals was expected')
    return Fraction(flint.fmpq_mat([[flint.fmpq(x.numerator, x.denominator) for x in r] for r in a]).rank())


def require(condition, value):
    if condition is not True:
        raise Cannot('a required condition is false or undecided')
    return value


BUILTINS_MORE = {
    'ln': natural_log, 'log': natural_log,
    'cot': lambda x: arith('/', ball(x).cos(), ball(x).sin()),
    'sec': lambda x: arith('/', Fraction(1), real_fn('cos')(x)),
    'csc': lambda x: arith('/', Fraction(1), ball(x).sin()),
    'cosec': lambda x: arith('/', Fraction(1), ball(x).sin()),
    'num': lambda x: Fraction(rational(x).numerator), 'den': lambda x: Fraction(rational(x).denominator),
    'concat': lambda *ls: [x for one in ls for x in as_list(one)],
    'pairs': lambda a, b: bounded(([x, y] for x in as_list(a) for y in as_list(b)), len(as_list(a)) * len(as_list(b))),
    'isprime': is_prime, 'vp': valuation, 'pos': position, 'mean': mean, 'variance': variance, 'rank': rank,
    'require': require,
}


BUILTINS = {
    'inv': inverse, 'linsolve': linsolve,
    'sqrt': root, 'exp': real_fn('exp', zero_at=None), 'sin': real_fn('sin', 0), 'cos': real_fn('cos'), 'tan': real_fn('tan', 0),
    'asin': real_fn('asin', 0), 'acos': real_fn('acos'), 'atan': real_fn('atan', 0),
    'abs': lambda x: root(dot(x, x)) if isinstance(x, list) else abs(x) if isnum(x) else _no(),
    'floor': lambda x: Fraction(math.floor(rational(x))), 'ceil': lambda x: Fraction(math.ceil(rational(x))),
    'gcd': lambda *x: Fraction(math.gcd(*map(integer, spread(x)))), 'lcm': lambda *x: Fraction(math.lcm(*map(integer, spread(x)))),
    'C': choose, 'P': lambda n, k: choose(n, k) * math.factorial(small(k)) if integer(k) >= 0 else Fraction(0),
    'fact': lambda n: Fraction(math.factorial(small(n))), 'factorial': lambda n: Fraction(math.factorial(small(n))),
    'mod': lambda a, m: Fraction(integer(a) % integer(m)) if integer(m) > 0 else _no(),
    'len': lambda x: Fraction(len(as_list(x))), 'set': lambda x: distinct(as_list(x)),
    'sum': lambda x: total(as_list(x)), 'sumlist': lambda x: total(as_list(x)),
    'max': lambda *x: extreme(spread(x), 'max'), 'min': lambda *x: extreme(spread(x), 'min'),
    'subsets': subsets, 'permutations': permutations, 'tuples': tuples,
    'dot': dot, 'norm': lambda u: root(dot(u, u)),
    # This checker only represents real scalars. Keep checking real projections.
    'proj': lambda b, a: arith('*', arith('/', dot(a, b), dot(a, a)), a),
    'cross': lambda u, v: [arith('-', arith('*', u[i], v[j]), arith('*', u[j], v[i])) for i, j in ((1, 2), (2, 0), (0, 1))]
    if len(as_list(u)) == len(as_list(v)) == 3 else _no(),
    'det': det, 'adj': lambda a: adj(a) if is_matrix(a) and len(a) == len(a[0]) <= 6 else _no(),
    'transpose': lambda a: [list(r) for r in zip(*a)] if is_matrix(a) else _no(),
    'trace': lambda a: total(a[i][i] for i in range(len(a))) if is_matrix(a) and len(a) == len(a[0]) else _no(),
    'identity': lambda n: identity(small(n, 8)),
}


def _no():
    raise Cannot('arguments outside what is re-checked')


class Eval:
    def __init__(self, defs, lets, deadline):
        self.defs, self.lets, self.deadline = defs, lets, deadline
        self.seen, self.depth, self.steps = {}, 0, 0
        self.odes, self.seen_ode = {}, {}

    def ev(self, e, env):
        self.steps += 1
        if not self.steps & 1023 and time.time() > self.deadline:
            raise Cannot('the final check ran out of time')
        self.depth += 1
        if self.depth > 300:
            raise Cannot('nested too deeply')
        try:
            return getattr(self, '_' + e[0], self._unknown)(e, env)
        finally:
            self.depth -= 1

    def _unknown(self, e, env):
        raise Cannot('expression kind %r is not re-checked' % e[0])

    def _num(self, e, env):
        return e[1]

    def _name(self, e, env):
        n = e[1]
        if n in env:
            return env[n]
        if n in self.lets:
            if n not in self.seen:
                self.seen[n] = self.ev(self.lets[n], {})
            return self.seen[n]
        if n in ('pi', 'e'):
            return ball(Fraction(1)).exp() if n == 'e' else finite(flint.arb.pi())
        if n in ('true', 'false'):
            return n == 'true'
        raise Cannot('name %r is not re-checked' % n)

    def _neg(self, e, env):
        return arith('*', Fraction(-1), self.ev(e[1], env))

    def _bin(self, e, env):
        return arith(e[1], self.ev(e[2], env), self.ev(e[3], env))

    def _list(self, e, env):
        return [self.ev(x, env) for x in e[1]]

    def _range(self, e, env):
        a, b = integer(self.ev(e[1], env)), integer(self.ev(e[2], env))
        if b - a >= MAX_ITEMS:
            raise Cannot('range too long')
        return [Fraction(k) for k in range(a, b + 1)]

    def _index(self, e, env):
        a, i = as_list(self.ev(e[1], env)), integer(self.ev(e[2], env))
        if not 0 <= i < len(a):
            raise Cannot('index out of range')
        return a[i]

    def _cmp(self, e, env):
        vals = [self.ev(x, env) for x in e[2]]
        return conjunction([compare(op, a, b) for op, a, b in zip(e[1], vals, vals[1:])])

    def _not(self, e, env):
        return negate(self.ev(e[1], env))

    def _and(self, e, env):
        return conjunction([self.ev(x, env) for x in e[1:]])

    def _or(self, e, env):
        return negate(conjunction([negate(self.ev(x, env)) for x in e[1:]]))

    def _call(self, e, env):
        name, args = e[1], e[2]
        if name in self.defs:
            params, body = self.defs[name]
            if len(params) != len(args):
                raise Cannot('wrong number of arguments for %s' % name)
            return self.ev(body, {p: self.ev(a, env) for p, a in zip(params, args)})
        if name == 'cases' and len(args) % 2:
            for k in range(0, len(args) - 1, 2):
                c = self.ev(args[k], env)
                if c is None:
                    raise Cannot('a case could not be decided')
                if c is True:
                    return self.ev(args[k + 1], env)
                if c is not False:
                    _no()
            return self.ev(args[-1], env)
        if name in self.odes:
            if len(args) != 1:
                raise Cannot('wrong number of arguments for %s' % name)
            return ode_value(self, name, self.ev(args[0], env))
        fn = BUILTINS.get(name) or BUILTINS_MORE.get(name)
        if fn is None and name not in BINDERS:
            raise Cannot('%s is not re-checked' % name)
        try:
            if name in BINDERS:
                return BINDERS[name](self, args, env)
            return fn(*[self.ev(a, env) for a in args])
        except (TypeError, IndexError, ValueError, ZeroDivisionError, OverflowError) as ex:
            raise Cannot('%s: %s' % (name, ex))

    def _comp(self, e, env):
        _, agg, body, gens, cond = e
        out = []

        def rec(k, env2):
            if k == len(gens):
                if cond is not None:
                    c = self.ev(cond, env2)
                    if c is False:
                        return
                    if c is not True:
                        raise Cannot('a filter condition could not be decided')
                out.append(self.ev(body, env2))
                if len(out) > MAX_ITEMS:
                    raise Cannot('too many cases to enumerate')
                return
            names, it = gens[k]
            for item in as_list(self.ev(it, env2)):
                self.steps += 1
                if not self.steps & 1023 and time.time() > self.deadline:
                    raise Cannot('the final check ran out of time')
                env3 = dict(env2)
                if isinstance(names, list):
                    if not isinstance(item, list) or len(item) != len(names):
                        raise Cannot('cannot unpack')
                    env3.update(zip(names, item))
                else:
                    env3[names] = item
                rec(k + 1, env3)

        rec(0, env)
        if agg == 'list':
            return out
        if agg == 'set':
            return distinct(out)
        if agg == 'sum':
            return total(out)
        if agg == 'prod':
            r = Fraction(1)
            for x in out:
                r = arith('*', r, x)
            return r
        if agg == 'count':
            if any(x is False or x is None for x in out):
                raise Cannot('count of a condition written as the body')
            return Fraction(len(out))
        if agg == 'all':
            return conjunction(out)
        if agg == 'any':
            return negate(conjunction(negate(x) for x in out))
        if agg in ('max', 'min'):
            return extreme(out, agg)
        raise Cannot('aggregate %s' % agg)


# ---------------------------------------------------------------- unknowns: every solution, or Cannot

def domain(ev, spec):
    """('int', lo, hi) or ('real', lo, hi, lo_open, hi_open) with rational or infinite (None) ends."""
    spec = spec.strip()
    if spec == 'R':
        return ('real', None, None, False, False)
    if '..' in spec and spec[0] not in '[(':
        a, b = spec.split('..')
        return ('int', integer(ev.ev(parse_expr(a), {})), integer(ev.ev(parse_expr(b), {})))
    if spec[:1] in ('[', '(') and spec[-1] in '])' and spec.count(',') == 1:
        ends = [None if s.strip() in ('inf', '+inf', '-inf') else rational(ev.ev(parse_expr(s), {})) for s in spec[1:-1].split(',')]
        return ('real', ends[0], ends[1], spec[0] == '(', spec[-1] == ')')
    raise Cannot('domain %s' % spec)


def holds(ev, givens, env):
    r = conjunction(ev.ev(g, env) for g in givens)
    if r is None:
        raise Cannot('a condition could not be decided')
    return r


def differences(a, b):
    if isinstance(a, list) or isinstance(b, list):
        if not (isinstance(a, list) and isinstance(b, list) and len(a) == len(b)):
            raise Cannot('an equation between a list and something else')
        return [d for x, y in zip(a, b) for d in differences(x, y)]
    return [arith('-', a, b)]


def solve_linear(ev, names, givens):
    """The one point that the linear equations allow, [] when they allow none, Cannot otherwise."""
    env = {n: Lin(Fraction(0), {n: Fraction(1)}) for n in names}
    rows = []
    for g in givens:
        if g[0] != 'cmp' or set(g[1]) != {'='}:
            continue
        try:
            vals = [ev.ev(x, env) for x in g[2]]
            new = [d for a, b in zip(vals, vals[1:]) for d in differences(a, b)]
        except NonLinear:
            continue  # it is still checked at the point
        for d in new:
            d = d if isinstance(d, Lin) else Lin(rational(d))
            rows.append([d.coef.get(n, Fraction(0)) for n in names] + [-d.const])
    rank = 0
    for col in range(len(names)):
        pivot = next((r for r in range(rank, len(rows)) if rows[r][col]), None)
        if pivot is None:
            continue
        rows[rank], rows[pivot] = rows[pivot], rows[rank]
        rows[rank] = [x / rows[rank][col] for x in rows[rank]]
        for r in range(len(rows)):
            if r != rank and rows[r][col]:
                rows[r] = [x - rows[r][col] * y for x, y in zip(rows[r], rows[rank])]
        rank += 1
    if any(row[-1] for row in rows[rank:]):
        return []
    if rank < len(names):
        raise Cannot('the solutions are not fixed by linear equations: completeness is not re-checked')
    return [{n: rows[k][-1] for k, n in enumerate(names)}]


def solve(ev, q):
    """Every solution of the givens over the declared domains."""
    doms = [(n, domain(ev, spec)) for n, spec in q.vars]
    ints = [(n, d) for n, d in doms if d[0] == 'int']
    reals = [(n, d) for n, d in doms if d[0] == 'real']
    if ints and reals:
        raise Cannot('mixed integer and real unknowns are not re-checked')
    if ints:
        size = math.prod(max(0, d[2] - d[1] + 1) for _, d in ints)
        if size > MAX_ITEMS // 4:
            raise Cannot('too many integer cases')
        out = []
        for point in itertools.product(*[range(d[1], d[2] + 1) for _, d in ints]):
            env = {n: Fraction(v) for (n, _), v in zip(ints, point)}
            if holds(ev, q.givens, env):
                out.append(env)
        return out
    out = []
    for env in solve_linear(ev, [n for n, _ in reals], q.givens):
        inside = all((lo is None or (env[n] > lo if lo_open else env[n] >= lo)) and
                     (hi is None or (env[n] < hi if hi_open else env[n] <= hi)) for n, (_, lo, hi, lo_open, hi_open) in reals)
        if inside and holds(ev, q.givens, env):
            out.append(env)
    return out


def one_value(vals):
    """The value of a `find value`: ('refuted', why) is raised as Refuted; Cannot when it cannot be told."""
    if not vals:
        raise Refuted('the conditions have no solution')
    for v in vals[1:]:
        r = equal(vals[0], v)
        if r is False:
            raise Refuted('the conditions give several values')
        if r is None:
            raise Cannot('cannot tell whether the value is the same at every solution')
    return vals[0]


class Refuted(Exception):
    pass


def bound_holds(ev, kind, v):
    """One `expect`: True / False / None."""
    if not isnum(v):
        raise Cannot('expect needs one real number')
    between = lambda lo, hi, lo_open=False, hi_open=False: conjunction(
        [True if lo is None else compare('<' if lo_open else '<=', lo, v),
         True if hi is None else compare('<' if hi_open else '<=', v, hi)])
    whole = lambda: v.denominator == 1 if isinstance(v, Fraction) else None
    if kind == 'integer':
        return whole()
    if kind == 'nonzero':
        return negate(equal(v, Fraction(0)))
    if kind == 'probability':
        return between(Fraction(0), Fraction(1))
    if kind in ('positive', 'negative'):
        return between(Fraction(0), None, True) if kind == 'positive' else between(None, Fraction(0), False, True)
    if kind == 'nonnegative':
        return between(Fraction(0), None)
    _, lo, hi, lo_open, hi_open, integral = kind
    r = between(ev.ev(lo, {}), ev.ev(hi, {}), lo_open, hi_open)
    return conjunction([r, whole()]) if integral else r


# ---------------------------------------------------------------- one reading

def recompute(q, shared, lib, deadline):
    """('value', v, option or None) or ('refuted', why) for one reading; Cannot when not decidable here."""
    defs, lets = dict(lib[0]), dict(lib[1])
    if shared is not None:
        defs.update(shared.defs)
        lets.update(shared.lets)
    defs.update(q.defs)
    lets.update(q.lets)
    if getattr(q, 'broken', None):
        raise Cannot('the question has a syntax fault')
    if q.derived or shared is not None and shared.derived:
        raise Cannot('a hand-derived constant is not re-checked')
    ev = Eval(defs, lets, deadline)
    ev.odes = {**(shared.odes if shared is not None else {}), **q.odes}
    try:
        env, sols = {}, None
        if any(kind in ('forall', 'exists') for _, kind, _ in q.finds):
            raise Cannot('claims are not re-checked yet')
        setmode = any(kind == 'set' for _, kind, _ in q.finds)
        if setmode:  # solved again by SymPy and compared with the printed set (quod/setcheck.py)
            from . import setcheck
            if len(q.finds) != 1 or q.finds[0][2] is None or q.finds[0][2][0] != 'name' or not q.vars \
                    or q.finds[0][2][1] != q.vars[0][0]:
                raise Cannot('a solution set beside other finds is not re-checked')
            try:
                env[q.finds[0][0]] = setcheck.Exact(q.vars[0][0], setcheck.solve(q, ev, parse_expr))
            except setcheck.Unchecked as ex:
                raise Cannot('the solution set is not re-checked: %s' % ex)
        elif q.vars:
            sols = solve(ev, q)
            if not sols and q.givens:
                asked = [q.pick, *(q.options or [])] if q.pick is not None else q.answer
                if set(used_names(asked)).isdisjoint(n for n, _, _ in q.finds):
                    raise Cannot('empty solution set cannot confirm an unrelated answer')
        elif q.givens:
            raise Cannot('conditions without unknowns are not re-checked')
        for name, kind, body in q.finds:
            if kind == 'set':
                continue
            if sols is None:
                raise Cannot('find without unknowns')
            if kind == 'count':
                env[name] = Fraction(len(sols))
                continue
            vals = [ev.ev(body, {**env, **s}) for s in sols]
            if kind == 'value':
                env[name] = one_value(vals)
            elif kind == 'solutions':
                env[name] = vals
            elif not vals:
                raise Refuted('no feasible point')
            else:
                env[name] = extreme(vals, 'max' if kind in ('max', 'sup') else 'min')
        found = answer_of(ev, q, env)
        undecided_checks = []
        for src, ast in q.checks:
            try:
                for s in sols if sols else [{}]:
                    r = ev.ev(ast, {**env, **s, 'ANS': found[0]})
                    if r is False:
                        raise Refuted('check fails: %s' % src)
                    if r is not True:
                        undecided_checks.append(src)
            except Cannot:
                undecided_checks.append(src)
        for src, kind, target in q.expects:
            try:
                v = found[0] if target is None else ev.ev(target, {**env, 'ANS': found[0]})
                r = bound_holds(ev, kind, v)
            except Cannot:
                r = None
            if r is False:
                raise Refuted('expected %s' % src)
            if r is None:
                undecided_checks.append(src)
        return ('value', found[0], found[1], undecided_checks)
    except Refuted as ex:
        return ('refuted', str(ex))


def answer_of(ev, q, env):
    if q.pick is not None:
        if not q.options:
            raise Cannot('pick without options')
        vals = [ev.ev(o, env) for o in q.options]
        verdicts = [ev.ev(q.pick, {**env, 'OPT': v}) for v in vals]
        trues = [k for k, v in enumerate(verdicts) if v is True]
        if any(v not in (True, False) for v in verdicts) or len(trues) > 1:
            raise Cannot('pick does not single out one option here')
        if not trues:
            raise Refuted('no option satisfies the condition')
        return vals[trues[0]], trues[0] + 1
    if q.answer is None:
        raise Cannot('no answer line')
    ans = ev.ev(q.answer, env)
    if ans is None:
        raise Cannot('the truth of the answer could not be decided')
    if q.options:
        verdicts = [equal(ans, ev.ev(o, env)) for o in q.options]
        cands = [k for k, v in enumerate(verdicts) if v is not False]
        if not cands:
            raise Refuted('value matches no option')
        if len(cands) > 1 or verdicts[cands[0]] is None and not tight(ans):
            raise Cannot('the value does not single out one option here')
        return ans, cands[0] + 1
    if q.integer:
        if isinstance(ans, Fraction):
            if ans.denominator != 1:
                raise Refuted('value is not an integer')
            return ans, None
        low, high = ball(ans).floor(), ball(ans).ceil()
        if low < high and not ball(ans).overlaps(low) and not ball(ans).overlaps(high):
            raise Refuted('value is not an integer')
        if not tight(ans) or ball(ans).unique_fmpz() is None:
            raise Cannot('the integer is not fixed by the enclosure')
        return Fraction(int(ball(ans).unique_fmpz())), None
    return ans, None


def tight(v):
    if isinstance(v, list):
        return all(map(tight, v))
    if isinstance(v, (bool, Fraction)):
        return True
    return bool(ball(v).rad() < flint.arb(10) ** -30 * (1 + abs(ball(v).mid())))


# ---------------------------------------------------------------- the engine's record

ENCLOSURE = re.compile(r'^(\S+) \(\+/- (\S+)\)$')


def split_list(s):
    out, depth, cur = [], 0, ''
    for ch in s:
        depth += (ch in '([') - (ch in ')]')
        if ch == ',' and not depth:
            out.append(cur.strip())
            cur = ''
        else:
            cur += ch
    return out + [cur.strip()] if s.strip() else []


def agrees(v, text):
    """Is the engine's printed answer this value? True / False; Cannot if the text cannot be read."""
    if type(v).__name__ == 'Exact' and hasattr(v, 'agrees'):  # a solution set (quod/setcheck.py)
        from . import setcheck
        try:
            return v.agrees(text)
        except setcheck.Unchecked as ex:
            raise Cannot(str(ex))
    try:
        if isinstance(v, bool):
            return text == str(v).lower()
        if isinstance(v, list):
            if not (text.startswith('[') and text.endswith(']')):
                return False
            parts = split_list(text[1:-1])
            return len(parts) == len(v) and all(agrees(x, p) for x, p in zip(v, parts))
        m = ENCLOSURE.match(text)
        if m:
            mid, err = Fraction(m.group(1)), Fraction(m.group(2))
            slack = err * Fraction(11, 10) + abs(mid) / 10 ** 11
            return bool(ball(v).overlaps(flint.arb(ball(mid), ball(slack))))
        claimed = Fraction(text)
        if isinstance(v, Fraction):
            return v == claimed
        if not ball(v).overlaps(ball(claimed)):
            return False
        if tight(v):
            return True
        raise Cannot('the value here is not sharp enough')
    except ValueError:
        raise Cannot('the answer %r is in a form that is not re-checked' % text)


def judge(q, shared, lib, record, deadline, choices=None):
    """('confirmed' | 'unchecked' | 'contradicted', why) for one engine result."""
    answered = record.get('status') == 'ANSWERED'
    try:
        # A 200-bit overlap cannot disprove a separation found with
        # higher precision. Recompute independently in Arb at that scale.
        bits = record.get('refined_bits')
        if flint and q.options and isinstance(bits, int) and bits > PREC:
            with flint.ctx.workprec(min(65536, bits + 64)):
                got = recompute(q, shared, lib, deadline)
        else:
            got = recompute(q, shared, lib, deadline)
        if got[0] == 'refuted':
            return ('contradicted', got[1]) if answered else ('confirmed', got[1])
        value, option, open_checks = got[1:]
        if not answered:
            if open_checks:
                return 'unchecked', 'could not decide: %s' % open_checks[0]
            return 'contradicted', 'the check finds the value %s where the engine refuted the reading' % (option or 'it computed')
        if option is not None:
            same = record.get('answer') == str(option)
            if choices is not None:
                choices.append(value)
        else:
            same = agrees(value, record.get('answer'))
        return ('confirmed', '') if same else ('contradicted', 'the check finds another answer than %s' % record.get('answer'))
    except Cannot as ex:
        return 'unchecked', str(ex)
    except Exception as ex:  # a fault of the checker proves nothing either way
        return 'unchecked', 'checker fault: %s: %s' % (type(ex).__name__, ex)


# ---------------------------------------------------------------- applying the verdicts

def refuse(res, why):
    res.pop('refuted', None)
    res.update(status='INCONCLUSIVE', option=None, answer=None, detail='final check: %s' % why, final='refused')


def engine_view(row):
    """What the engine itself said, for tests of the engine (a refusal that only lacked a re-check keeps it)."""
    return dict(row, **row.get('engine', {}))


def engine_only(res, why):
    """The engine's level stands, but this checker could not repeat the work."""
    res.update(confirmed='engine-only', final='not re-checked: %s' % why)


def independent(res):
    res.update(confirmed='independent', final='confirmed')


ELIMINATION = ('chosen by elimination: the other options are proved wrong, this one is not proved; '
               'assumes exactly one option is right')


def label(res):
    """The level as a person should read it; None where nothing is claimed."""
    base = _label(res)
    if base and res.get('status') == 'ANSWERED':
        if res.get('elimination'):
            base = '%s; %s' % (base, ELIMINATION)
        if res.get('conventions'):
            base = '%s; %s' % (base, depends(res))
    return base


def depends(res):
    return 'depends on convention %s' % ', '.join(res['conventions'])


def _label(res):
    if marked(res):
        return '%s (%s)' % (res['level'], display_mark(res))
    if res.get('confirmed') == 'independent':
        if res.get('level') == 'TESTED':  # a repeated sample is still a sample
            return 'TESTED (not proved; the sampled check was repeated independently)'
        return '%s (independently confirmed)' % res['level']
    if res.get('confirmed') == 'engine-only':
        proof = 'not proved;' if res['level'] == 'TESTED' else 'engine proof,'
        return '%s (%s not independently confirmed: %s)' % (res['level'], proof, re.sub(r' (is|are) not re-checked$', '', res['final'].partition('not re-checked: ')[2]))
    return None


def trust(res):
    """One of four plain answers to "how far can I trust this?", kept apart so that TESTED never reads as proved."""
    if res.get('status') != 'ANSWERED' and not res.get('refuted'):
        return 'abstained'
    if res.get('level') == 'TESTED':
        return 'sampled, not proved'
    if res.get('elimination') and res.get('status') == 'ANSWERED':
        return ELIMINATION
    if res.get('confirmed') == 'independent' or marked(res):
        return 'proved, independently confirmed'
    return 'proved by the engine only'


def claims_something(r):
    return r.get('status') == 'ANSWERED' or bool(r.get('refuted'))


def check(q, shared, res, variant, stdlib):
    """Confirm, downgrade or refuse the engine's result `res`, in place."""
    deadline = time.time() + SECONDS
    lib = (stdlib.defs, stdlib.lets)
    old = flint.ctx.prec if flint else None
    if flint:
        flint.ctx.prec = PREC
    try:
        if not res.get('readings'):
            if not claims_something(res):
                return
            verdict, why = judge(q, shared, lib, res, deadline)
            if verdict == 'confirmed':
                independent(res)
            elif verdict == 'contradicted':
                refuse(res, why)
            else:
                engine_only(res, why)
            return
        check_readings(q, shared, lib, res, variant, deadline)
    finally:
        if flint:
            flint.ctx.prec = old


def check_readings(q, shared, lib, res, variant, deadline):
    runs, contradicted, unchecked = res['readings'], [], []
    choices = []
    if [r.get('reading') for r in runs] != list(q.readings):
        return refuse(res, 'not every reading was run')
    for r in runs:
        if not claims_something(r):
            continue
        verdict, why = judge(variant(q, r['reading']), shared, lib, r, deadline, choices)
        r['final'] = verdict
        r['confirmed'] = 'independent' if verdict == 'confirmed' else 'engine-only'
        if verdict == 'contradicted':
            contradicted.append('reading %s: %s' % (r['reading'], why))
        elif verdict == 'unchecked':
            engine_only(r, why)
            unchecked.append('reading %s: %s' % (r['reading'], why))
    if res.get('status') != 'ANSWERED':
        if contradicted:
            res['level'] = 'TESTED'  # the two disagree: nothing here is proved
        if unchecked or contradicted:
            engine_only(res, (contradicted + unchecked)[0])
        return
    if contradicted:
        return refuse(res, contradicted[0])
    # the choice between the readings, made again from the checked results
    answered = [r for r in runs if r['status'] == 'ANSWERED']
    same = len(answered) == len(runs) and len({r['answer'] for r in runs}) == 1
    if same and any(r.get('option') is not None for r in runs):
        try:
            same = len(choices) == len(runs) and all(equal(v, choices[0]) is True for v in choices[1:])
        except Cannot:
            same = False
    alone = len(answered) == 1 and all(r['status'] == 'ANSWERED' or r.get('refuted') and r['level'] != 'TESTED' and r['confirmed'] == 'independent' for r in runs)
    if not (same or alone) or res.get('answer') != answered[0]['answer']:
        if unchecked and not contradicted:
            # nothing is shown wrong, only unconfirmed: keep what the engine said beside the refusal
            res['engine'] = {k: res.get(k) for k in ('status', 'option', 'answer', 'level')}
            res['level'] = 'TESTED'
            return refuse(res, 'a refutation could not be re-checked: %s' % unchecked[0])
        return refuse(res, 'the readings do not settle it')
    if unchecked:
        engine_only(res, unchecked[0])
    else:
        independent(res)
