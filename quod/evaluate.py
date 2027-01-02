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
from . import symdiff, polys
from ._eval_arithmetic import _Arithmetic
from ._eval_operators import _Operators, _jumps
# Keep the traditional imports from quod.evaluate available to callers.
from ._eval_values import (
    Inexact, Inconclusive, FlkError, NoValue, NOWHERE, Refuted, QC, CI,
    is_num, is_real_exact, is_matrix, czero, rational_matrix, creal,
    _conjuncts, _names, _exact_power, _iroot, _exact_log,
)


INT_TOL = 1e-9  # the default is exactly the old constant, so decided answers take the same path
INT_DONE = [0]  # integrals finished by integrate, counted for the refining loop
# relative width at which integrate stops; program.compute lowers it for an undecided comparison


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


def checked(fn, *args):
    """A result of quod/linalg.py, which has passed its re-check; None if python-flint is missing."""
    try:
        return fn(*args)
    except linalg.CheckFailed as e:
        raise Inconclusive('linear algebra: the re-check of %s failed' % e)


_DEPS = {}


def _called(name, defs):
    """A user body to scan, '' for a built-in, None for an unresolved call."""
    base = name.rstrip("'")
    if base in defs:
        return base
    if name == base and (name in Ev.SPECIAL or hasattr(Ev, 'b_' + name)):
        return ''
    return None


def _let_deps(n, lets, defs, *, freezing=False):
    """Every name the let may read, through other lets and function bodies (over-approximated).
    None means 'unknown' (do not cache)."""
    key = (id(lets), id(defs), n, freezing)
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
            return None
        found = set()
        _names(body, found)
        for x in found:
            if x.startswith('()'):
                # These calls can record a refusal or warning for the reading.
                # A speculative solver probe must leave them to the live branch.
                if freezing and x in ('()realroots', '()countroots', '()countroots_mult'):
                    return None
                called = _called(x[2:], defs)
                if called is None:
                    return None
                if called:
                    todo.append(('def', called))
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
            return None
        params, body = d
        found = set()
        _names(body, found)
        for x in found:
            if x.startswith('()'):
                called = _called(x[2:], defs)
                if called is None:
                    return None
                if called:
                    todo.append(called)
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
    # A root's comparisons use its exact value, arithmetic uses its enclosure.
    if type(v) is polys.Known and isinstance(getattr(v, 'exact', None), Fraction):
        return ('known', v.exact, v.lo, v.hi)
    if type(v) is I and v.lo == v.hi and math.isfinite(v.lo):
        return ('I', v.lo, v.hi)
    if isinstance(v, str):
        return ('s', v)
    if isinstance(v, list):
        ks = [_memo_key(x) for x in v]
        return None if any(k is None for k in ks) else ('l',) + tuple(ks)
    return None


def _has_enclosure(v):
    return isinstance(v, (I, CI)) or isinstance(v, list) and any(_has_enclosure(x) for x in v)


BINDERS_E01 = frozenset({'integral', 'limit', 'suminf', 'series', 'limseq', 'deriv', 'smooth', 'area2', 'identity'})


class Ev(_Arithmetic, _Operators):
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
                if not 0 <= k < len(base):
                    raise IndexError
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

    # ---------------------------------------------------------- calls
    SPECIAL = {'integral', 'deriv', 'slope__', 'smooth', 'limit', 'suminf', 'limseq', 'cases', 'identity', 'area2', 'coeffs',
               'roots', 'localmaxima', 'localminima', 'countroots', 'countroots_mult', 'unitcircle', 'boxroots',
               'realroots', 'maxrealroot', 'complexroots', 'mahler', 'cyclotomic', 'tracepoly', 'classify', 'powersums',
               'series', 'eigenvalues', 'nullspace', 'antiderivative', 'substitution', 'telescope', 'closed_form'}
    poly = False  # is a variable bound to a polynomial just now (quod/polys.py)?

    def _local_binders(self, f, args):
        # Inline routines expand global lets. Give colliding local coordinates
        # unspellable names first, without changing evaluation points or limits.
        pos = symdiff._binder_positions(('call', f, args), self.defs)
        rename = {}
        for k in pos:
            if args[k][0] == 'name' and args[k][1] in self.lets:
                rename[args[k][1]] = ('name', '@local_%d_%d' % (id(args), k))
        if not rename:
            return args
        out = list(args)
        bodies = (0, 1) if f == 'identity' and pos == [2] else symdiff.BODIES.get(f, (0,))
        for k in bodies:
            out[k] = symdiff.subst(args[k], rename, self.defs)
        for k in pos:
            out[k] = rename.get(args[k][1], args[k])
        return out

    def call(self, f, args, env):
        if f.endswith("'") and f.rstrip("'") in self.defs and len(args) == 1:
            pc = symdiff.prime_call(('call', f, args))
            return self.call(pc[1], pc[2], env)
        helper = f in self.defs and f in symdiff.BINDERS
        if self.poly and not helper:
            polys.check_call(self, f, args, env)
        if f in self.SPECIAL and not helper:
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

    # ---------------------------------------------------------- special forms
    def sp_cases(self, args, env):
        """cases(c1, v1, c2, v2, ..., default)"""
        if len(args) % 2 == 0:
            raise FlkError('cases needs pairs (condition, value) and a final default value')
        possible = []
        for k in range(0, len(args) - 1, 2):
            if self.mode == 'interval' and symdiff.rational_condition(args[k]):
                # A retry for the value must not blur an exact branch decision.
                # Keep the exact probe separate from interval memoization.
                c = Ev(deadline=self.deadline).ev(args[k], {})
            else:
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
                if isinstance(U, polys.Poly):
                    # A formal variable has no point value for a domain check.
                    raise FlkError('the derivative domain depends on the polynomial variable')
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

    def sp_roots(self, args, env):
        """roots(expr, x [, lo, hi]): the real roots of expr = 0 (rigorous exclusion, one root per
        cluster assumed: TESTED). Default domain: all reals."""
        if len(args) not in (2, 4) or args[1][0] != 'name':
            raise FlkError('roots(expr, x [, lo, hi])')
        x = args[1][1]
        return self.root_list(args[0], x, args[2:] if len(args) == 4 else None, env)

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
