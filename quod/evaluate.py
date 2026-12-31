"""Quod evaluator: exact mode (rationals) and rigorous interval mode.

Exact mode raises Inexact when an operation leaves Q (or Q(i)); the caller then
re-evaluates in interval mode. Numerical methods that are not rigorous
(limits, infinite sums, ODEs, rational identification) mark the result TESTED.
"""
import math
import heapq
import time
import itertools
from fractions import Fraction
from . import interval as iv
from .interval import I, EmptyDomain
from . import linalg
from . import symdiff


class Inexact(Exception):
    pass


class Inconclusive(Exception):
    pass


INT_TOL = 1e-9  # the default is exactly the old constant, so decided answers take the same path
INT_DONE = [0]  # integrals finished by integrate, counted for the refining loop
# relative width at which integrate stops; program.compute lowers it for an undecided comparison


class FlkError(Exception):
    pass


class NoValue(FlkError):
    """The expression has no value at this point (1/0): a condition is not met there. Every other FlkError is a
    mistake in the program, and is never taken for 'false'."""


NOWHERE = (NoValue, EmptyDomain, ZeroDivisionError)


class Refuted(FlkError):
    """The conditions contradict each other or do not fix the value asked for: the program ran
    correctly and the READING fails (as opposed to a broken program or an undecided search)."""


LEVELS = ['EXACT', 'EXHAUSTIVE', 'BOUNDED', 'TESTED']
_DCACHE = {}


def _cached_d(defs, lets, body, x, n, guard=False):
    key = (id(defs), id(body), x, n, guard)
    r = _DCACHE.get(key)
    if r is None:
        e = symdiff.inline(body, defs, lets)
        if guard:
            e = symdiff.derivative(e, x, n)
        else:
            for _ in range(n):
                e = symdiff.d(e, x)
        r = _DCACHE[key] = (e, body)  # keep body alive so id() stays unique
    return r[0]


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


def checked(fn, *args):
    """A result of quod/linalg.py, which has passed its re-check; None if python-flint is missing."""
    try:
        return fn(*args)
    except linalg.CheckFailed as e:
        raise Inconclusive('linear algebra: the re-check of %s failed' % e)


def creal(v):
    """Collapse complex with zero imaginary part."""
    if isinstance(v, QC) and v.im == 0:
        return v.re
    if isinstance(v, CI) and v.im.lo == 0 == v.im.hi:
        return v.re
    return v


_DEPS = {}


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


def _let_deps(n, lets, defs):
    """Every name the let may read, through other lets and function bodies (over-approximated).
    None means 'unknown' (do not cache)."""
    key = (id(lets), id(defs), n)
    hit = _DEPS.get(key)
    if hit is not None and hit[0] is lets and hit[1] is lets.get(n):
        return hit[2]
    seen, todo, out = set(), [('let', n)], set()
    while todo:
        kind, m = todo.pop()
        if (kind, m) in seen:
            continue
        seen.add((kind, m))
        body = lets.get(m) if kind == 'let' else (defs.get(m) or (None, None))[1]
        if body is None:
            continue
        found = set()
        _names(body, found)
        for x in found:
            if x.startswith('()'):
                todo.append(('def', x[2:]))
            else:
                out.add(x)
                if x in lets:
                    todo.append(('let', x))
        if len(seen) > 2000:
            return None
    _DEPS[key] = (lets, lets.get(n), out)  # holds lets alive, so the id cannot be reused
    return out


def _def_free(f, lets, defs):
    """Every name that a call of f may read besides the arguments: free names of its body and of the functions it
    calls (each without its own parameters), with what the lets among them read. None means 'unknown'."""
    key = ('def', id(lets), id(defs), f)
    hit = _DEPS.get(key)
    if hit is not None and hit[0] is defs.get(f) and hit[1] is lets:
        return hit[2]
    seen, todo, out = set(), [f], set()
    while todo:
        g = todo.pop()
        if g in seen:
            continue
        seen.add(g)
        d = defs.get(g)
        if d is None:
            continue
        params, body = d
        found = set()
        _names(body, found)
        for x in found:
            if x.startswith('()'):
                todo.append(x[2:])
            elif x not in params:
                out.add(x)
                if x in lets:
                    deps = _let_deps(x, lets, defs)
                    if deps is None:
                        return None
                    out |= deps
        if len(seen) > 2000:
            return None
    _DEPS[key] = (defs.get(f), lets, out)  # holds the definition alive, so the id cannot be reused
    return out


def _memo_key(v):
    """A hashable form of an argument, or None if it has none."""
    if isinstance(v, bool):
        return ('b', v)
    if isinstance(v, (int, Fraction)):
        return ('q', Fraction(v))
    if isinstance(v, I):
        return ('I', v.lo, v.hi)
    if isinstance(v, str):
        return ('s', v)
    if isinstance(v, list):
        ks = [_memo_key(x) for x in v]
        return None if any(k is None for k in ks) else ('l',) + tuple(ks)
    return None


def _has_enclosure(v):
    return isinstance(v, (I, CI)) or isinstance(v, list) and any(_has_enclosure(x) for x in v)


def _jumps(e):
    """Does e contain a function made of pieces, outside of integrals (which are continuous)?"""
    if isinstance(e, tuple) and e[:1] == ('call',):
        if e[1] in ('cases', 'sgn'):
            return True
        if e[1] == 'integral':
            return _jumps(e[2][2:])
    return isinstance(e, (tuple, list)) and any(_jumps(q) for q in e)


def _exact_power(a, b):
    """a^b for two point intervals holding whole numbers, small enough to compute exactly (at most 4096 bits)."""
    if not (a.lo == a.hi and b.lo == b.hi and math.isfinite(a.lo) and math.isfinite(b.lo)
            and a.lo.is_integer() and b.lo.is_integer()):
        return False
    n, base = int(b.lo), int(a.lo)
    return (n >= 0 or base != 0) and abs(n) <= 4096 and abs(base).bit_length() * abs(n) <= 4096


BINDERS_E01 = frozenset({'integral', 'limit', 'suminf', 'series', 'limseq', 'deriv', 'smooth', 'area2', 'identity'})


class Ev:
    rough = unsure = False  # did sp_smooth meet a point, or a range, where a derivative may not exist?

    def __init__(self, defs=None, lets=None, odes=None, deadline=None, mode='exact'):
        self.defs = defs or {}
        self.lets = lets or {}
        self.odes = odes or {}
        self.mode = mode
        self.flags = set()
        self.deadline = deadline or (time.time() + 60)
        self.depth = 0
        self.letcache = {}  # shared per question by the program runner
        self.handled = 0

    def unhandled(self):
        # Keep the global counter monotone for the solver and other evaluators.
        return iv.brink[0] - self.handled

    def level(self):
        for lv in reversed(LEVELS):
            if lv in self.flags:
                return lv
        return 'EXACT'

    def tick(self):
        if time.time() > self.deadline:
            raise Inconclusive('time limit')

    # ---------------------------------------------------------- numbers
    def num(self, q):
        return q if self.mode == 'exact' else I.of(q)

    def to_mode(self, v):
        if self.mode == 'exact':
            return v
        if is_real_exact(v):
            return I.of(v)
        if isinstance(v, QC):
            return CI(v.re, v.im)
        if isinstance(v, list):
            return [self.to_mode(x) for x in v]
        return v

    def to_interval(self, v):
        save, self.mode = self.mode, 'interval'
        try:
            return self.to_mode(v)
        finally:
            self.mode = save

    # ---------------------------------------------------------- main eval
    def ev(self, e, env):
        t = e[0]
        if t == 'num':
            return self.num(e[1])
        if t == 'str':
            return list(e[1])
        if t == 'name':
            return self.name(e[1], env)
        if t == 'neg':
            return self.arith('*', self.num(-1), self.ev(e[1], env))
        if t == 'bin':
            if e[1] == '^' and self.mode != 'exact':
                f = symdiff.fold(e[3])  # E04: a literal exponent such as 1/3 stays exact, so its parity is known
                if isinstance(f, tuple) and f[0] == 'num' and isinstance(f[1], (int, Fraction)) and not isinstance(f[1], bool):
                    return self.arith('^', self.ev(e[2], env), f[1])
            return self.arith(e[1], self.ev(e[2], env), self.ev(e[3], env))
        if t == 'list':
            return [self.ev(a, env) for a in e[1]]
        if t == 'index':
            base = self.ev(e[1], env)
            k = self.as_int(self.ev(e[2], env))
            try:
                return base[k]
            except (IndexError, TypeError):
                raise FlkError('index %r out of range' % k)
        if t == 'range':
            a, b = self.as_int(self.ev(e[1], env)), self.as_int(self.ev(e[2], env))
            return list(range(a, b + 1)) if self.mode == 'exact' else [I.of(k) for k in range(a, b + 1)]
        if t == 'const':
            return self.to_mode(e[1])
        if t == 'cmp':
            return self.compare(e, env)
        if t in ('and', 'or'):
            # Unlike ordered cases and existential any, a Boolean connective
            # needs a value for each operand, including a losing operand.
            edge = self.unhandled()
            values = [self.ev(x, env) for x in e[1:]]
            if any(x is not None and not isinstance(x, bool) for x in values):
                raise FlkError('and / or need truth values, got a number')
            if edge != self.unhandled():
                return None
            settles = t == 'or'
            return settles if settles in values else None if None in values else not settles
        if t == 'not':
            a = self.ev(e[1], env)
            if a is not None and not isinstance(a, bool):  # E07
                raise FlkError('not needs a truth value, got a number')
            return None if a is None else (not a)
        if t == 'call':
            return self.call(e[1], e[2], env)
        if t == 'comp':
            return self.comp(e, env)
        raise FlkError('unknown node %s' % t)

    def any_item(self, parts):
        """The aggregate any can use a defined witness."""
        gone, unsure = None, False
        for part in parts:
            try:
                v = part()
            except NOWHERE as ex:
                gone = ex
                continue
            if v is not None and not isinstance(v, bool):  # E07: and, or take truth values only
                raise FlkError('and / or need truth values, got a number')
            if v is True:
                return True
            unsure = unsure or v is None
        if gone is not None and unsure:
            raise Inconclusive('a condition is undecided, and a part of it has no value')
        if gone is not None:
            raise gone
        return None if unsure else False

    def definition_env(self, env):
        """A caller's loop index or argument cannot replace a top-level let.
        Keep live solver coordinates. Formal parameters bind in the callee.
        """
        if env and not self.lets.keys().isdisjoint(env):
            return {k: v for k, v in env.items() if k not in self.lets}
        return env

    def name(self, n, env):
        if n in env:
            return self.to_mode(env[n])
        if n in self.lets:
            env = self.definition_env(env)
            deps = _let_deps(n, self.lets, self.defs)
            if deps is not None and not (deps & env.keys()):
                # the value cannot depend on the environment: evaluate once per question
                key = (n, self.mode)
                hit = self.letcache.get(key)
                if hit is not None and hit[0] is self.lets.get(n):
                    self.flags |= hit[2]
                    return hit[1]
                before = set(self.flags)
                edge = self.unhandled()
                v = None
                if self.mode == 'interval':
                    # a closed value is taken exactly when it can be: counts and filters inside it
                    # are undecidable once whole numbers have become enclosures
                    self.mode = 'exact'
                    try:
                        v = self.to_interval(self.ev(self.lets[n], env))
                    except (Inexact, EmptyDomain, FlkError, ZeroDivisionError, OverflowError, TypeError, AttributeError):
                        # Discard probes of the abandoned exact attempt only.
                        # The interval retry below must account for its own.
                        self.handled += self.unhandled() - edge
                        v = None
                        self.flags.clear()  # in place: the set is shared with the question (program.mk)
                        self.flags.update(before)
                    finally:
                        self.mode = 'interval'
                if v is None:
                    v = self.ev(self.lets[n], env)
                # A cached clipped value could escape its original binder.
                if self.unhandled() == edge:
                    self.letcache[key] = (self.lets[n], v, frozenset(self.flags - before))
                return v
            return self.ev(self.lets[n], env)
        if n == 'pi':
            if self.mode == 'exact':
                raise Inexact('pi')
            return iv.PI
        if n == 'e':
            if self.mode == 'exact':
                raise Inexact('e')
            return iv.E
        if n == 'i':
            return QC(0, 1) if self.mode == 'exact' else CI(0, 1)
        if n == 'inf':
            if self.mode == 'exact':
                raise Inexact('inf')
            return I(math.inf)
        if n == 'true':
            return True
        if n == 'false':
            return False
        raise FlkError('unknown name %r' % n)

    def as_int(self, v):
        if isinstance(v, bool):
            raise FlkError('expected an integer, got a truth value')
        if isinstance(v, int):
            return v
        if isinstance(v, Fraction):
            if v.denominator == 1:
                return int(v)
            raise FlkError('expected an integer, got %s' % v)
        if isinstance(v, I):
            if math.isinf(v.lo) or math.isinf(v.hi):
                raise FlkError('a whole number is needed and there is no finite end (inf): a range must run between two whole numbers')
            if v.lo == v.hi and v.lo == math.floor(v.lo) and abs(v.lo) < 2 ** 53:
                return int(v.lo)
            # an enclosure that merely contains one whole number proves nothing: sqrt(1 + 10^-110) is not 1 (E09)
            lo, hi = math.ceil(v.lo), math.floor(v.hi)
            if lo == hi and v.width < 0.5:
                raise Inconclusive('a whole number is needed: the value lies within %.3g of %d but is not proved to equal it' % (v.width, lo))
            raise Inconclusive('cannot identify an integer in %r' % v)
        raise FlkError('expected an integer, got %r' % (v,))

    # ---------------------------------------------------------- arithmetic
    def arith(self, op, a, b):
        self.tick()
        if a.__class__ is I and b.__class__ is I and self.mode != 'exact':  # the common case, without the type tests below
            if a.lo == a.hi and b.lo == b.hi and op in ('+', '-', '*', '/') and math.isfinite(a.lo) and math.isfinite(b.lo) \
                    and (a.lo.is_integer() and b.lo.is_integer()) and (op != '/' or b.lo != 0):
                # two whole numbers held exactly (loop indices, decided floors): keep the result exact
                return self.earith(op, Fraction(int(a.lo)), Fraction(int(b.lo)))
            if op == '^' and _exact_power(a, b):
                # 10^15 as an interval is about 7.5 wide (2n ulps each side), so a root there could not be told from
                # its neighbours ((x - 1)*(x - 10^15) = 0 counted 1 root); a power of whole numbers is kept exact
                return self.earith(op, Fraction(int(a.lo)), Fraction(int(b.lo)))
            return self.iarith(op, a, b, b)
        la, lb = isinstance(a, list), isinstance(b, list)
        if la or lb:
            return self.list_arith(op, a, b)
        if isinstance(a, bool) or isinstance(b, bool):
            raise FlkError('arithmetic on a truth value')
        if self.poly and (isinstance(a, polys.Poly) or isinstance(b, polys.Poly)):
            return polys.arith(op, a, b)
        if self.mode == 'exact' and (isinstance(a, (I, CI)) or isinstance(b, (I, CI))):
            raise Inexact('interval operand')
        if isinstance(a, (QC, CI)) or isinstance(b, (QC, CI)):
            return creal(self.carith(op, a, b))
        if self.mode == 'exact':
            return self.earith(op, a, b)
        if op in ('+', '-', '*', '/') and (is_real_exact(a) or is_real_exact(b)):
            # an exact number (a decided floor) with another exact value, such as a point enclosure of a
            # whole number: the result is exact; rounding outwards would only blur a decided comparison
            p, q = (v if is_real_exact(v) else Fraction(v.lo) if isinstance(v, I) and v.lo == v.hi and math.isfinite(v.lo) else None
                    for v in (a, b))
            if p is not None and q is not None and (op != '/' or q != 0):
                return self.earith(op, Fraction(p), Fraction(q))
        return self.iarith(op, I.of(a), I.of(b) if not isinstance(b, I) else b, b)

    def earith(self, op, a, b):
        if op == '+':
            return a + b
        if op == '-':
            return a - b
        if op == '*':
            return a * b
        if op == '/':
            if b == 0:
                raise NoValue('division by zero')
            return Fraction(a) / b
        if op == '^':
            b = Fraction(b)
            if b.denominator == 1:
                if a == 0 and b < 0:
                    raise NoValue('division by zero')
                return Fraction(a) ** int(b)
            return self.eroot(Fraction(a), b)
        raise FlkError('bad operator %s' % op)

    def eroot(self, a, b):
        """a^(p/q) exactly if a is a perfect q-th power."""
        p, q = b.numerator, b.denominator
        if a < 0:
            if q % 2 == 0:
                raise NoValue('even root of a negative number')
            r = self.eroot(-a, Fraction(1, q))  # positive real q-th root of |a|
            return (-r) ** p
        n, d = _iroot(a.numerator, q), _iroot(a.denominator, q)
        if n is None or d is None:
            raise Inexact('irrational power')
        return Fraction(n, d) ** p

    def iarith(self, op, a, b, braw):
        if op == '+':
            return a + b
        if op == '-':
            return a - b
        if op == '*':
            return a * b
        if op == '/':
            return a / b
        if op == '^':
            if b.lo == b.hi and b.lo == math.floor(b.lo) and abs(b.lo) < 10 ** 6:
                return a.ipow(int(b.lo))
            if isinstance(braw, (int, Fraction)) and Fraction(braw).denominator % 2 == 1 and a.lo < 0:
                q = Fraction(braw)
                r = iv.exp(I.of(Fraction(1, q.denominator)) * iv.log(iv.iabs(a)))
                if a.hi < 0:
                    r = -r
                elif a.lo < 0:
                    r = r.hull(-r)
                return r.ipow(q.numerator)
            if isinstance(braw, (int, Fraction)) and braw > 0 and a.lo == 0 <= a.hi:  # E04: 0^q = 0 for q > 0
                return I(0, iv.power(I.of(a.hi), b).hi) if a.hi > 0 else I.of(0)
            return iv.power(a, b)
        raise FlkError('bad operator %s' % op)

    def carith(self, op, a, b):
        if self.mode == 'exact':
            a = a if isinstance(a, QC) else QC(a, 0)
            b = b if isinstance(b, QC) else QC(b, 0)
            if op == '+':
                return QC(a.re + b.re, a.im + b.im)
            if op == '-':
                return QC(a.re - b.re, a.im - b.im)
            if op == '*':
                return QC(a.re * b.re - a.im * b.im, a.re * b.im + a.im * b.re)
            if op == '/':
                den = b.re ** 2 + b.im ** 2
                if den == 0:
                    raise NoValue('division by zero')
                return QC((a.re * b.re + a.im * b.im) / den, (a.im * b.re - a.re * b.im) / den)
            if op == '^':
                if isinstance(b, QC) and b.im == 0 and b.re.denominator == 1:
                    return self.cpow(a, int(b.re))
                raise Inexact('complex power')
        a = a if isinstance(a, CI) else CI(I.of(a), I(0.0))
        b = b if isinstance(b, CI) else CI(I.of(b), I(0.0))
        if op == '+':
            return CI(a.re + b.re, a.im + b.im)
        if op == '-':
            return CI(a.re - b.re, a.im - b.im)
        if op == '*':
            return CI(a.re * b.re - a.im * b.im, a.re * b.im + a.im * b.re)
        if op == '/':
            den = b.re.ipow(2) + b.im.ipow(2)
            return CI((a.re * b.re + a.im * b.im) / den, (a.im * b.re - a.re * b.im) / den)
        if op == '^':
            if b.im.lo == b.im.hi == 0 and b.re.lo == b.re.hi and b.re.lo == math.floor(b.re.lo):
                return self.cpow(a, int(b.re.lo))
            # principal power via exp(b log a)
            return self.cexp(self.carith('*', b, self.clog(a)))
        raise FlkError('bad operator %s' % op)

    def cpow(self, a, n):
        if n < 0:
            return self.carith('/', QC(1, 0) if self.mode == 'exact' else CI(1, 0), self.cpow(a, -n))
        r = QC(1, 0) if self.mode == 'exact' else CI(1, 0)
        base = a
        while n:
            if n & 1:
                r = self.carith('*', r, base)
            base = self.carith('*', base, base)
            n >>= 1
        return r

    def cexp(self, z):
        m = iv.exp(z.re)
        return CI(m * iv.cos(z.im), m * iv.sin(z.im))

    def clog(self, z):
        return CI(iv.log(self.cabs(z)), self.carg(z))

    def cabs(self, z):
        return iv.sqrt(z.re.ipow(2) + z.im.ipow(2))

    def carg(self, z):
        x, y = z.re, z.im
        if x.lo > 0:
            return iv.atan(y / x)
        if y.lo > 0:
            return iv.PI / 2 - iv.atan(x / y)
        if y.hi < 0:
            return -iv.PI / 2 - iv.atan(x / y)
        if x.hi < 0 and (y.lo >= 0):
            return iv.atan(y / x) + iv.PI
        return I(-math.pi - 1e-15, math.pi + 1e-15)

    def list_arith(self, op, a, b):
        la, lb = isinstance(a, list), isinstance(b, list)
        if op == '*' and la and lb:
            if is_matrix(a) and is_matrix(b):
                if len(a[0]) != len(b):
                    raise FlkError('matrix sizes do not match for product')
                return [[self.sum_([self.arith('*', a[r][k], b[k][c]) for k in range(len(b))])
                         for c in range(len(b[0]))] for r in range(len(a))]
            if is_matrix(a) and not is_matrix(b):
                if len(a[0]) != len(b):  # E05
                    raise FlkError('matrix and vector sizes do not match for product')
                return [self.sum_([self.arith('*', row[k], b[k]) for k in range(len(b))]) for row in a]
            raise FlkError('vector * vector is ambiguous: use dot(u, v) or cross(u, v)')
        if op == '^' and la and is_matrix(a):
            n = self.as_int(b)
            size = len(a)
            r = [[self.num(1 if i == j else 0) for j in range(size)] for i in range(size)]
            base = a
            if n < 0:
                base, n = self.inv(a), -n
            while n:
                if n & 1:
                    r = self.list_arith('*', r, base)
                base = self.list_arith('*', base, base)
                n >>= 1
            return r
        if op in ('+', '-'):
            if not (la and lb) or len(a) != len(b):
                raise FlkError('%s needs two lists of the same length' % op)
            return [self.arith(op, x, y) for x, y in zip(a, b)]
        if op == '*':
            s, v = (a, b) if lb else (b, a)
            return [self.arith('*', s, x) if not isinstance(x, list) else self.list_arith('*', s, x) for x in v]
        if op == '/' and la and not lb:
            return [self.arith('/', x, b) for x in a]
        raise FlkError('operator %s is not defined for lists here' % op)

    def sum_(self, xs):
        r = self.num(0)
        for x in xs:
            r = self.arith('+', r, x)
        return r

    # ---------------------------------------------------------- comparison
    def compare(self, e, env):
        ops, xs = e[1], e[2]
        try:
            vals = [self.ev(x, env) for x in xs]
        except Inexact:
            r = self.compare_roots(ops, xs, env)
            if r is None:
                raise
            return r
        res = True
        for k, (op, a, b) in enumerate(zip(ops, vals, vals[1:])):
            r = self.cmp1(op, a, b)
            if r is None and self.mode == 'interval' and op in ('=', '!=', '<', '>', '<=', '>='):
                r = self.cmp_by_sign(op, xs[k], xs[k + 1], env)
            if r is False:
                return False
            if r is None:
                res = None
        return res

    def compare_roots(self, ops, xs, env):
        """sqrt(u) against a rational number or another root, exactly: by the squares. None if it is not of this kind."""
        if self.mode != 'exact':
            return None
        try:
            keys = []
            for x in xs:
                root = x[0] == 'call' and x[1] == 'sqrt' and len(x[2]) == 1 and 'sqrt' not in self.defs
                v = self.ev(x[2][0] if root else x, env)
                if isinstance(v, bool) or not isinstance(v, (int, Fraction)) or root and v < 0:
                    return None
                keys.append(Fraction(v) if root else Fraction(v) * abs(v))  # v -> v|v| keeps the order
        except Inexact:
            return None
        res = [self.cmp1(op, a, b) for op, a, b in zip(ops, keys, keys[1:])]
        return False if False in res else None if None in res else True

    def cmp_by_sign(self, op, ea, eb, env):
        """Decide expr <op> 0 from the signs of factors (exp > 0, even powers >= 0, ...)."""
        if eb == ('num', Fraction(0)):
            sg = self.sign_of(ea, env, 0)
        elif ea == ('num', Fraction(0)):
            sg = self.sign_of(eb, env, 0)
            sg = None if sg is None else -sg
        else:
            return None
        if sg is None:
            return None
        table = {'=': sg == 0, '!=': sg != 0, '<': sg < 0, '>': sg > 0, '<=': sg <= 0, '>=': sg >= 0}
        return table[op]

    def sign_of(self, e, env, depth):
        """+1, -1, 0 if the sign of e is certain on the whole box, else None."""
        if depth > 12:
            return None
        t = e[0]
        if t == 'num':
            return (e[1] > 0) - (e[1] < 0)
        if t == 'neg':
            s1 = self.sign_of(e[1], env, depth + 1)
            return None if s1 is None else -s1
        if t == 'call' and e[1] in ('exp', 'cosh') and len(e[2]) == 1:
            # Positivity holds only on the real axis.
            arg = creal(self.ev(e[2][0], env))
            return 1 if isinstance(arg, (int, Fraction, I)) and not isinstance(arg, bool) else None
        if t == 'bin' and e[1] in ('*', '/'):
            s1 = self.sign_of(e[2], env, depth + 1)
            if s1 == 0:
                return 0 if e[1] == '*' else None
            s2 = self.sign_of(e[3], env, depth + 1)
            if s1 is None or s2 is None:
                return None
            if e[1] == '/' and s2 == 0:
                return None
            return s1 * s2
        if t == 'bin' and e[1] == '^' and e[3][0] == 'num' and e[3][1].denominator == 1:
            n = int(e[3][1])
            s1 = self.sign_of(e[2], env, depth + 1)
            if s1 is None or n < 0 and s1 == 0:
                return None
            if n == 0:
                return 1
            return s1 if n % 2 else abs(s1)
        try:
            v = self.ev(e, env)
        except (EmptyDomain, FlkError, ZeroDivisionError, OverflowError):
            return None
        if isinstance(v, (int, Fraction)):
            return (v > 0) - (v < 0)
        if isinstance(v, I):
            if v.lo > 0:
                return 1
            if v.hi < 0:
                return -1
            if v.lo == 0 and v.hi == 0:
                return 0
        return None

    def cmp1(self, op, a, b):
        if op == 'in':
            if not isinstance(b, list):
                raise FlkError("'in' needs a list on the right")
            res = False
            for x in b:
                r = self.cmp1('=', a, x)
                if r is True:
                    return True
                if r is None:
                    res = None
            return res
        if isinstance(a, list) or isinstance(b, list):
            if op not in ('=', '!='):
                raise FlkError('lists can only be compared with = or !=')
            if a is None or b is None:
                return None
            if not (isinstance(a, list) and isinstance(b, list)):
                raise FlkError('a list is compared with a single value')
            if len(a) != len(b):
                return op == '!='
            r = True
            for x, y in zip(a, b):
                q = self.cmp1('=', x, y)
                if q is False:
                    r = False
                    break
                if q is None:
                    r = None
            return r if op == '=' else (None if r is None else not r)
        if isinstance(a, str) and isinstance(b, str) and op in ('=', '!='):  # letters of a string
            return (a == b) == (op == '=')
        if isinstance(a, (QC, CI)) or isinstance(b, (QC, CI)):
            if op not in ('=', '!='):
                a, b = creal(a), creal(b)
                if isinstance(a, (QC, CI)) or isinstance(b, (QC, CI)):
                    unreal = any(z.im != 0 if isinstance(z, QC) else z.im.lo > 0 or z.im.hi < 0 for z in (a, b) if isinstance(z, (QC, CI)))
                    raise (NoValue if unreal else FlkError)('complex numbers cannot be ordered')
                return self.cmp1(op, a, b)
            d = self.arith('-', a, b)
            if isinstance(d, (QC, CI)):
                re = d.re if isinstance(d, QC) else d.re
                im = d.im
                r1 = self.cmp1('=', re, self.num(0))
                r2 = self.cmp1('=', im, self.num(0))
                r = False if (r1 is False or r2 is False) else (True if (r1 and r2) else None)
            else:
                r = self.cmp1('=', d, self.num(0))
            return r if op == '=' else (None if r is None else not r)
        if a is None or b is None:
            return None  # one side is undecided, and that is not false
        if isinstance(a, bool) or isinstance(b, bool):
            if not (isinstance(a, bool) and isinstance(b, bool)):
                raise FlkError('a truth value is compared with a number')
            if op == '=':
                return a == b
            if op == '!=':
                return a != b
            raise FlkError('truth values cannot be ordered')
        if self.mode == 'exact' and is_real_exact(a) and is_real_exact(b):
            return {'=': a == b, '!=': a != b, '<': a < b, '<=': a <= b, '>': a > b, '>=': a >= b}[op]
        if isinstance(a, polys.Known) or isinstance(b, polys.Known):
            p, q = (v.exact if isinstance(v, polys.Known) else Fraction(v.lo) if isinstance(v, I) and v.lo == v.hi and math.isfinite(v.lo) else v
                    for v in (a, b))
            if is_real_exact(p) and is_real_exact(q):
                return {'=': p == q, '!=': p != q, '<': p < q, '<=': p <= q, '>': p > q, '>=': p >= q}[op]
        A, B = I.of(a), I.of(b)
        if op == '=':
            return iv.eq(A, B)
        if op == '!=':
            r = iv.eq(A, B)
            return None if r is None else not r
        if op == '<':
            return iv.lt(A, B)
        if op == '<=':
            return iv.le(A, B)
        if op == '>':
            return iv.lt(B, A)
        if op == '>=':
            return iv.le(B, A)
        raise FlkError('bad comparison %s' % op)

    def lives(self, part, envs):
        """A part of a filter without a value at every item is a mistake, not a reason for the count 0."""
        for env in envs:
            try:
                self.ev(part, env)
            except NOWHERE:
                continue
            except (Inexact, Inconclusive):
                pass
            except FlkError as ex:
                if 'out of range' not in str(ex):  # w[3] behind len(w) > 3
                    raise
            self.letcache[('lives', id(part))] = part
            return
        raise FlkError('a part of the filter has no value for any item: nothing can satisfy it or fail it')

    # ---------------------------------------------------------- comprehensions
    def iterate(self, v):
        if isinstance(v, list):
            return v
        raise FlkError('can only loop over a list, range or string')

    def exact_filter(self, gens, cond, env, env2):
        """A filter that enclosures leave undecided, such as -1 <= t at t = -1, tried again with the exact items. Each
        loop runs again in exact mode; its item is the only exact one inside the enclosure. True, False or None."""
        exact = self._child('exact', {})
        point = lambda v: Fraction(v.lo) if isinstance(v, I) and v.lo == v.hi and math.isfinite(v.lo) else v
        here = {n: point(v) for n, v in env.items()}

        def fits(x, v):
            """Can the exact item x be the one that v encloses? None: x is itself only an enclosure."""
            if isinstance(x, list) or isinstance(v, list):
                if not (isinstance(x, list) and isinstance(v, list) and len(x) == len(v)):
                    return False
                parts = [fits(p, q) for p, q in zip(x, v)]
                return False if False in parts else None if None in parts else True
            if isinstance(v, I) and is_real_exact(x):
                return v.lo <= x <= v.hi
            if is_real_exact(v) and is_real_exact(x):
                return x == v  # an item the loop already held exactly
            if isinstance(v, I) and isinstance(x, I):
                return None if x.lo <= v.hi and v.lo <= x.hi else False
            return x == v if type(x) is type(v) and isinstance(x, (bool, str)) else None

        try:
            for names, it in gens:
                v = [env2[n] for n in names] if isinstance(names, list) else env2[names]
                found = []
                for x in exact.iterate(exact.ev(it, here)):
                    self.tick()
                    ok = fits(x, v)
                    if ok is None:
                        return None
                    if ok and x not in found:
                        found.append(x)
                if len(found) != 1:
                    return None
                here = {**here, **(dict(zip(names, found[0])) if isinstance(names, list) else {names: found[0]})}
            c = exact.ev(cond, here)
            return c if isinstance(c, bool) else None
        except Inconclusive as ex:
            if 'time limit' in str(ex):
                raise
            return None
        except (Inexact, FlkError, EmptyDomain, ZeroDivisionError, OverflowError):
            return None

    def comp(self, e, env):
        # Local indices must not change the meaning of a global definition
        # evaluated inside the loop, including the imaginary unit i.
        outer = {'i', 'pi', 'e', 'inf', 'true', 'false'} | env.keys()
        if any(n in outer for v, _ in e[3] for n in (v if isinstance(v, list) else [v])):
            e = symdiff.subst_comp(e, {}, outer)
        _, agg, body, gens, cond = e
        out, met = [], []
        unknown = False
        # the parts of the filter: when nothing passes, one of them may be a mistake that another part hides
        parts = [p for p in _conjuncts(cond) if ('lives', id(p)) not in self.letcache] if cond is not None and cond[0] == 'and' else []

        def rec(k, env2):
            nonlocal unknown
            if k == len(gens):
                if cond is not None:
                    if parts and len(met) < 2000:
                        met.append(env2)
                    edge = iv.brink[0]
                    try:
                        c = self.ev(cond, env2)
                        if c is True and self.mode != 'exact' and iv.brink[0] > edge:
                            c = self.has_value(cond, env2)
                            if c is False:
                                raise NoValue('beyond the edge of a domain')
                    except NOWHERE as ex:
                        raise Inconclusive('a filter condition has no value for one of the items: %s' % ex)
                    if c is None and self.mode == 'interval':
                        c = self.exact_filter(gens, cond, env, env2)
                    if c is None:
                        unknown = True
                        return
                    if not c:
                        return
                if agg == 'any':
                    out.append(lambda: self.ev(body, env2))
                    return
                try:
                    out.append(self.ev(body, env2))
                except NOWHERE as ex:
                    if agg == 'count':
                        raise Inconclusive('a condition that is counted has no value for one of the items: %s' % ex)
                    raise
                return
            names, it = gens[k]
            for item in self.iterate(self.ev(it, env2)):
                self.tick()
                env3 = dict(env2)
                if isinstance(names, list):
                    if not isinstance(item, list) or len(item) != len(names):
                        raise FlkError('cannot unpack %r into %s' % (item, names))
                    env3.update(zip(names, item))
                else:
                    env3[names] = item
                rec(k + 1, env3)

        rec(0, dict(env))
        if unknown:
            raise Inconclusive('a filter condition could not be decided')
        if met and not out:
            for p in parts:
                self.lives(p, met)
        self.flags.add('EXHAUSTIVE')
        if agg == 'list':
            return out
        if agg == 'set':
            return self.distinct(out)
        if agg == 'sum':
            return self.sum_(out)
        if agg == 'prod':
            r = self.num(1)
            for x in out:
                r = self.arith('*', r, x)
            return r
        if agg == 'count':
            res = 0
            for x in out:
                if x is None:
                    raise Inconclusive('count condition undecided')
                if x is True or (not isinstance(x, bool)):
                    res += 1
            return self.num(res)
        if agg == 'any':
            v = self.any_item(out)
            if v is None:
                raise Inconclusive('truth value undecided')
            return v
        if agg == 'all':
            if any(x is None for x in out):
                raise Inconclusive('truth value undecided')
            return all(out)
        if agg in ('max', 'min'):
            return self.extremum(out, agg)
        raise FlkError('unknown aggregate %s' % agg)

    def distinct(self, xs):
        res = []
        for x in xs:
            dup = False
            for y in res:
                r = self.cmp1('=', x, y)
                if r is None:
                    raise Inconclusive('cannot decide if two values are equal')
                if r:
                    dup = True
                    break
            if not dup:
                res.append(x)
        return res

    def extremum(self, xs, which):
        if not xs:
            raise NoValue('%s of an empty collection' % which)
        if self.mode == 'exact' and all(is_real_exact(x) for x in xs):
            return max(xs) if which == 'max' else min(xs)
        r = I.of(xs[0])
        for x in xs[1:]:
            r = iv.imax(r, I.of(x)) if which == 'max' else iv.imin(r, I.of(x))
        return r

    # ---------------------------------------------------------- calls
    SPECIAL = {'integral', 'deriv', 'slope__', 'smooth', 'limit', 'suminf', 'limseq', 'cases', 'identity', 'area2', 'coeffs',
               'roots', 'localmaxima', 'localminima', 'countroots', 'countroots_mult', 'unitcircle', 'boxroots',
               'realroots', 'maxrealroot', 'complexroots', 'mahler', 'cyclotomic', 'tracepoly', 'classify', 'powersums',
               'series', 'eigenvalues', 'nullspace', 'antiderivative', 'substitution', 'telescope', 'closed_form'}
    poly = False  # is a variable bound to a polynomial just now (quod/polys.py)?

    def _local_binders(self, f, args):
        # Inline routines expand global lets. Give colliding local coordinates
        # unspellable names first, without changing evaluation points or limits.
        pos = symdiff._binder_positions(('call', f, args))
        rename = {}
        for k in pos:
            if args[k][0] == 'name' and args[k][1] in self.lets:
                rename[args[k][1]] = ('name', '@local_%d_%d' % (id(args), k))
        if not rename:
            return args
        out = list(args)
        bodies = (0, 1) if f == 'identity' and pos == [2] else symdiff.BODIES.get(f, (0,))
        for k in bodies:
            out[k] = symdiff.subst(args[k], rename)
        for k in pos:
            out[k] = rename.get(args[k][1], args[k])
        return out

    def call(self, f, args, env):
        if f.endswith("'") and f.rstrip("'") in self.defs and len(args) == 1:
            pc = symdiff.prime_call(('call', f, args))
            return self.call(pc[1], pc[2], env)
        if self.poly:
            polys.check_call(self, f, args, env)
        if f in self.SPECIAL and not (f in polys.OPERATORS and f in self.defs):
            if self.lets and (f in symdiff.BINDERS or f == 'identity'):
                args = self._local_binders(f, args)
            fn = getattr(self, 'sp_' + f)
            if f not in BINDERS_E01:
                return fn(args, env)
            # Only a successful binder may account for its own domain probes.
            # Subtract nested successes once, preserving any earlier clipping.
            before = self.unhandled()
            result = fn(args, env)
            self.handled += self.unhandled() - before
            return result
        if f == 'cosh' and len(args) == 1 and f not in self.defs and f not in self.odes:
            value = self._imaginary_cosh(args[0], env)
            if value is not None:
                return self.num(value)
        if f in ('floor', 'ceil') and len(args) == 1 and args[0][:2] == ('call', 'sqrt') and len(args[0][2]) == 1 and not {f, 'sqrt'} & set(self.defs):
            u = self.ev(args[0][2][0], env)
            u = Fraction(int(u.lo)) if isinstance(u, I) and u.lo == u.hi and abs(u.lo) < 2 ** 53 and u.lo == int(u.lo) else u
            if isinstance(u, (int, Fraction)) and not isinstance(u, bool) and u >= 0:
                n = math.isqrt(math.floor(u))  # exact, also for the root of a square
                return self.num(Fraction(n if f == 'floor' or n * n == u else n + 1))
        vals = [self.ev(a, env) for a in args]
        if f in self.defs:
            params, body = self.defs[f]
            if len(params) != len(vals):
                raise FlkError('%s expects %d arguments, got %d' % (f, len(params), len(vals)))
            # remembered for its arguments when nothing else can change its value (quod: _def_free)
            mkey, free = None, None if self.poly else _def_free(f, self.lets, self.defs)
            if free is not None and free.isdisjoint(self.definition_env(env)):
                ks = [_memo_key(v) for v in vals]
                if all(k is not None for k in ks):
                    mkey = ('def', f, self.mode, tuple(ks))
                    hit = self.letcache.get(mkey)
                    if hit is not None and hit[0] is self.defs.get(f):
                        self.flags |= hit[2]
                        return hit[1]
            if mkey is not None:
                edge, before = self.unhandled(), set(self.flags)
            self.depth += 1
            if self.depth > 200:
                raise FlkError('recursion too deep in %s' % f)
            try:
                out = self.ev(body, {**self.definition_env(env), **dict(zip(params, vals))})
                if mkey is not None and self.unhandled() == edge:
                    self.letcache[mkey] = (self.defs.get(f), out, frozenset(self.flags - before))
                return out
            finally:
                self.depth -= 1
        if f.partition('#')[0] in self.odes:
            return self.ode_value(f, vals)
        fn = getattr(self, 'b_' + f, None)
        if self.poly:
            polys.check_builtin(f, vals)
        if fn is None:
            raise FlkError('unknown function %r' % f)
        try:
            return fn(*vals)
        except (TypeError, AttributeError):
            if self.mode == 'exact' and any(_has_enclosure(v) for v in vals):
                raise Inexact(f)  # an enclosure from the solver: evaluate in interval mode instead
            raise

    # ---------------------------------------------------------- elementary
    def real_fn(self, name, x, exact=None):
        if isinstance(x, list):
            return [self.real_fn(name, y, exact) for y in x]
        if isinstance(x, (QC, CI)):
            x2 = creal(x)
            if isinstance(x2, (QC, CI)):
                return self.complex_fn(name, x2)
            x = x2
        if self.mode == 'exact':
            if isinstance(x, I):
                raise Inexact(name)
            if exact is not None:
                r = exact(Fraction(x))
                if r is not None:
                    return r
            raise Inexact(name)
        return getattr(iv, name)(I.of(x))

    def has_value(self, c, env):
        """The condition c came out true by enclosures, but one of them lay across the edge of a domain. Has c a value at
        this point? True, False or None (cannot be decided)."""
        exact = self._child('exact', {})
        point = {n: Fraction(v.lo) if isinstance(v, I) and v.lo == v.hi and math.isfinite(v.lo) else v for n, v in env.items()}

        def sign(u):
            for ev, here in ((exact, point), (self, env)):
                try:
                    v = creal(ev.ev(u, dict(here)))
                    if isinstance(v, (int, Fraction)):
                        return (v > 0) - (v < 0)
                    return None if not isinstance(v, I) or v.lo <= 0 <= v.hi else 1 if v.lo > 0 else -1
                except Inexact:
                    continue
                except NOWHERE:
                    return 'no value'
            return None

        def every(vs):
            vs = list(vs)
            return False if False in vs else None if None in vs else True

        def walk(e):
            if isinstance(e, list):
                return every(map(walk, e))
            if not isinstance(e, tuple) or not e or e[0] in ('num', 'name', 'str', 'const'):
                return True
            if e[0] == 'comp':
                return None
            u, least = None, 1
            if e[0] == 'bin' and e[1] == '/':
                u, least = e[3], 0
            elif e[0] == 'bin' and e[1] == '^' and e[3][0] != 'num':
                u = e[2]
            elif e[0] == 'bin' and e[1] == '^' and (e[3][1] < 0 or e[3][1].denominator != 1):
                u, least = e[2], 0 if e[3][1].denominator % 2 else 1
            elif e[0] == 'call' and e[1] in ('log', 'ln', 'log2', 'log10'):
                u = e[2][0]
            elif e[0] == 'call' and e[1] == 'sqrt':
                u, least = e[2][0], -1
            here = True
            if u is not None:
                s = sign(u)
                here = None if s is None else False if s == 'no value' else s != 0 if least == 0 else s >= 0 if least < 0 else s > 0
            return every([here] + [walk(p) for p in e[1:] if isinstance(p, (tuple, list))])
        return walk(symdiff.inline(c, self.defs, self.lets))

    def complex_fn(self, name, z):
        if self.mode == 'exact':
            raise Inexact(name)
        z = z if isinstance(z, CI) else CI(z.re, z.im)
        if name == 'exp':
            return self.cexp(z)
        if name == 'log':
            return self.clog(z)
        if name == 'sqrt':
            return self.carith('^', z, CI(I.of(Fraction(1, 2)), I(0.0)))
        raise FlkError('%s is not defined for complex numbers here' % name)

    def b_sqrt(self, x):
        if self.mode == 'exact' and is_real_exact(x) and x < 0:
            return QC(0, self.eroot(Fraction(-x), Fraction(1, 2)))
        if self.mode != 'exact' and isinstance(x, I) and x.hi < 0:
            return CI(I(0.0), iv.sqrt(-x))
        return self.real_fn('sqrt', x, lambda q: self.eroot(q, Fraction(1, 2)) if q >= 0 else None)

    def b_cbrt(self, x):
        if self.mode == 'exact':
            return self.eroot(Fraction(x), Fraction(1, 3))
        return self.iarith('^', I.of(x), I.of(Fraction(1, 3)), Fraction(1, 3))

    def b_root(self, x, n):
        n = self.as_int(n)
        if self.mode == 'exact':
            return self.eroot(Fraction(x), Fraction(1, n))
        return self.iarith('^', I.of(x), I.of(Fraction(1, n)), Fraction(1, n))

    def b_exp(self, x):
        return self.real_fn('exp', x, lambda q: Fraction(1) if q == 0 else None)

    def b_log(self, x, base=None):
        if base is not None:
            if self.mode == 'exact':
                if is_real_exact(x) and x <= 0:
                    raise NoValue('log of non-positive')
                r = _exact_log(Fraction(x), Fraction(base))
                if r is not None:
                    return r
                raise Inexact('log')
            return self.arith('/', self.b_log(x), self.b_log(base))
        if self.mode == 'exact' and is_real_exact(x) and x <= 0:
            raise NoValue('log of non-positive')
        return self.real_fn('log', x, lambda q: Fraction(0) if q == 1 else None)

    b_ln = b_log

    def b_log2(self, x):
        return self.b_log(x, self.num(2))

    def b_log10(self, x):
        return self.b_log(x, self.num(10))

    def b_sin(self, x):
        return self.real_fn('sin', x, lambda q: Fraction(0) if q == 0 else None)

    def b_cos(self, x):
        return self.real_fn('cos', x, lambda q: Fraction(1) if q == 0 else None)

    def b_tan(self, x):
        return self.real_fn('tan', x, lambda q: Fraction(0) if q == 0 else None)

    def b_cot(self, x):
        return self.arith('/', self.b_cos(x), self.b_sin(x))

    def b_sec(self, x):
        return self.arith('/', self.num(1), self.b_cos(x))

    def b_csc(self, x):
        return self.arith('/', self.num(1), self.b_sin(x))

    b_cosec = b_csc

    def b_asin(self, x):
        return self.real_fn('asin', x, lambda q: Fraction(0) if q == 0 else None)

    def b_acos(self, x):
        return self.real_fn('acos', x, lambda q: None)

    def b_atan(self, x):
        return self.real_fn('atan', x, lambda q: Fraction(0) if q == 0 else None)

    def b_sinh(self, x):
        return self.arith('/', self.arith('-', self.b_exp(x), self.b_exp(self.arith('*', self.num(-1), x))), self.num(2))

    def _imaginary_cosh(self, arg, env):
        """cosh(i*pi*q) = cos(pi*q). Match exact products only, never rounded angles."""
        from .attain import COS

        def product(e, scope, depth=0):
            if depth > 60:
                return None
            if e[0] == 'num':
                return Fraction(e[1]), 0, 0
            if e[0] == 'name':
                n = e[1]
                if n in scope:
                    v = scope[n]
                    return (Fraction(v), 0, 0) if type(v) in (int, Fraction) else None
                if n in self.lets:
                    return product(self.lets[n], self.definition_env(scope), depth + 1)
                if n in ('i', 'pi'):
                    return Fraction(1), int(n == 'i'), int(n == 'pi')
            if e[0] == 'neg':
                a = product(e[1], scope, depth + 1)
                return (-a[0], *a[1:]) if a else None
            if e[0] == 'bin' and e[1] in ('*', '/'):
                a = product(e[2], scope, depth + 1)
                if a is None:
                    return None
                b = product(e[3], scope, depth + 1)
                if b is not None:
                    if e[1] == '*':
                        return a[0]*b[0], a[1]+b[1], a[2]+b[2]
                    if b[0] and b[1:] == (0, 0):
                        return a[0]/b[0], a[1], a[2]
            return None

        term = product(arg, env)
        if term is not None and term[1:] == (1, 1):
            q = term[0] % 2
            value = COS.get(min(q, 2-q))
            if value is not None:
                return Fraction(value)
        return None

    def b_cosh(self, x):
        return self.arith('/', self.arith('+', self.b_exp(x), self.b_exp(self.arith('*', self.num(-1), x))), self.num(2))

    def b_abs(self, x):
        if isinstance(x, list):
            return self.b_norm(x)
        if isinstance(x, QC):
            return self.b_sqrt(x.re ** 2 + x.im ** 2)
        if isinstance(x, CI):
            return self.cabs(x)
        if self.mode == 'exact':
            return abs(x)
        return iv.iabs(I.of(x))

    def b_floor(self, x):
        if self.mode == 'exact':
            return Fraction(math.floor(Fraction(x)))
        if is_real_exact(x):
            return Fraction(math.floor(Fraction(x)))
        X = I.of(x)
        if math.isfinite(X.lo) and math.isfinite(X.hi) and math.floor(X.lo) == math.floor(X.hi):
            # the whole enclosure lies in one unit interval: the floor is that whole number exactly,
            # so later arithmetic and comparisons with it stay exact; it rests on the enclosure (BOUNDED)
            self.flags.add('BOUNDED')
            return Fraction(math.floor(X.lo))
        return iv.floor(X)

    def b_ceil(self, x):
        return self.arith('*', self.num(-1), self.b_floor(self.arith('*', self.num(-1), x)))

    def b_frac(self, x):
        if self.mode == 'exact':
            return Fraction(x) - math.floor(Fraction(x))
        X = I.of(x)
        if math.floor(X.lo) == math.floor(X.hi):
            return X - iv.floor(X)
        return I(0.0, 1.0)

    def b_sgn(self, x):
        if self.mode == 'exact':
            return Fraction((x > 0) - (x < 0))
        X = I.of(x)
        if X.lo > 0:
            return I(1.0)
        if X.hi < 0:
            return I(-1.0)
        if X.lo == 0 == X.hi:
            return I(0.0)
        return I(-1.0, 1.0)

    def several(self, name, xs):
        if len(xs) == 1 and not isinstance(xs[0], list):
            raise FlkError('%s needs a list or at least two numbers' % name)

    def b_min(self, *xs):
        self.several('min', xs)
        if len(xs) == 1 and isinstance(xs[0], list):
            xs = xs[0]
        return self.extremum(list(xs), 'min')

    def b_max(self, *xs):
        self.several('max', xs)
        if len(xs) == 1 and isinstance(xs[0], list):
            xs = xs[0]
        return self.extremum(list(xs), 'max')

    # ---------------------------------------------------------- integers
    def b_gcd(self, *xs):
        self.several('gcd', xs)
        if len(xs) == 1 and isinstance(xs[0], list):
            xs = xs[0]
        return self.num(math.gcd(*[self.as_int(x) for x in xs]))

    def b_lcm(self, *xs):
        self.several('lcm', xs)
        if len(xs) == 1 and isinstance(xs[0], list):
            xs = xs[0]
        return self.num(math.lcm(*[self.as_int(x) for x in xs]))

    def b_C(self, n, k):
        n, k = self.as_int(n), self.as_int(k)
        return self.num(math.comb(n, k) if 0 <= k <= n else 0)

    def b_P(self, n, k):
        n, k = self.as_int(n), self.as_int(k)
        return self.num(math.perm(n, k) if 0 <= k <= n else 0)

    def b_fact(self, n):
        return self.num(math.factorial(self.as_int(n)))

    def b_mod(self, a, m):
        return self.num(self.as_int(a) % self.as_int(m))

    def b_vp(self, n, p):
        n, p = self.as_int(n), self.as_int(p)
        if n == 0:
            raise NoValue('vp(0, p) is infinite')
        k = 0
        while n % p == 0:
            n //= p
            k += 1
        return self.num(k)

    def b_divisors(self, n):
        n = abs(self.as_int(n))
        # factor by trial division up to the square root, then list every product of prime powers, ascending
        ds, m, p = [1] if n else [], n, 2
        while m > 1 and p * p <= m:
            k = 0
            while m % p == 0:
                m //= p
                k += 1
            if k:
                ds = [d * p ** j for d in ds for j in range(k + 1)]
            p += 1 if p == 2 else 2
        if m > 1:
            ds = [d * q for d in ds for q in (1, m)]
        self.tick()
        return [self.num(d) for d in sorted(ds)]

    def b_isprime(self, n):
        n = self.as_int(n)
        return n > 1 and all(n % p for p in range(2, int(n ** 0.5) + 1))

    def b_int(self, x):
        """The unique integer in an enclosure (the question says the answer is an integer)."""
        v = self.as_int(x)
        return self.num(v)

    def b_rat(self, x):
        if is_real_exact(x):
            return Fraction(x)
        X = I.of(x)
        q = _simplest_in(X, 10 ** 6)
        if q is None:
            raise Inconclusive('no small rational in %r' % X)
        self.flags.add('TESTED')
        return q if self.mode == 'exact' else I.of(q)

    def ratval(self, x):
        if is_real_exact(x):
            return Fraction(x)
        X = I.of(x)
        q = _simplest_in(X, 10 ** 6)
        if q is None:
            raise Inconclusive('no small rational in %r' % X)
        if X.lo != X.hi:
            self.flags.add('TESTED')
        return q

    def b_num(self, x):
        return self.num(self.ratval(x).numerator)

    def b_den(self, x):
        return self.num(self.ratval(x).denominator)

    def b_intrel(self, v, *basis):
        """Integers (a0, a1, ...) with v = a0 + a1*b1 + ..., |ai| <= 2000, unique by precision."""
        V = I.of(creal(v)) if not isinstance(creal(v), (QC, CI)) else None
        if V is None:
            raise FlkError('intrel needs a real value')
        if V.width > 1e-6 * max(1.0, abs(V.mid)):
            raise Inconclusive('intrel needs a value with a small error bar')
        B = [I.of(b) for b in basis]
        if len(B) != 1:
            raise FlkError('intrel supports one basis element for now')
        b = B[0]
        hits = []
        for k in range(-2000, 2001):
            r = V - b * I.of(k)
            lo, hi = math.ceil(r.lo - 1e-9), math.floor(r.hi + 1e-9)
            for a0 in range(lo, hi + 1):
                if abs(a0 - r.mid) < 1e-7 * max(1, abs(r.mid)):
                    hits.append((a0, k))
        if len(hits) != 1:
            raise Inconclusive('intrel found %d candidate pairs' % len(hits))
        self.flags.add('TESTED')
        return [self.num(hits[0][0]), self.num(hits[0][1])]

    # ---------------------------------------------------------- lists
    def b_len(self, x):
        return self.num(len(x))

    def b_sort(self, x):
        if self.mode == 'exact':
            return sorted(x)
        v = [I.of(creal(y)) for y in x]  # the k-th smallest lies between the k-th smallest lower and upper bounds
        return [I(lo, hi) for lo, hi in zip(sorted(y.lo for y in v), sorted(y.hi for y in v))]

    def b_set(self, x):
        return self.distinct(x)

    def b_subsets(self, s, k=None):
        if k is None:
            return [list(c) for r in range(len(s) + 1) for c in itertools.combinations(s, r)]
        return [list(c) for c in itertools.combinations(s, self.as_int(k))]

    def b_permutations(self, s, k=None):
        k = len(s) if k is None else self.as_int(k)
        if math.perm(len(s), k) > 3_000_000:
            raise Inconclusive('too many permutations')
        return [list(c) for c in itertools.permutations(s, k)]

    # arrangements (built in for speed; positions count from 0)
    def _index(self, p, w):
        for k, x in enumerate(p):
            if x == w:
                return k
        raise FlkError('pos: %s is not in the arrangement' % (w,))

    def b_pos(self, p, w):
        """pos(p, w): position of w in the arrangement p, counting from 0."""
        return self.num(self._index(p, w))

    def b_together(self, p, S):
        """together(p, S): the members of S occupy consecutive positions of p."""
        ks = [self._index(p, w) for w in S]
        return max(ks) - min(ks) == len(S) - 1

    def b_adjacent(self, p, u, w):
        """adjacent(p, u, w): u and w are next to each other in p."""
        return abs(self._index(p, u) - self._index(p, w)) == 1

    def b_tuples(self, s, n):
        n = self.as_int(n)
        if len(s) ** n > 3_000_000:
            raise Inconclusive('too many tuples')
        return [list(c) for c in itertools.product(s, repeat=n)]

    def b_pairs(self, a, b):
        return [[x, y] for x in a for y in b]

    def b_concat(self, *ls):
        out = []
        for l in ls:
            out.extend(l)
        return out

    def b_sumlist(self, x):
        return self.sum_(x)

    b_sum = b_sumlist

    def b_prod(self, x):
        r = self.num(1)
        for v in x:
            r = self.arith('*', r, v)
        return r

    def b_mean(self, x):
        return self.arith('/', self.sum_(x), self.num(len(x)))

    def b_variance(self, x):
        m = self.b_mean(x)
        return self.arith('/', self.sum_([self.arith('^', self.arith('-', v, m), self.num(2)) for v in x]), self.num(len(x)))

    def b_wmean(self, xs, ws):
        if len(xs) != len(ws):  # E06
            raise FlkError('wmean: %d values but %d weights' % (len(xs), len(ws)))
        tot = self.sum_(ws)
        return self.arith('/', self.sum_([self.arith('*', x, w) for x, w in zip(xs, ws)]), tot)

    def b_wvariance(self, xs, ws):
        m = self.b_wmean(xs, ws)
        sq = [self.arith('^', self.arith('-', x, m), self.num(2)) for x in xs]
        return self.b_wmean(sq, ws)

    # ---------------------------------------------------------- vectors / matrices
    def b_dot(self, u, v):
        if len(u) != len(v):
            raise FlkError('dot needs vectors of the same length')
        if any(isinstance(x, list) or not czero(x) for x in itertools.chain(u, v)):
            raise Inconclusive('dot is for real vectors only. For complex vectors use a sum with explicit conjugation.')
        return self.sum_([self.arith('*', a, b) for a, b in zip(u, v)])

    def b_cross(self, u, v):
        if len(u) != 3 or len(v) != 3:
            raise FlkError('cross needs 3-vectors')
        m = lambda a, b: self.arith('*', a, b)
        s = lambda a, b: self.arith('-', a, b)
        return [s(m(u[1], v[2]), m(u[2], v[1])), s(m(u[2], v[0]), m(u[0], v[2])), s(m(u[0], v[1]), m(u[1], v[0]))]

    def norm2(self, u):
        # Sum real squares directly. conj(z)*z can leave an imaginary
        # interval when the two copies of z are evaluated independently.
        def modulus2(z):
            if isinstance(z, QC):
                return z.re ** 2 + z.im ** 2
            if isinstance(z, CI):
                return z.re.ipow(2) + z.im.ipow(2)
            return self.arith('*', z, z)

        return self.sum_(modulus2(z) for z in u)

    def b_norm(self, u):
        return self.b_sqrt(self.norm2(u))

    def b_proj(self, b, a):
        # Project b onto span(a) using <a,b> / <a,a>.
        if not isinstance(a, list) or not isinstance(b, list) or len(a) != len(b) or not all(
                is_num(x) for x in itertools.chain(a, b)):
            raise Inconclusive('proj needs numeric vectors of the same length')
        den = self.norm2(a)
        if (den.lo if isinstance(den, I) else den) <= 0:
            raise Inconclusive('proj needs a nonzero direction')
        num = self.sum_(self.arith('*', self.b_conj(x), y) for x, y in zip(a, b))
        return self.arith('*', self.arith('/', num, den), a)

    def b_identity(self, n):
        n = self.as_int(n)
        return [[self.num(1 if i == j else 0) for j in range(n)] for i in range(n)]

    def b_transpose(self, a):
        return [list(r) for r in zip(*a)]

    def b_trace(self, a):
        return self.sum_([a[i][i] for i in range(len(a))])

    def b_det(self, a):
        if not is_matrix(a) or len(a) != len(a[0]):
            raise FlkError('det needs a square matrix')
        n = len(a)
        if n >= 4 and rational_matrix(a):  # cofactors take n! steps
            d = checked(linalg.det, a)
            if d is not None:
                return d
        if n == 1:
            return a[0][0]
        if n == 2:
            return self.arith('-', self.arith('*', a[0][0], a[1][1]), self.arith('*', a[0][1], a[1][0]))
        tot = self.num(0)
        for j in range(n):
            minor = [row[:j] + row[j + 1:] for row in a[1:]]
            term = self.arith('*', a[0][j], self.b_det(minor))
            tot = self.arith('+', tot, term) if j % 2 == 0 else self.arith('-', tot, term)
        return tot

    def b_adj(self, a):
        n = len(a)
        if n == 1:
            return [[self.num(1)]]
        if n >= 4 and n == len(a[0]) and rational_matrix(a):
            x = checked(linalg.solve, a, [[Fraction(i == j) for j in range(n)] for i in range(n)])
            if isinstance(x, list):  # adj A = det A * inverse; a singular A goes the long way
                d = checked(linalg.det, a)
                return [[d * v for v in row] for row in x]
        cof = [[self.arith('*', self.num((-1) ** (i + j)),
                           self.b_det([row[:j] + row[j + 1:] for k, row in enumerate(a) if k != i]))
                for j in range(n)] for i in range(n)]
        return self.b_transpose(cof)

    def inv(self, a):
        if rational_matrix(a) and len(a) == len(a[0]):
            x = checked(linalg.solve, a, [[Fraction(i == j) for j in range(len(a))] for i in range(len(a))])
            if x == 'singular':
                raise NoValue('inv: the matrix is singular')
            if x is not None:
                return x
        d = self.b_det(a)
        return [[self.arith('/', x, d) for x in row] for row in self.b_adj(a)]

    b_inv = inv

    def b_diag(self, *xs):
        if len(xs) == 1 and isinstance(xs[0], list):
            xs = xs[0]
        n = len(xs)
        return [[xs[i] if i == j else self.num(0) for j in range(n)] for i in range(n)]

    def b_linsolve(self, a, b):
        """Unique solution x of A x = b (square A), exact when possible."""
        if not (is_matrix(a) and len(a) == len(a[0]) == len(b)):  # E05
            raise FlkError('linsolve needs a square matrix and a vector of the same size')
        if rational_matrix(a) and len(a) == len(a[0]) == len(b) and all(is_real_exact(v) for v in b):
            x = checked(linalg.solve, a, [[v] for v in b])
            if x == 'singular':
                raise NoValue('linsolve: matrix is singular or nearly singular')
            if x is not None:
                return [r[0] for r in x]
        d = self.b_det(a)
        singular = self.cmp1('=', d, self.num(0))
        if singular is True:
            raise NoValue('linsolve: matrix is singular')
        if singular is None:
            # The search must split a mixed box, not discard its regular points.
            raise Inconclusive('linsolve: matrix may be singular (determinant may be zero)')
        inv = self.inv(a)
        return [self.sum_([self.arith('*', inv[i][k], b[k]) for k in range(len(b))]) for i in range(len(b))]

    def b_rank(self, a):
        if any(isinstance(x, (QC, CI)) for row in a for x in row):
            if self.mode != 'exact' or not all(is_real_exact(x) or isinstance(x, QC) for row in a for x in row):
                raise Inconclusive('rank needs exact real and imaginary parts for complex matrices')
            # For A = B + iC, the rational block matrix [B -C; C B]
            # represents the same map on pairs of coordinates. Each complex
            # image dimension gives two rational dimensions (v and i*v).
            block = []
            for row in a:
                re = [self.b_re(z) for z in row]
                im = [self.b_im(z) for z in row]
                block.extend((re + [-x for x in im], im + re))
            return self.b_rank(block) / 2
        if self.mode != 'exact' or any(not isinstance(x, (int, Fraction)) for row in a for x in row):
            return self.rank_interval(a)
        if rational_matrix(a):
            r = checked(linalg.rank, a)
            if r is not None:
                return Fraction(r)
        m = [[Fraction(x) for x in row] for row in a]
        rank, rows, cols = 0, len(m), len(m[0])
        for c in range(cols):
            piv = next((r for r in range(rank, rows) if m[r][c] != 0), None)
            if piv is None:
                continue
            m[rank], m[piv] = m[piv], m[rank]
            for r in range(rows):
                if r != rank and m[r][c] != 0:
                    f = m[r][c] / m[rank][c]
                    m[r] = [x - f * y for x, y in zip(m[r], m[rank])]
            rank += 1
        return Fraction(rank)

    def exact_matrix(self, args, env, name):
        """The argument of name(A), evaluated exactly whatever the mode: rational entries only."""
        if len(args) != 1:
            raise FlkError('%s(A) takes one matrix' % name)
        save, self.mode = self.mode, 'exact'
        try:
            a = self.ev(args[0], env)
        except Inexact:
            raise Inconclusive('%s needs rational entries' % name)
        finally:
            self.mode = save
        if not is_matrix(a):
            raise FlkError('%s needs a matrix' % name)
        if not rational_matrix(a):
            raise Inconclusive('%s needs rational entries' % name)
        return a

    def sp_nullspace(self, args, env):
        """nullspace(A): a basis (list of vectors) of the solutions of A v = 0; rational entries."""
        basis = checked(linalg.nullspace, self.exact_matrix(args, env, 'nullspace'))
        if basis is None:
            raise Inconclusive('nullspace needs python-flint, which is not installed')
        return [[self.num(x) for x in v] for v in basis]

    def sp_eigenvalues(self, args, env):
        """eigenvalues(A): every eigenvalue with its multiplicity, ordered by real then imaginary part; rational entries."""
        a = self.exact_matrix(args, env, 'eigenvalues')
        if len(a) != len(a[0]):
            raise FlkError('eigenvalues needs a square matrix')
        try:
            found = checked(linalg.eigenvalues, a)
        except linalg.Refused as e:
            raise Inconclusive(str(e))
        out = []
        for re, im, r in found:
            if not r:
                out.append(self.to_mode(QC(re, im) if im else re))
                continue
            self.flags.add('BOUNDED')
            x = I(I.of(re - r).lo, I.of(re + r).hi)
            out.append(x if not im else CI(x, I(I.of(im - r).lo, I.of(im + r).hi)))
        return out

    def rank_interval(self, a):
        """Rank enclosure [rmin, rmax] from minors: rmin = largest k with a minor definitely
        non-zero; rmax = smallest k such that all (k+1)-minors are definitely zero, else full."""
        rows, cols = len(a), len(a[0])
        import itertools as it
        if all(isinstance(x, (int, Fraction)) or (isinstance(x, I) and x.lo == x.hi and math.isfinite(x.lo))
               for row in a for x in row):
            # point matrix: floats are exact rationals, so the rank is computed exactly
            save, self.mode = self.mode, 'exact'
            try:
                return self.b_rank([[x if not isinstance(x, I) else Fraction(x.lo) for x in row] for row in a])
            finally:
                self.mode = save
        rmin, rmax = 0, min(rows, cols)
        for k in range(1, min(rows, cols) + 1):
            some_nonzero, all_zero = False, True
            for rs in it.combinations(range(rows), k):
                for cs in it.combinations(range(cols), k):
                    sub = [[a[r][c] for c in cs] for r in rs]
                    dv = I.of(creal(self.b_det(sub)))
                    if dv.lo > 0 or dv.hi < 0:
                        some_nonzero = True
                    if not (dv.lo == 0 and dv.hi == 0):
                        all_zero = False
            if some_nonzero:
                rmin = k
            if all_zero:
                rmax = min(rmax, k - 1)
                break
        if rmin == rmax:
            return Fraction(rmin)
        return I(float(rmin), float(rmax))

    # ---------------------------------------------------------- complex helpers
    def b_re(self, z):
        if isinstance(z, (QC, CI)):
            return z.re
        return z

    def b_im(self, z):
        if isinstance(z, (QC, CI)):
            return z.im
        return self.num(0)

    def b_conj(self, z):
        if isinstance(z, QC):
            return creal(QC(z.re, -z.im))
        if isinstance(z, CI):
            return creal(CI(z.re, -z.im))
        return z

    def b_arg(self, z):
        if self.mode == 'exact':
            raise Inexact('arg')
        z = z if isinstance(z, CI) else CI(I.of(z), I(0.0))
        return self.carg(z)

    def b_cis(self, t):
        if self.mode == 'exact':
            if t == 0:
                return Fraction(1)
            raise Inexact('cis')
        T = I.of(t)
        return CI(iv.cos(T), iv.sin(T))

    # ---------------------------------------------------------- special forms
    def sp_cases(self, args, env):
        """cases(c1, v1, c2, v2, ..., default)"""
        if len(args) % 2 == 0:
            raise FlkError('cases needs pairs (condition, value) and a final default value')
        possible = []
        for k in range(0, len(args) - 1, 2):
            c = self.ev(args[k], env)
            if c is True:
                possible.append(args[k + 1])
                break
            if c is None:
                possible.append(args[k + 1])
        else:
            possible.append(args[-1])
        vals = [self.ev(p, env) for p in possible]
        if len(vals) == 1:
            return vals[0]
        if self.mode == 'exact':
            raise Inexact('undecided case')
        r = I.of(vals[0])
        for v in vals[1:]:
            r = r.hull(I.of(v))
        return r

    def smooth_ast(self, body):
        return symdiff.inline(body, self.defs, self.lets)

    def sp_deriv(self, args, env):
        """deriv(expr, x, at [, n]): refused where expr may have no derivative (corners, jumps, ends of the domain)."""
        return self.derivative(args, env, True)

    def sp_slope__(self, args, env):
        """The rules of differentiation without the guard: for finding candidates only."""
        return self.derivative(args, env, False)

    def sp_smooth(self, args, env):
        """smooth(value, *symdiff.breaks): value where the function is certainly smooth. While an
        unknown is still a range, value encloses the derivative wherever there is one."""
        from .converge import wide
        ranged = None
        for kind, group in enumerate(args[1:]):
            for u in group[1]:
                if kind == 5:
                    edge = self.unhandled()
                    try:
                        value = creal(self.ev(u, env))
                    except (NoValue, EmptyDomain, ZeroDivisionError, ValueError, OverflowError) as ex:
                        raise symdiff.NotDifferentiable('undefined original derivative body') from ex
                    if (self.unhandled() != edge or isinstance(value, I) and not math.isfinite(value.width)):
                        raise symdiff.NotDifferentiable('cannot establish the original derivative domain')
                    continue
                U = creal(self.ev(u, env))
                if isinstance(U, I):
                    lo, hi = U.lo, U.hi
                    ok = lo > 0 or hi < 0 if kind != 2 else math.ceil(lo) > hi if math.isfinite(lo) else False
                else:
                    lo = hi = Fraction(U)
                    ok = U != 0 if kind != 2 else lo.denominator != 1
                if kind in (0, 4) and hi < 0:
                    raise EmptyDomain('the function is not defined there')
                if not ok:
                    self.unsure = True
                    if ranged is None:
                        ranged = wide(self, ('list', list(args)), env)
                    if not ranged:
                        self.rough = True
                        raise Inconclusive('cannot prove that the derivative exists: a corner, a jump or the end of the domain')
        return self.ev(args[0], env)

    def derivative(self, args, env, guard):
        if len(args) not in (3, 4):
            raise FlkError('deriv(expr, x, at [, order])')
        body, xname = args[0], args[1]
        if xname[0] != 'name':
            raise FlkError('deriv: second argument must be a variable name')
        at = self.ev(args[2], env)
        n = self.as_int(self.ev(args[3], env)) if len(args) == 4 else 1
        if n < 0:
            raise Inconclusive('derivative order must be a nonnegative integer')
        e = _cached_d(self.defs, self.lets, body, xname[1], n, guard)
        env2 = dict(env)
        env2[xname[1]] = at
        if not guard or n != 1:
            return self.ev(e, env2)
        rough, unsure = self.rough, self.unsure
        try:
            return self.ev(e, env2)
        except Inconclusive as ex:
            from . import converge
            try:
                p = None if 'time limit' in str(ex) else converge.number(self, args[2], env)
            except (converge.Unknown, Inexact, Inconclusive):
                p = None
            v = self.slope_at(body, xname[1], p, env) if isinstance(p, Fraction) else None
            if v is None:
                raise
            if self.mode == 'exact':
                raise Inexact('derivative from its definition')
            self.rough, self.unsure = rough, unsure
            return v

    def slope_at(self, body, x, p, env):
        """The derivative at an exact point from its definition, the limit of (f(p + h) - f(p))/h from both
        sides: for joints and corners where both slopes agree. None where that cannot be proved."""
        from . import converge
        e, h = symdiff.inline(body, self.defs, self.lets), ('name', '_h')
        try:
            there = creal(self._child('exact', {}).ev(e, {**env, x: p}))
            if not isinstance(there, (int, Fraction)):
                return None
            q = symdiff.div(symdiff.sub(symdiff.subst(e, {x: symdiff.add(('num', p), h)}), ('num', Fraction(there))), h)
            save, self.mode = self.mode, 'interval'
            try:
                v = converge.limit(self, q, h[1], Fraction(0), 0, env)
            finally:
                self.mode = save
        except (Inexact, EmptyDomain, FlkError, converge.Unknown, ZeroDivisionError, OverflowError, TypeError, ValueError):
            return None
        except Inconclusive as ex:
            if 'time limit' in str(ex):
                raise
            return None
        self.flags.add('TESTED')
        return v if v.width < math.inf else None

    def sp_integral(self, args, env):
        """integral(expr, x, a, b): rigorous enclosure."""
        if len(args) != 4 or args[1][0] != 'name':
            raise FlkError('integral(expr, x, a, b)')
        x = args[1][1]
        if self.mode == 'exact':
            raise Inexact('integral')
        edge = self.unhandled()
        A, B = I.of(self.ev(args[2], env)), I.of(self.ev(args[3], env))
        if self.unhandled() > edge:
            raise Inconclusive('integral endpoint may be outside the domain')
        sign = 1
        if A.lo > B.hi:
            A, B, sign = B, A, -1
        elif not (A.hi <= B.lo):
            raise Inconclusive('integral limits overlap')
        body = _cached_d(self.defs, self.lets, args[0], x, 0)
        ends = (args[2], args[3]) if sign == 1 else (args[3], args[2])
        if math.isinf(A.lo) or math.isinf(B.hi):
            res = self.improper(args[0], body, x, ends, env)
        else:
            why = None
            try:
                res = I(-math.inf, math.inf) if self.blows_up(body, x, A, B, env) else self.integrate(body, x, A, B, env)
            except (EmptyDomain, Inconclusive) as ex:
                if 'time limit' in str(ex):
                    raise
                res, why = I(-math.inf, math.inf), ex
            if math.isnan(res.lo) or math.isnan(res.hi) or math.isinf(res.lo) or math.isinf(res.hi):
                try:
                    res = self.improper(args[0], body, x, ends, env)
                except Inconclusive as ex:
                    if why is None and 'time limit' not in str(ex):
                        # no value, but perhaps a bound on one side: "at least 1" can still rule an option out
                        res = self.integrate(body, x, A, B, env)
                        if res.lo > -math.inf or res.hi < math.inf:
                            self.flags.add('BOUNDED')
                            return res if sign == 1 else -res
                    if why is not None and 'diverges' not in str(ex) and 'time limit' not in str(ex):
                        raise why
                    raise
        self.flags.add('BOUNDED')
        return res if sign == 1 else -res

    def blows_up(self, body, x, A, B, env):
        """No finite enclosure beside one of the two ends?"""
        gap = (B.lo - A.hi) / 4096
        for X in (I(A.lo, A.hi + gap), I(B.lo - gap, B.hi)):
            try:
                v = I.of(self.ev(body, {**env, x: X}))
            except (EmptyDomain, Inconclusive):
                return False
            if not (math.isfinite(v.lo) and math.isfinite(v.hi)):
                return True
        return False

    def improper(self, body0, body, x, ends, env):
        """An integral with an infinite end or a singular point (quod/singular.py)."""
        from . import singular, converge
        try:
            return singular.integral(self, body0, x, ends, env, lambda l, r: self.integrate(body, x, l, r, env))
        except singular.Diverges:
            raise Inconclusive('the integral diverges')
        except (singular.Unsupported, singular.Smaller, converge.Unknown, EmptyDomain, OverflowError, ZeroDivisionError):
            raise Inconclusive('cannot find bounds for the integral: a singular point or an infinite range')

    def integrate(self, body, x, A, B, env):
        me = MemoEv(self)

        def at(expr, X):
            me.memo = {}  # one cache per evaluation point
            return I.of(me.ev(expr, {**env, x: X}))
        f = lambda X: at(body, X)
        smooth = not symdiff.has_nonsmooth(body)
        d1 = d2 = None
        if smooth:
            symdiff.SLOPES.update(self.ode_slopes())
            try:
                d1 = _cached_d({}, {}, body, x, 1)
                d2 = _cached_d({}, {}, body, x, 2)
            except symdiff.NotDifferentiable:
                d1 = d2 = None
            finally:
                symdiff.SLOPES.clear()
        f1 = (lambda X: at(d1, X)) if d1 is not None else None
        f2 = (lambda X: at(d2, X)) if d2 is not None else None

        def piece(l, r):
            h = I(r) - I(l)
            box = I(l, r)
            if f2 is not None:
                try:
                    m = l / 2 + r / 2
                    fm = f(I(m))
                    c = f2(box)
                    if not (math.isinf(c.lo) or math.isinf(c.hi)):
                        # Taylor at the float point m: f(m)h + f'(m) int(x-m) + int f''(xi)(x-m)^2/2
                        M = I(m)
                        lin = f1(M) * (((I(r) - M).ipow(2) - (I(l) - M).ipow(2)) / 2)
                        quad = ((I(r) - M).ipow(3) - (I(l) - M).ipow(3)) / 6
                        taylor = fm * h + lin + c * quad
                        if taylor.width <= 1e-3 * h.hi:
                            return taylor
                        # derivatives blow up here (an end point like sqrt at 0): the plain range
                        # is also an enclosure, so the intersection is
                        plain = f(box) * h
                        both = I(max(taylor.lo, plain.lo), min(taylor.hi, plain.hi))
                        return both if both.lo <= both.hi else plain
                except EmptyDomain:
                    pass
            try:
                return f(box) * h
            except EmptyDomain:
                raise Inconclusive('integrand undefined on part of the interval')

        # endpoint slivers
        total = I(0.0)
        lo, hi = A.hi, B.lo
        if A.width > 0:
            total = total + f(A) * I(0.0, A.width * (1 + 1e-15))
        if B.width > 0:
            total = total + f(B) * I(0.0, B.width * (1 + 1e-15))
        n0 = 32
        pts = [lo + (hi - lo) * k / n0 for k in range(n0)] + [hi]
        heap, done, cnt = [], [], 0
        strips = list(zip(pts, pts[1:]))
        if self.odes:
            strips.reverse()  # the far end first: one stored path then serves all other points
        for l, r in strips:
            v = piece(l, r)
            cnt += 1
            heapq.heappush(heap, (-v.width, cnt, l, r, v))
        wsum = sum(-h[0] for h in heap)
        scale = max(1.0, abs(sum(h[4].mid for h in heap)))
        budget = 6000 if smooth else 40000
        while heap and budget > 0:
            self.tick()
            if wsum < INT_TOL * scale:
                # the running sum loses digits when a wide piece leaves it: recompute before stopping
                wsum = sum(-h[0] for h in heap) + sum(v.width for v in done)
                scale = max(1.0, abs(sum(h[4].mid for h in heap) + sum(v.mid for v in done)))
                if wsum < INT_TOL * scale or not any(-h[0] > 1e-13 * (INT_TOL / 1e-9) * scale for h in heap):
                    break
            negw, _, l, r, v = heapq.heappop(heap)
            m = l / 2 + r / 2
            if not (l < m < r):
                done.append(v)
                wsum -= v.width
                continue
            a, b = piece(l, m), piece(m, r)
            budget -= 2
            if a.width + b.width > 0.9 * v.width and v.width < 1e-6 * (INT_TOL / 1e-9) * scale:
                done.append(v)  # no longer improving: width comes from the parameters
                wsum -= v.width
                continue
            wsum += a.width + b.width - v.width
            for c, (cl, cr) in ((a, (l, m)), (b, (m, r))):
                cnt += 1
                heapq.heappush(heap, (-c.width, cnt, cl, cr, c))
        pieces = [(0, 0, h[4]) for h in heap] + [(0, 0, v) for v in done]
        for p in pieces:
            total = total + p[2]
        INT_DONE[0] += 1
        return total

    def sp_limit(self, args, env):
        """limit(expr, x, a [, side]) with side 1 (right) or -1 (left). Refused unless the limit can be proved. TESTED."""
        from . import converge
        if len(args) not in (3, 4) or args[1][0] != 'name':
            raise FlkError('limit(expr, x, a [, side])')
        save = self.mode
        self.mode = 'interval'
        try:
            a = I.of(self.ev(args[2], env))
            side = self.as_int(self.ev(args[3], env)) if len(args) == 4 else 0
            if len(args) == 4 and side not in (1, -1):  # branch review G1: a side is 1 (right) or -1 (left)
                raise FlkError('the side of a limit is 1 (from the right) or -1 (from the left), not %s' % side)
            if a.hi == math.inf or a.lo == -math.inf:
                a = math.inf if a.hi == math.inf else -math.inf
            else:
                a = converge.number(self, args[2], env)
            self.flags.add('TESTED')
            r = converge.limit(self, args[0], args[1][1], a, side, env)
            v = I.of(r)
            if math.isinf(v.lo) or math.isinf(v.hi):
                raise Inconclusive('no finite limit: the values grow without bound')
            return r
        except (converge.Unknown, Inconclusive) as ex:
            if isinstance(ex, Inconclusive) and str(ex) != 'cannot prove that the limit exists':
                raise
            from . import claims
            if isinstance(a, Fraction) or isinstance(a, I) and a.lo == a.hi and math.isfinite(a.lo):
                p = a if isinstance(a, Fraction) else Fraction(a.lo)
                sides = (side,) if side else (1, -1)
                got = claims.constant_near(self, args[0], args[1][1], p, sides, env)
                if got and len(set(got.values())) == 1:
                    return next(iter(got.values()))  # provably constant near the point (still TESTED, as every limit)
            raise Inconclusive('cannot prove that the limit exists')
        finally:
            self.mode = save

    def sp_limseq(self, args, env):
        """limseq(expr, n): limit of a sequence as n -> infinity. Refused unless it can be proved for real n. TESTED."""
        from . import recur
        if args[1][0] == 'name':
            closed = recur.substitute(self, args[0], args[1][1])  # a first-order recursion: its exact closed form (quod/recur.py)
            if closed is not None:
                return self.sp_limit([closed, args[1], ('name', 'inf')], env)
        return self.sp_limit([args[0], args[1], ('name', 'inf')], env)

    def sp_suminf(self, args, env):
        """suminf(expr, k, a): sum_{k>=a} expr. Exact for polynomials times powers r^k, proved error bars where such terms bound expr; else refused."""
        from . import converge
        a = self.as_int(self.ev(args[2], env))
        if self.mode == 'exact':
            e = converge.inlined(self, args[0])
            try:
                v = converge.closed(converge.terms(self, e, args[1][1], env), a, converge.wide(self, e, env))
            except (converge.Unknown, OverflowError):
                from . import periodic  # floor, ceil, mod and short sums inside: split k by its residue (quod/periodic.py)
                e2 = periodic.split(e, args[1][1], a)
                if e2 is None:
                    raise Inexact('suminf')
                try:
                    v = Fraction(0)
                    for term in e2:
                        part = converge.closed(converge.terms(self, term, args[1][1], env), 0, False)
                        if not isinstance(part, Fraction):
                            raise Inexact('suminf')
                        v += part
                except (converge.Unknown, OverflowError, EmptyDomain):
                    raise Inexact('suminf')
            if not isinstance(v, Fraction):
                raise Inexact('suminf')
            return v
        self.tick()
        self.flags.add('BOUNDED')
        return I.of(converge.series(self, args[0], args[1][1], a, env))

    def sp_identity(self, args, env):
        """identity(lhs, rhs, x [, lo, hi]): is lhs = rhs at every x with lo < x < hi (without lo, hi: at every real x)? true is a proof, false has a counterexample, anything else is refused. With a condition, identity(cond, x1, ..., xk): cond holds at 40 sample points, TESTED. With one number, identity(n): the identity matrix."""
        from . import claims
        if len(args) == 1 and args[0][0] not in ('cmp', 'and', 'or', 'not'):
            return self.b_identity(self.ev(args[0], env))
        if claims.two_sides(args, env, self.defs, self.lets):
            return claims.identity(self, args, env)
        cond, names = args[0], [a[1] for a in args[1:]]
        save = self.mode
        self.mode = 'interval'
        try:
            import random
            rnd = random.Random(12345)
            undecided = False
            seen = 0
            for t in range(60):
                env2 = dict(env)
                far = t >= 40  # farther out only a definite counterexample counts
                for nme in names:
                    env2[nme] = I(rnd.uniform(-2, 2) * (1 if not far else 5 if t < 50 else 50))
                try:
                    c = self.ev(cond, env2)
                except EmptyDomain:
                    continue
                except (Inconclusive, OverflowError, ZeroDivisionError):
                    if not far:
                        raise
                    continue
                if c is False:
                    return False  # a definite counterexample: sound
                if far:
                    continue
                seen += 1
                if c is None and cond[0] == 'cmp' and cond[1] == ['=']:
                    l = I.of(creal(self.ev(cond[2][0], env2)))
                    r = I.of(creal(self.ev(cond[2][1], env2)))
                    big = max(1.0, abs(l.mid), abs(r.mid))
                    if l.width < 1e-8 * big and r.width < 1e-8 * big and abs(l.mid - r.mid) < 1e-8 * big:
                        continue  # numerically equal at a point: TESTED evidence only
                if c is not True:
                    undecided = True
            if undecided or not seen:
                return None
            self.flags.add('TESTED')
            return True
        finally:
            self.mode = save

    def sp_antiderivative(self, args, env):
        """antiderivative(F, f, x [, lo, hi]): is F' = f at every x with lo < x < hi (without lo, hi: at every real x)? true is a proof, false has a counterexample, anything else is refused."""
        from . import claims
        return claims.antiderivative(self, args, env)

    def sp_substitution(self, args, env):
        """substitution(u, integral(f, x, a, b), integral(g, t, c, d)): does t = u(x) turn the first integral into the second, with its limits (or x = u(t) the second into the first)? true is a proof (TESTED if a limit of u needs one), false has a counterexample, anything else is refused."""
        from . import claims
        return claims.substitution(self, args, env)

    def sp_telescope(self, args, env):
        """telescope(F, term, k [, a]): is F(k+1) - F(k) = term for every whole number k >= a (without a: k >= 1)? true is a proof, false has a counterexample, anything else is refused."""
        from . import claims
        return claims.telescope(self, args, env)

    def sp_closed_form(self, args, env):
        """closed_form(value, expr [, distance]): is value = expr (with distance: |value - expr| <= distance)? Equality is true by exact arithmetic or exact rules only, false if the proved enclosures are apart; enclosures that overlap are refused, and so are values that rest on samples."""
        from . import claims
        return claims.closed_form(self, args, env)

    def known_rational(self, e, env):
        save = self.mode
        self.mode = 'exact'
        try:
            v = self.ev(e, env)
        except Inexact:
            v = None
        finally:
            self.mode = save
        if isinstance(v, bool) or not isinstance(v, (int, Fraction)):
            raise FlkError('coeffs: start and step must be exactly known rational numbers')
        return Fraction(v)

    def sp_coeffs(self, args, env):
        """coeffs(expr, x, deg [, x0, step]): coefficients c0..c_deg of expr as a polynomial in x,
        EXACT for a polynomial with rational coefficients; else TESTED, by interpolation at deg+1 points and checked at 3 more points."""
        if len(args) not in (3, 5) or args[1][0] != 'name':
            raise FlkError('coeffs(expr, x, deg [, x0, step])')
        if not self.poly:
            c = self.coeffs_exact(args, env, self.as_int(self.ev(args[2], env)))
            if c is not None:
                return c if self.mode == 'exact' else [I.of(q) for q in c]
        return self.coeffs_by_points(args, env)

    def coeffs_exact(self, args, env, n):
        """The coefficients as rational numbers, or None if this way does not reach them."""
        from . import polys
        if len(args) == 5 and self.known_rational(args[4], env) == 0:
            return None
        before = set(self.flags)
        try:
            c = polys.coefficients(self, args[0], args[1][1], env)
        except (FlkError, Inconclusive, EmptyDomain, ZeroDivisionError) as ex:
            if 'time limit' in str(ex):
                raise
            c = None
        if c is None or len(c) > n + 1:
            self.flags.clear()
            self.flags |= before
            return None
        return c + [Fraction(0)] * (n + 1 - len(c))

    def coeffs_by_points(self, args, env):
        x = args[1][1]
        save = self.mode
        self.mode = 'interval'
        try:
            n = self.as_int(self.ev(args[2], env))
            x0, st = (Fraction(2), Fraction(1)) if len(args) == 3 else (self.known_rational(a, env) for a in args[3:])
            if st == 0:
                raise FlkError('coeffs: the step must not be 0')
            pts = [x0 + k * st for k in range(n + 4)]
            val = lambda p: I.of(creal(self.ev(args[0], {**env, x: I.of(p)})))
            ys = [val(p) for p in pts[:n + 1]]
            # Newton divided differences
            dd = list(ys)
            for j in range(1, n + 1):
                for i in range(n, j - 1, -1):
                    dd[i] = (dd[i] - dd[i - 1]) / I.of(pts[i] - pts[i - j])
            # expand to monomial coefficients
            c = [I(0.0)] * (n + 1)
            for i in range(n, -1, -1):
                # c = c * (x - pts[i]) + dd[i]
                newc = [I(0.0)] * (n + 1)
                for k in range(n + 1):
                    if k + 1 <= n:
                        newc[k + 1] = newc[k + 1] + c[k]
                    newc[k] = newc[k] - c[k] * I.of(pts[i])
                newc[0] = newc[0] + dd[i]
                c = newc
            checked = 0
            for p in pts[n + 1:] + [x0 - st * Fraction(7, 3), x0 + st * (n + Fraction(29, 7)), x0 - st * Fraction(41, 9)]:
                pv = I(0.0)
                for k in range(n, -1, -1):
                    pv = pv * I.of(p) + c[k]
                try:
                    yv = val(p)
                except (EmptyDomain, TypeError):
                    continue  # not real there: no evidence
                checked += 1
                big = max(1.0, abs(yv.mid))
                if abs(pv.mid - yv.mid) > 1e-6 * big + pv.width + yv.width:
                    raise FlkError('coeffs: expression is not a polynomial of degree <= %d' % n)
            if checked < 3:
                raise Inconclusive('coeffs: the expression has a value at too few points to check that it is a polynomial')
            self.flags.add('TESTED')
            return c
        finally:
            self.mode = save

    def sp_roots(self, args, env):
        """roots(expr, x [, lo, hi]): the real roots of expr = 0 (rigorous exclusion, one root per
        cluster assumed: TESTED). Default domain: all reals."""
        if len(args) not in (2, 4) or args[1][0] != 'name':
            raise FlkError('roots(expr, x [, lo, hi])')
        x = args[1][1]
        return self.root_list(args[0], x, args[2:] if len(args) == 4 else None, env)

    def sp_countroots(self, args, env):
        """countroots(expr, x [, lo, hi]): how many different real roots the polynomial has in the closed [lo, hi] (default: all of R). EXACT."""
        return polys.run(self, 'countroots', args, env)

    def sp_countroots_mult(self, args, env):
        """countroots_mult(expr, x [, lo, hi]): the same, a double root counted twice. EXACT."""
        return polys.run(self, 'countroots_mult', args, env)

    def sp_unitcircle(self, args, env):
        """unitcircle(expr, z): [inside, on, outside], the numbers of complex roots with |z| < 1, = 1, > 1, with multiplicity. EXACT."""
        return polys.run(self, 'unitcircle', args, env)

    def sp_boxroots(self, args, env):
        """boxroots(expr, z, x0, x1, y0, y1): how many complex roots, with multiplicity, lie in x0 < re(z) < x1, y0 < im(z) < y1. EXACT."""
        return polys.run(self, 'boxroots', args, env)

    def sp_realroots(self, args, env):
        """realroots(expr, x [, width]): every different real root of the polynomial, ascending. A rational root found exactly is EXACT, the others BOUNDED."""
        return polys.run(self, 'realroots', args, env)

    def sp_maxrealroot(self, args, env):
        """maxrealroot(expr, x [, width]): the largest real root of the polynomial. EXACT or BOUNDED."""
        return polys.run(self, 'maxrealroot', args, env)

    def sp_complexroots(self, args, env):
        """complexroots(expr, z [, radius]): [re, im, r] for every different complex root; re and im are BOUNDED to within r. Their number is EXACT."""
        return polys.run(self, 'complexroots', args, env)

    def sp_mahler(self, args, env):
        """mahler(expr, z [, tol]): the Mahler measure, |leading coefficient| times the product of max(1, |root|). EXACT if all roots are 0 or on the unit circle by a cyclotomic factorisation, else BOUNDED."""
        return polys.run(self, 'mahler', args, env)

    def sp_cyclotomic(self, args, env):
        """cyclotomic(expr, z): [[[n, m], ...], k, cofactor]: expr = z^k * cofactor * product of Phi_n(z)^m; cofactor is a list of coefficients, lowest degree first. EXACT."""
        return polys.run(self, 'cyclotomic', args, env)

    def sp_tracepoly(self, args, env):
        """tracepoly(expr, z): the coefficients of T, lowest degree first, with expr = z^n * T(z + 1/z), for a palindromic polynomial of degree 2n. EXACT."""
        return polys.run(self, 'tracepoly', args, env)

    def sp_classify(self, args, env):
        """classify(expr, z [, width]): [class, number] of a monic integer polynomial: "CYCLOTOMIC", "SALEM", "PISOT" or "NEITHER"; the Salem or Pisot number only for these two."""
        return polys.run(self, 'classify', args, env)

    def sp_powersums(self, args, env):
        """powersums(expr, x, k): [S1, ..., Sk], Sj the sum of the j-th powers of the complex roots, with multiplicity. EXACT."""
        return polys.run(self, 'powersums', args, env)

    def sp_series(self, args, env):
        """series(expr, k, a [, tol]): sum_{k>=a} expr, also for slowly converging and alternating sums; expr is made of k, rational numbers, + - * / ^, fact, exp, ln and e. BOUNDED."""
        return polys.series(self, args, env)

    def root_list(self, body, x, bounds, env):
        from .solve import Solver, Var
        from .converge import wide
        if wide(self, body, env):
            raise Inconclusive('the roots depend on an unknown that is still a range')
        save = self.mode
        self.mode = 'interval'
        try:
            lo, hi = -math.inf, math.inf
            if bounds:
                lo = I.of(self.ev(bounds[0], env)).lo
                hi = I.of(self.ev(bounds[1], env)).hi
            # bind outer environment values as constants
            consts = {k: v for k, v in env.items() if k != x}
            lets = dict(self.lets)
            mk = lambda m: self._child(m, consts)
            # A root search probes boxes outside the function's domain.
            # Charge only its search, never the caller's bounds or siblings.
            edge = self.unhandled()
            sol = Solver(mk, [Var(x, 'real', lo, hi)], [('cmp', ['='], [body, ('num', Fraction(0))])])
            pts = sorted((d[x] for d in sol.solutions()), key=lambda v: v.mid)
            self.handled += self.unhandled() - edge
            self.flags.add('TESTED')
            return pts
        finally:
            self.mode = save

    def _child(self, mode, consts):
        e = Ev(self.defs, {**self.lets, **{k: ('const', v) for k, v in consts.items()}}, self.odes, self.deadline, mode)
        e.flags = self.flags
        return e

    def sp_localmaxima(self, args, env):
        """localmaxima(f [, lo, hi]): points where f' changes sign + to -. TESTED."""
        return self.extrema(args, env, 1)

    def sp_localminima(self, args, env):
        """localminima(f [, lo, hi]): points where f' changes sign - to +. TESTED."""
        return self.extrema(args, env, -1)

    def extrema(self, args, env, kind):
        """localmaxima(f [, lo, hi]) / localminima(...): critical points of the one-variable
        function f where f' changes sign (+ to - for a maximum). TESTED."""
        if len(args) not in (1, 3) or args[0][0] != 'name' or args[0][1] not in self.defs:
            raise FlkError('localmaxima(f [, lo, hi]) with f a defined function of one variable')
        f = args[0][1]
        if _jumps(symdiff.inline(('call', f, [('name', '__x')]), self.defs, self.lets)):
            raise Inconclusive('cannot find the extreme points: the function may jump')  # the slopes beside a jump say nothing
        u = ('name', '__u')
        fp = ('call', 'deriv', [('call', f, [u]), u, ('name', '__x')])
        x, bounds = ('name', '__x'), args[1:] if len(args) == 3 else None
        pts = self.root_list(('call', 'slope__', fp[2]), '__x', bounds, env)
        inside, nonzero, steps, poles, logs = symdiff.breaks(symdiff.inline(('call', f, [x]), self.defs, self.lets), '__x')
        if steps:
            raise Inconclusive('cannot find the extreme points: the slope has jumps')
        for corner in inside + nonzero:  # f' may change sign there without being 0
            pts += [r for r in self.root_list(corner, '__x', bounds, env)
                    if all(max(r.lo, q.lo) - min(r.hi, q.hi) > 1e-9 * max(1.0, abs(r.mid)) for q in pts)]
        pts.sort(key=lambda r: r.mid)
        out = []
        save = self.mode
        self.mode = 'interval'
        try:
            todo = [(r, min([1e-3] + [abs(r.mid - q.mid) / 3 for j, q in enumerate(pts) if j != k]), 0) for k, r in enumerate(pts)]
            while todo:
                r, h, tries = todo.pop(0)
                try:
                    left = I.of(creal(self.ev(fp, {**env, '__x': I(r.mid - h)})))
                    right = I.of(creal(self.ev(fp, {**env, '__x': I(r.mid + h)})))
                    here = [I.of(creal(self.ev(p, {**env, '__x': r}))) for p in poles + logs]
                except EmptyDomain:
                    if tries < 60:  # maybe the end of the domain is just near: look closer
                        todo.append((r, h / 4, tries + 1))
                        continue
                    continue  # no value on one side, however near: an end of the domain, f' does not change sign there
                if any(p.lo <= 0 <= p.hi for p in here):
                    continue  # a pole
                if left.lo <= 0 <= left.hi or right.lo <= 0 <= right.hi:
                    raise Inconclusive('cannot decide the sign of the derivative beside x = %.10g' % r.mid)
                if kind == 1 and left.lo > 0 and right.hi < 0:
                    out.append(r)
                if kind == -1 and left.hi < 0 and right.lo > 0:
                    out.append(r)
        finally:
            self.mode = save
        self.flags.add('TESTED')
        return sorted(out, key=lambda r: r.mid)

    def sp_area2(self, args, env):
        """area2(cond, x, a, b, y, c, d): rigorous area of {(x,y) in box | cond}."""
        if len(args) != 7 or args[1][0] != 'name' or args[4][0] != 'name':
            raise FlkError('area2(cond, x, a, b, y, c, d)')
        if self.mode == 'exact':
            raise Inexact('area2')
        cond, xn, yn = args[0], args[1][1], args[4][1]
        a, b = I.of(self.ev(args[2], env)), I.of(self.ev(args[3], env))
        c, d = I.of(self.ev(args[5], env)), I.of(self.ev(args[6], env))
        if xn == yn:
            raise FlkError('area2 needs two distinct coordinates')
        if not all(math.isfinite(v.lo) and math.isfinite(v.hi) for v in (a, b, c, d)):
            raise Inconclusive('area2 needs finite bounds')
        if a.hi > b.lo or c.hi > d.lo:
            raise Inconclusive('area2 needs proved ordered endpoints')
        from . import sections
        full = symdiff.inline(cond, self.defs, self.lets)
        # Never drop a constant with no finite real value while extracting coefficients.
        def check_constants(e):
            if e[0] in ('and', 'or', 'not'):
                for t in e[1:]:
                    check_constants(t)
            elif e[0] == 'cmp':
                for t in e[2]:
                    check_constants(t)
            elif not (symdiff.free_in(e, xn) or symdiff.free_in(e, yn)):
                v = I.of(creal(self.ev(e, env)))
                if not (math.isfinite(v.lo) and math.isfinite(v.hi)):
                    raise Inconclusive('area2 needs finite real coefficients')
            elif e[0] == 'bin':
                check_constants(e[2])
                check_constants(e[3])
                if e[1] == '/' and not (symdiff.free_in(e[3], xn) or symdiff.free_in(e[3], yn)):
                    v = I.of(creal(self.ev(e[3], env)))
                    if v.lo <= 0 <= v.hi:
                        raise Inconclusive('area2 denominator may vanish')
            elif e[0] == 'neg':
                check_constants(e[1])
            elif e[0] == 'call':
                for t in e[2]:
                    check_constants(t)
        check_constants(full)
        for one, other in (((xn, a, b), (yn, c, d)), ((yn, c, d), (xn, a, b))):
            if a.hi < b.lo and c.hi < d.lo and all(math.isfinite(v.lo) and math.isfinite(v.hi) for v in (a, b, c, d)):
                try:
                    v = sections.area(self, full, *one, *other, env)
                except (sections.No, EmptyDomain, Inconclusive, Inexact, TypeError) as ex:
                    if 'time limit' in str(ex):
                        raise
                    continue
                self.flags.add('BOUNDED')
                return v
        # Count only the common rectangle. The rest contributes at most the fringe area.
        boxes = [(a.hi, b.lo, c.hi, d.lo)] if a.hi < b.lo and c.hi < d.lo else []
        outer = (I(b.hi) - I(a.lo)) * (I(d.hi) - I(c.lo))
        core = (I(b.lo) - I(a.hi)) * (I(d.lo) - I(c.hi))
        inner, undecided = I(0.0), [I(0.0, max(0.0, (outer - core).hi))]
        budget = 400000
        target = 2e-3 * (b.hi - a.lo) * (d.hi - c.lo)
        roots = {}

        def holds(c, here):
            """A comparison does not hold where a side has no real value."""
            if c[0] in ('and', 'or'):
                u, v = holds(c[1], here), holds(c[2], here)
                if u is None or v is None:
                    return None
                return (u or v) if c[0] == 'or' else (u and v)
            if c[0] != 'cmp':
                r = self.ev(c, here)
                if r is not True and r is not False and r is not None:
                    raise FlkError('area2 needs a Boolean condition')
                return r
            if id(c) not in roots:
                full = symdiff.inline(c, self.defs, self.lets)
                roots[id(c)] = [u for n in (xn, yn) for k, us in enumerate(symdiff.breaks(full, n)) if k in (0, 4) for u in us]
            sure = True
            for u in roots[id(c)]:
                U = I.of(creal(self.ev(u, here)))
                if U.hi < 0:
                    raise EmptyDomain('undefined operand in area condition')
                sure = sure and U.lo >= 0
            edge = iv.brink[0]
            r = self.ev(c, here)
            return r if sure and edge == iv.brink[0] else None
        while boxes:
            budget -= 1
            if budget < 0:
                raise Inconclusive('area2 budget exhausted')
            self.tick()
            x0, x1, y0, y1 = boxes.pop()
            try:
                r = holds(cond, {**env, xn: I(x0, x1), yn: I(y0, y1)})
            except EmptyDomain:
                continue
            ar = (I(x1) - I(x0)) * (I(y1) - I(y0))
            if r is True:
                inner = inner + ar
            elif r is None:
                if ar.hi < target / 4000:
                    undecided.append(ar)
                else:
                    xm, ym = x0 / 2 + x1 / 2, y0 / 2 + y1 / 2
                    boxes.extend([(x0, xm, y0, ym), (xm, x1, y0, ym), (x0, xm, ym, y1), (xm, x1, ym, y1)])
        und = I(0.0)
        for u in undecided:
            und = und + u
        self.flags.add('BOUNDED')
        return I(inner.lo, (inner + und).hi)

    def b_require(self, cond, value):
        if cond is True:
            return value
        if cond is None:
            raise Inconclusive('a required condition could not be decided')
        raise NoValue('a required condition is false')

    # ---------------------------------------------------------- ODEs
    def ode_value(self, f, vals):
        name, _, slope = f.partition('#')  # y#1 is the slope of a second-order solution (made by ode_slopes)
        return self.odes[name].over(self, I.of(vals[0]), 1 if slope else 0)

    def ode_slopes(self):
        """What the equations themselves say about the derivatives of their solutions."""
        out = {}
        for name, spec in self.odes.items():
            rhs = symdiff.inline(spec.rhs, self.defs, self.lets)
            value, slope = name, name + '#1'

            def by_equation(u, spec=spec, rhs=rhs, value=value, slope=slope):
                return symdiff.subst(rhs, {spec.var: u, value: ('call', value, [u]), value + "'": ('call', slope, [u])})
            if spec.order == 1:
                out[value] = by_equation
            else:
                out[value] = lambda u, slope=slope: ('call', slope, [u])
                out[slope] = by_equation
        return out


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


def _simplest_in(X, maxden):
    """Simplest fraction (smallest denominator) inside the closed interval X."""
    if math.isinf(X.lo) or math.isinf(X.hi):
        return None
    lo, hi = Fraction(X.lo), Fraction(X.hi)
    for d in range(1, 2000):
        n = math.ceil(lo * d)
        if Fraction(n, d) <= hi:
            return Fraction(n, d)
    # Stern-Brocot via continued fractions of the midpoint
    m = (lo + hi) / 2
    q = m.limit_denominator(maxden)
    return q if lo <= q <= hi else None


class MemoEv(Ev):
    """An evaluator that computes each shared sub-expression once per environment.
    Symbolic derivatives share subtrees by reference, so this removes their repeated work."""

    def __init__(self, parent):
        Ev.__init__(self, parent.defs, parent.lets, parent.odes, parent.deadline, parent.mode)
        self.flags = parent.flags
        self.letcache = parent.letcache
        self.memo = {}

    def ev(self, e, env):
        if type(e) is tuple and e[0] in ('bin', 'call', 'neg'):
            k = (id(e), id(env))
            hit = self.memo.get(k)
            if hit is not None and hit[0] is e and hit[1] is env:
                return hit[2]
            v = Ev.ev(self, e, env)
            self.memo[k] = (e, env, v)  # holding e and env keeps their ids from being reused
            return v
        return Ev.ev(self, e, env)


from . import polys  # noqa: E402  (it needs the names above)
