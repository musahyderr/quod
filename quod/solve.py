"""Untrusted search with rigorous exclusion over declared unknowns.

Continuous unknowns are explored by interval branch and bound. A box is thrown
away only when some `given` is *definitely* false on the whole box, so the
surviving boxes always contain every solution (soundness modulo AX-LIBM).
Integer unknowns are enumerated exhaustively.

Infinite domains are split into pieces with log-scale maps x = base +/- e^u,
u in [-T, T]. What lies beyond (|x - base| < e^-T or > e^T) is a "tail" that is
checked once; if a tail cannot be excluded the result is downgraded to TESTED.
"""
import math
from fractions import Fraction
import heapq
import itertools
from .interval import I, EmptyDomain, brink
from .evaluate import Inexact, Inconclusive, FlkError, NoValue, NOWHERE, Refuted, creal, QC, CI
from . import symdiff, certify, checkpoint

BUDGET = 60000


def _affine(ast, name):
    """(a, b) with ast = a*name + b exactly, for an expression built from numbers, `name`, + - * and division by a
    number; None for anything else"""
    k = ast[0] if isinstance(ast, tuple) else None
    if k == 'num':
        return Fraction(0), Fraction(ast[1])
    if k == 'name':
        return (Fraction(1), Fraction(0)) if ast[1] == name else None
    if k == 'neg':
        r = _affine(ast[1], name)
        return None if r is None else (-r[0], -r[1])
    if k == 'bin' and ast[1] in '+-*/':
        a, b = _affine(ast[2], name), _affine(ast[3], name)
        if a is None or b is None:
            return None
        if ast[1] in '+-':
            s = 1 if ast[1] == '+' else -1
            return a[0] + s * b[0], a[1] + s * b[1]
        if ast[1] == '*':
            if a[0] and b[0]:
                return None
            return a[0] * b[1] + b[0] * a[1], a[1] * b[1]
        if b[0] or not b[1]:
            return None
        return a[0] / b[1], a[1] / b[1]
    return None


def _linear_roots(conds, name):
    """the exact solutions of the equations among `conds` that are linear in `name` alone"""
    out = set()
    for c in conds:
        if isinstance(c, tuple) and c[0] == 'cmp' and len(c[1]) == 1 and c[1][0] in ('=', '=='):
            a, b = _affine(c[2][0], name), _affine(c[2][1], name)
            if a is not None and b is not None and a[0] != b[0]:
                out.add((b[1] - a[1]) / (a[0] - b[0]))
    return out
BLOCK_MIN = 64      # integer searches smaller than this are counted one by one
BLOCK_SHARE = 16    # blocks are given up after one check per this many assignments: then counted one by one
BLOCK_FNS = frozenset({'exp', 'sin', 'cos', 'atan', 'cbrt'})  # defined and continuous on all real numbers
T = 40.0


def _wid(lo, hi, n=6):
    for _ in range(n):
        lo = math.nextafter(lo, -math.inf)
        hi = math.nextafter(hi, math.inf)
    return lo, hi


class Var:
    """An unknown. Real unknowns are covered by pieces with no inner gaps:
    'id'  : x = u                         on a finite range
    'pos' : x = base + e^u                (left end base is an OPEN domain edge: gap tail)
    'posg': x = base + e^u - e^-T         (gapless: u = -T gives x = base exactly)
    'neg' / 'negg': mirror images.
    Only the outer domain edges (infinity, open endpoints) have tails, checked once."""

    def __init__(self, name, kind, lo, hi, lo_open=False, hi_open=False):
        self.name, self.kind = name, kind
        self.lo, self.hi, self.lo_open, self.hi_open = lo, hi, lo_open, hi_open
        self.membership = (lo, hi, lo_open, hi_open)
        self.pieces, self.tails = [], []
        if kind != 'real':
            return
        E, e = math.exp(T), math.exp(-T)
        U = (-T, T)
        if math.isinf(lo) and math.isinf(hi):
            self.pieces = [('id', 0.0, (-1.0, 1.0)), ('posg', 1.0, U), ('negg', -1.0, U)]
            self.tails = [I(1.0 + E - e, math.inf), I(-math.inf, -1.0 - E + e)]
        elif math.isinf(hi):
            if lo_open:
                self.pieces = [('pos', lo, U)]
                self.tails = [I(lo, lo + e), I(lo + E, math.inf)]
            else:
                self.pieces = [('id', 0.0, (lo, lo + 1.0)), ('posg', lo + 1.0, U)]
                self.tails = [I(lo + 1.0 + E - e, math.inf)]
        elif math.isinf(lo):
            if hi_open:
                self.pieces = [('neg', hi, U)]
                self.tails = [I(hi - e, hi), I(-math.inf, hi - E)]
            else:
                self.pieces = [('id', 0.0, (hi - 1.0, hi)), ('negg', hi - 1.0, U)]
                self.tails = [I(-math.inf, hi - 1.0 - E + e)]
        else:
            self.pieces = [('id', 0.0, (lo, hi))]

    def x_of(self, p, a, b):
        kind, base, _ = self.pieces[p]
        if kind == 'id':
            return I(a, b)
        off = math.exp(-T) if kind in ('posg', 'negg') else 0.0
        if kind in ('pos', 'posg'):
            lo, hi = _wid(base + (math.exp(a) - off), base + (math.exp(b) - off))
            return I(max(lo, base), hi)
        lo, hi = _wid(base - (math.exp(b) - off), base - (math.exp(a) - off))
        return I(lo, min(hi, base))

    def admits(self, x):
        """True only for a point or box entirely inside the declared range."""
        lo, hi, left_open, right_open = self.membership
        a, b = (x.lo, x.hi) if isinstance(x, I) else (x, x)
        return (a <= b and (a > lo if left_open else a >= lo)
                and (b < hi if right_open else b <= hi))

    def full(self):
        """Enclosure of the whole domain."""
        return I(self.lo, self.hi)

    def u_of(self, p, a, b, X):
        """Shrink the u-range [a, b] of piece p to (an outward enclosure of) the preimage of X."""
        kind, base, _ = self.pieces[p]
        if kind == 'id':
            lo, hi = max(a, X.lo), min(b, X.hi)
            return None if lo > hi else (p, lo, hi)
        off = math.exp(-T) if kind in ('posg', 'negg') else 0.0
        if kind in ('pos', 'posg'):
            dlo, dhi = X.lo - base + off, X.hi - base + off
        else:
            dlo, dhi = base - X.hi + off, base - X.lo + off
        lo = a if dlo <= 0 else max(a, math.log(dlo) - 1e-9)
        hi = b if dhi == math.inf else (min(b, math.log(dhi) + 1e-9) if dhi > 0 else -math.inf)
        if lo > hi:
            return None
        return (p, lo, hi)


class Solver:
    def __init__(self, ev_factory, variables, givens):
        self.mk = ev_factory
        self.vars = variables
        self.original_givens = tuple(givens)
        e0 = ev_factory('interval')
        pre = []
        flat = []

        def split_and(g):
            # A and B is the same condition as A, B: split so every equation is visible to Newton
            if g[0] == 'and':
                split_and(g[1])
                split_and(g[2])
            else:
                flat.append(g)
        for g in givens:
            split_and(g)
        self.inl_lets = self._freeze_closed_lets(ev_factory, variables, flat)
        for g in flat:
            try:
                g2 = symdiff.expand_deriv(symdiff.inline(g, e0.defs, self.inl_lets))
            except (MemoryError, symdiff.InvalidOrder):
                raise
            except Exception:
                g2 = g
            # inlining may expose new top-level conjunctions (library predicates)
            if g2[0] == 'and' and g2 is not g:
                sub = []
                stack = [g2]
                while stack:
                    h = stack.pop()
                    if h[0] == 'and':
                        stack += [h[2], h[1]]
                    else:
                        sub.append(h)
                pre.extend(sub)
            else:
                pre.append(g2)
        guards = []
        for k, g in enumerate(pre):
            if g[0] == 'cmp':  # the solver sees the plain equation; the guard stands beside it
                pre[k] = _unguard(g, e0.SPECIAL, guards)
        self.guards = [w for k, w in enumerate(guards) if w not in guards[:k]]
        pre.extend(('cmp', ['>='], [w, ('num', Fraction(0))]) for w in self.guards)
        pre.extend([h for h in map(_limit_needs, pre) if h])
        self.givens0 = pre
        self.plain = {}
        self.eqs = []
        self.givens = pre
        self._spec = {}
        self.reals = [v for v in variables if v.kind == 'real']
        self.ints = [v for v in variables if v.kind == 'int']
        self.has_eq = any(_has_equality(g) for g in givens)
        self._flags = set()
        self._evs = []
        self.notes = []
        self.witnesses = []  # solution boxes of the last query, for the re-check (guard.py)
        self.hints = []  # proposed solutions, untrusted: certify.py proves one or drops it
        self.certified_roots = 0
        self.newton = None
        self.specialize({})

    @staticmethod
    def _freeze_closed_lets(mk, variables, givens):
        """A := value that does not depend on the unknowns and is costly (an integral, an area...)
        is computed once here and inlined as a constant, instead of once per box or candidate."""
        from .evaluate import _let_deps, _names
        e0 = mk('interval')
        lets = dict(e0.lets)
        unknowns = {v.name for v in variables}
        used = set()
        for g in givens:
            _names(g, used)
        todo = [n for n in used if n in lets]
        seen = set()
        while todo:
            n = todo.pop()
            if n in seen:
                continue
            seen.add(n)
            deps = _let_deps(n, e0.lets, e0.defs)
            if deps is None:
                continue
            todo += [m for m in deps if m in lets]
            if deps & unknowns or lets[n][0] == 'const':
                continue
            if _cost(lets[n]) < 25:
                # cheap: inlining keeps it visible to Newton and exact snapping. A rational number is
                # just as visible, and a count behind a helper function would be undecidable inlined.
                try:
                    v = creal(mk('exact').ev(('name', n), {}))
                    if isinstance(v, (int, Fraction)) and not isinstance(v, bool):
                        lets[n] = ('num', Fraction(v))
                except MemoryError:
                    raise
                except Exception:
                    pass
                continue
            try:
                try:
                    v = mk('exact').ev(('name', n), {})
                except Inexact:
                    v = mk('interval').ev(('name', n), {})
            except MemoryError:
                raise
            except Exception:
                continue
            lets[n] = ('const', v)
        return lets

    def specialize(self, asg):
        """Substitute integer unknowns, partially evaluate, and prepare Newton for this case."""
        key = tuple(sorted((k, str(v)) for k, v in asg.items()))
        if key not in self._spec:
            ex = self.mk('exact')

            def closed(expr):
                try:
                    return ('ok', ex.ev(expr, {}))
                except MemoryError:
                    raise
                except Exception:
                    return None
            m = {k: ('num', Fraction(v)) for k, v in asg.items() if isinstance(v, (int, Fraction))}
            gs = []
            for g in self.givens0:
                h = symdiff.subst(g, m) if m else g
                for _ in range(4):  # inline and partially evaluate until nothing changes
                    try:
                        h2 = symdiff.peval(symdiff.expand_deriv(symdiff.inline(h, ex.defs, self.inl_lets)), closed)
                    except MemoryError:
                        raise
                    except Exception:
                        try:
                            h2 = symdiff.peval(h, closed)
                        except MemoryError:
                            raise
                        except Exception:
                            h2 = h
                    if h2 == h:
                        break
                    h = h2
                stack = [h]
                while stack:  # unrolled all(...) becomes a conjunction: split it again
                    x = stack.pop()
                    if x[0] == 'and':
                        stack += [x[2], x[1]]
                    else:
                        gs.append(x)
            # cheap conditions first: a box is usually excluded before the expensive ones run
            gs.sort(key=_cost)
            self.givens = gs
            self.newton = None
            try:
                self.prepare_newton()
            except MemoryError:
                raise
            except Exception:
                self.newton = None
            self._spec[key] = (gs, self.newton)
        self.givens, self.newton = self._spec[key]

    def prepare_newton(self):
        """Scalar residuals of the equality givens and their symbolic Jacobian."""
        if not self.reals:
            return
        ev = self.ev()
        res = []
        eqs = []
        from fractions import Fraction as _F
        samples = [_F(3, 10), _F(-7, 10), _F(11, 10)]
        for g in self.givens:
            if g[0] == 'call' and g[1] == 'identity' and g[2][0][0] == 'cmp' and g[2][0][1] == ['=']:
                # an identity in x implies the equation at fixed sample points (sound consequences)
                names = [a[1] for a in g[2][1:]]
                for k, sv in enumerate(samples):
                    m = {nme: ('num', samples[(k + j) % 3]) for j, nme in enumerate(names)}
                    eqs.append(symdiff.subst(g[2][0], m))
            else:
                eqs.append(g)
        for g in eqs:
            if g[0] == 'cmp' and g[1] == ['=']:
                try:
                    r = symdiff.expand_deriv(symdiff.inline(('bin', '-', g[2][0], g[2][1]), ev.defs, ev.lets))
                except symdiff.NotDifferentiable:
                    continue
                if symdiff.has_nonsmooth(r) or _has_special(r):
                    continue
                env = {v.name: I(0.5 if v.pieces[0][0] != 'id' else v.lo / 2 + v.hi / 2) for v in self.reals}
                try:
                    val = ev.ev(r, env)
                except MemoryError:
                    raise
                except Exception:
                    val = None
                if isinstance(val, list):
                    res.extend(('index', r, ('num', __import__('fractions').Fraction(k))) for k in range(len(val)))
                else:
                    res.append(r)
        used = [j for j, v in enumerate(self.reals) if any(symdiff.free_in(r, v.name) for r in res)]
        if not used or len(res) < len(used):
            return
        jac, keep = [], []
        for r in res:
            try:
                jac.append([symdiff.d(r, self.reals[j].name) for j in used])
                keep.append(r)
            except symdiff.NotDifferentiable:
                pass
        res = keep
        used = [j for j, v in enumerate(self.reals) if any(symdiff.free_in(r, v.name) for r in res)]
        if not used or len(res) < len(used):
            return
        jac = [[symdiff.d(r, self.reals[j].name) for j in used] for r in res]
        self.newton = (res, jac, used)

    def kraw_x(self, Xall, base):
        """Krawczyk operator in x-space. Returns (None, False) if X has no root,
        (K, unique) otherwise; K encloses all roots in X (for the used unknowns)."""
        res, jac, used = self.newton
        n = len(used)
        X = [Xall[j] for j in used]
        if any(math.isinf(x.lo) or math.isinf(x.hi) for x in X):
            return X, False
        ev = self.ev()
        m = [x.mid for x in X]
        menv = dict(base)
        xenv = dict(base)
        for v, xi in zip(self.reals, Xall):
            menv[v.name] = xi
            xenv[v.name] = xi
        for j, mi in zip(used, m):
            menv[self.reals[j].name] = I(mi)
        try:
            Fall = [I.of(creal(ev.ev(r, menv))) for r in res]
            Jall = [[I.of(creal(ev.ev(jac[i][j], xenv))) for j in range(n)] for i in range(len(res))]
        except (EmptyDomain, FlkError, Inexact, Inconclusive, TypeError, ZeroDivisionError, OverflowError):
            return X, False
        for idx in _row_choices(Jall, n):
            F = [Fall[i] for i in idx]
            J = [Jall[i] for i in idx]
            Y = _inv([[J[i][j].mid for j in range(n)] for i in range(n)])
            if Y is None:
                continue
            K = []
            for i in range(n):
                acc = I(m[i])
                for k in range(n):
                    acc = acc - I(Y[i][k]) * F[k]
                for j in range(n):
                    c = I(1.0 if i == j else 0.0)
                    for k in range(n):
                        c = c - I(Y[i][k]) * J[k][j]
                    acc = acc + c * (X[j] - I(m[j]))
                K.append(acc)
            if any(math.isnan(k.lo) or math.isnan(k.hi) for k in K):
                continue
            unique = n == len(self.reals)
            for x, k in zip(X, K):
                if k.hi < x.lo or k.lo > x.hi:
                    return None, False
                if not (x.lo < k.lo and k.hi < x.hi):
                    unique = False
            return K, unique
        return X, False

    def krawczyk(self, box, base):
        """Krawczyk contraction on a box. Returns (newbox or None if excluded, unique_flag)."""
        res, jac, used = self.newton
        Xall = [v.x_of(*c) for v, c in zip(self.reals, box)]
        K, unique = self.kraw_x(Xall, base)
        if K is None:
            return None, False
        newbox = list(box)
        for j, k in zip(used, K):
            v, c, x = self.reals[j], box[j], Xall[j]
            nb = v.u_of(c[0], c[1], c[2], I(max(x.lo, k.lo), min(x.hi, k.hi)))
            if nb is None:
                return None, False
            newbox[j] = nb
        return tuple(newbox), unique

    @property
    def flags(self):
        out = set(self._flags)
        for e in self._evs:
            out |= {f for f in e.flags if f == 'TESTED'}
        return out

    def ev(self):
        e = self.mk('interval')
        self._evs.append(e)
        if len(self._evs) > 64:
            self._flags |= {f for x in self._evs[:-1] for f in x.flags if f == 'TESTED'}
            self._evs = self._evs[-1:]
        return e

    # ------------------------------------------------------------ boxes
    def roots(self):
        choices = [[(p, piece[2][0], piece[2][1]) for p, piece in enumerate(v.pieces)] for v in self.reals]
        return [tuple(c) for c in itertools.product(*choices)]

    def box_env(self, box, base):
        env = dict(base)
        for v, (p, a, b) in zip(self.reals, box):
            env[v.name] = v.x_of(p, a, b)
        return env

    def size(self, box):
        """Box size for stopping rules: the u-width, but never more than the relative x-width
        (a log piece squeezed against its base is small even if its u-range is not)."""
        out = 0.0
        for v, (p, a, b) in zip(self.reals, box):
            w = b - a
            if v.pieces[p][0] != 'id':
                x = v.x_of(p, a, b)
                if not (math.isinf(x.lo) or math.isinf(x.hi)):
                    w = min(w, x.width / max(1.0, abs(x.mid)))
            out = max(out, w)
        return out

    def split(self, box):
        """Bisect the coordinate that is widest relative to its piece's full range."""
        def rel(i):
            p, a, b = box[i]
            lo, hi = self.reals[i].pieces[p][2]
            return (b - a) / max(hi - lo, 1e-300)
        k = max(range(len(box)), key=rel)
        p, a, b = box[k]
        m = a / 2 + b / 2
        if not (a < m < b):
            return None
        l, r = list(box), list(box)
        l[k], r[k] = (p, a, m), (p, m, b)
        return [tuple(l), tuple(r)]

    def check(self, env, ev):
        """'out' if a given is definitely false, 'in' if all definitely true, else 'edge'."""
        allin = True
        for g in self.givens:
            try:
                r = ev.ev(g, env)
            except (EmptyDomain, NoValue):
                return 'out'
            except (Inexact, Inconclusive) as ex:
                if isinstance(ex, Inconclusive) and 'time limit' in str(ex):
                    raise
                r = None
            if r is False:
                return 'out'
            if r is not True:
                allin = False
        return 'in' if allin else 'edge'

    def check_tails(self, base):
        """Rigorously exclude the tails of infinite domains, else downgrade to TESTED."""
        ev = self.ev()
        for v in self.reals:
            for tail in v.tails:
                env = dict(base)
                for w in self.reals:
                    env[w.name] = w.full()
                env[v.name] = tail
                if self.check(env, ev) != 'out':
                    if 'tail' not in self.notes:
                        self.notes.append('tail')
                    self._flags.add('TESTED')
                    return False
        return True

    def tail_suspect(self, base):
        """A tail that could not be ruled out: is there a sign of a solution in it? Each equation is evaluated at
        points that double from the tail's start to 1e300; a change of sign between two of them is one. A point
        whose sign is undecided is passed over (a value that only tends to 0, as with exp(-x^2), is one). Only for
        one real unknown with equations; a double root and two roots less than a factor 2 apart are missed, and
        several unknowns are not sampled: there the answer stays TESTED, as the tail check says."""
        if len(self.reals) != 1:
            return False
        v = self.reals[0]
        eqs = [g for g in self.givens if g[0] == 'cmp' and len(g[1]) == 1 and g[1][0] in ('=', '==')]
        ev = self.ev()
        for tail in v.tails:
            if math.isinf(tail.hi) and not math.isinf(tail.lo):
                start, sign = tail.lo, 1.0
            elif math.isinf(tail.lo) and not math.isinf(tail.hi):
                start, sign = -tail.hi, -1.0
            else:
                continue  # a tail beside an open end: small, not sampled
            for g in eqs:
                p, before = max(abs(start), 1.0), None
                while p < 1e300:
                    ev.tick()
                    env = dict(base, **{v.name: I(sign * p)})
                    try:
                        d = ev.ev(('bin', '-', g[2][0], g[2][1]), env)
                        d = d if isinstance(d, I) else I.of(creal(d))
                    except NOWHERE:
                        p *= 2.0
                        continue  # no value here, so no solution here
                    except (Inexact, Inconclusive, FlkError, TypeError, ValueError, OverflowError, ZeroDivisionError):
                        return True
                    if not (d.lo > 0 or d.hi < 0):
                        p *= 2.0
                        continue
                    if before is not None and (d.lo > 0) != before:
                        return True
                    before, p = d.lo > 0, p * 2.0
        return False

    # ------------------------------------------------------------ integers
    def int_assignments(self):
        if not self.ints:
            yield {}
            return
        ranges = [range(v.lo, v.hi + 1) for v in self.ints]
        size = 1
        for r in ranges:
            size *= len(r)
        if size > 3_000_000:
            raise Inconclusive('integer search space too large (%d)' % size)
        for combo in itertools.product(*ranges):
            yield dict(zip([v.name for v in self.ints], combo))

    def int_ok(self, asg):
        """For integer-only problems: decide all givens at this assignment."""
        if self.reals:
            return True
        for g in self.givens:
            try:
                r = self.mk('exact').ev(g, dict(asg))
            except Inexact:
                try:
                    ev, edge = self.mk('interval'), brink[0]
                    r = ev.ev(g, dict(asg))
                    if r is True and brink[0] > edge:
                        r = ev.has_value(g, dict(asg))
                except NOWHERE:
                    r = False
                if r is None:
                    return None  # undecided: the enclosure touches the boundary
            except NOWHERE:
                r = False  # no value there; a mistake in the condition is an error of the question
            if not r:
                return False
        self._flags.add('EXHAUSTIVE')
        return True

    def nowhere(self, g, env, ev):
        """Has the condition no (real) value anywhere in the box env?"""
        def side(e):
            try:
                try:
                    return creal(self.mk('exact').ev(e, dict(env)))
                except Inexact:
                    return creal(ev.ev(e, dict(env)))
            except NOWHERE:
                return NOWHERE
            except (Inexact, Inconclusive, OverflowError):
                return None
        if g[0] != 'cmp':
            return side(g) is NOWHERE
        vs = [side(e) for e in g[2]]
        im = [v.im != 0 if isinstance(v, QC) else v.im.lo > 0 or v.im.hi < 0 if isinstance(v, CI) else False for v in vs]
        return any(v is NOWHERE for v in vs) or any(im) and any(isinstance(v, (int, Fraction, I)) for v in vs)

    def never(self, boxes):
        """Nothing satisfies the conditions. If one of them has no value at any candidate at all, that is no
        count of 0 but a mistake in the question."""
        ev, boxes = self.ev(), list(boxes)
        for g in self.givens:
            if boxes and all(self.nowhere(g, b, ev) for b in boxes):
                raise FlkError('a condition has no value anywhere: nothing can satisfy it or fail it')

    def int_blocks(self):
        """The integer assignments left after ruling out whole blocks, in the order of int_assignments; None: count
        one by one. A block goes only when a given is false at every real point of it (an enclosure), so at every
        whole number in it. Used only without a checkpoint, when every given is plain real arithmetic in the integer
        unknowns (_block_safe), when the givens cannot be decided exactly anyway (exact counting stays exact), and
        while it pays: after one check per BLOCK_SHARE assignments it gives up. Single numbers are left to int_ok."""
        if self.reals or not self.ints or checkpoint.store:
            return None
        size = 1
        for v in self.ints:
            size *= v.hi - v.lo + 1
        if size < BLOCK_MIN or size > 3_000_000:  # too large is refused by int_assignments, as before
            return None
        if any(abs(x) >= 2 ** 53 for v in self.ints for x in (v.lo, v.hi)):
            return None  # a bound as a float could round inwards: the block's enclosure would miss it
        ev = self.ev()
        order = [v.name for v in self.ints]
        if not all(_block_safe(g, set(order), ev.lets, ev.defs) for g in self.givens):
            return None
        try:
            exact = self.mk('exact')
            for g in self.givens:
                exact.ev(g, {v.name: v.lo for v in self.ints})
            return None  # decided exactly at the first assignment: keep exact counting
        except Inexact:
            pass
        except Inconclusive as ex:
            if 'time limit' in str(ex):
                raise
            return None
        except MemoryError:
            raise
        except Exception:
            return None
        todo, left, checks, ruled = [tuple((v.lo, v.hi) for v in self.ints)], [], 0, False
        while todo:
            box = todo.pop()
            if all(a == b for a, b in box):
                left.append(box)
                continue
            checks += 1
            if checks > size // BLOCK_SHARE:
                return None
            if self.block_out(ev, order, box):
                ruled = True
                continue
            k = max(range(len(box)), key=lambda i: box[i][1] - box[i][0])
            a, b = box[k]
            m = (a + b) // 2
            todo.append(box[:k] + ((m + 1, b),) + box[k + 1:])
            todo.append(box[:k] + ((a, m),) + box[k + 1:])
        if ruled:
            self._flags.add('BOUNDED')  # ruled out by enclosures (libm axiom), not by exact arithmetic
        left.sort()
        return [dict(zip(order, (a for a, _ in box))) for box in left]

    def block_out(self, ev, order, box):
        """Is a given false at every real point of the block? It stops at the first given it cannot evaluate."""
        env = {n: I(float(a), float(b)) for n, (a, b) in zip(order, box)}
        for g in self.givens:
            try:
                r = ev.ev(g, dict(env))
            except Inconclusive as ex:
                if 'time limit' in str(ex):
                    raise
                return False
            except MemoryError:
                raise
            except Exception:
                return False
            if r is False:
                return True
        return False

    def int_candidates(self):
        """Integer assignments satisfying the givens. An assignment the enclosures cannot decide
        (typically an equation that holds exactly) is accepted only when it is the single remaining
        candidate; that acceptance rests on numerical agreement, so it is TESTED."""
        sure, unsure, start = [], [], 0
        ck = None if self.reals else checkpoint.store
        if ck:
            key = self.search_name('ints')
            state = ck.load(key)
            if state:
                start = state['next']
                sure, unsure = ([checkpoint.unpack(a) for a in state[k]] for k in ('sure', 'unsure'))
                sure, unsure = ([{n: int(v) for n, v in a.items()} for a in group] for group in (sure, unsure))
                self.restore_flags(state)
        blocks = None if ck else self.int_blocks()
        for i, asg in enumerate(self.int_assignments() if blocks is None else blocks):
            if i < start:
                continue
            if ck and ck.due():
                ck.save(key, dict(self.flag_state(), next=i, sure=[checkpoint.pack(a) for a in sure],
                                  unsure=[checkpoint.pack(a) for a in unsure]))
            r = self.int_ok(asg)
            if r is None:
                unsure.append(asg)
                if len(unsure) > 1:
                    raise Inconclusive('cannot decide the conditions at %s and %s' % (unsure[0], unsure[1]))
            elif r:
                sure.append(asg)
        if unsure:
            if sure:
                raise Inconclusive('cannot decide a condition at %s' % unsure[0])
            self._flags.add('TESTED')
            self.notes.append('accepted the only undecided candidate %s' % unsure[0])
            return unsure
        if not sure:
            self.never(itertools.islice(self.int_assignments(), 2000))
        return sure

    # ------------------------------------------------------------ checkpoints
    def search_name(self, *what):
        """Everything that decides the course of a search."""
        domains = [(v.name, v.kind, str(v.lo), str(v.hi), v.lo_open, v.hi_open) for v in self.vars]
        return checkpoint.name(what, domains, self.givens0 if what[0] == 'ints' else self.givens)

    def flag_state(self):
        """The flags raised so far: a resumed search does not raise them again, so they are kept."""
        return {'flags': sorted(self.flags), 'shared': sorted(self.mk('interval').flags), 'notes': list(self.notes)}

    def restore_flags(self, state):
        self._flags.update(state['flags'])
        self.mk('interval').flags.update(state['shared'])
        self.notes.extend(x for x in state['notes'] if x not in self.notes)

    # ------------------------------------------------------------ search
    def leaves(self, base, target=None, tol=1e-9, ttol=1e-10, budget=BUDGET):
        self.specialize(base)
        ev = self.ev()
        if not self.check_tails(base):
            # values and solutions need every solution, and one may lie in a tail (beyond about e^40 = 2.4e17), which
            # the pieces do not search: x^2 = 10^36 had 0 solutions (TESTED). The tail check alone fails for most
            # polynomials (x^3 - x is inf - inf there), so the tail is sampled for a sign of a solution.
            self.tail_open = True
            if self.tail_suspect(base):
                raise Inconclusive('a solution may lie beyond about 2.4e17, where the search does not reach')
        self.unique_boxes = set()
        early = target is not None and _cost(target) < 25  # an integral is only worth evaluating on final boxes
        stack, out, n = list(self.roots()), [], 0
        known = certify.Certificates(self, base)
        ck, state = checkpoint.store, None
        if ck:
            key = self.search_name('leaves', sorted(base.items()), target, tol, ttol, budget, self.hints)
            state = ck.load(key)
        if state and known.restore(state['known']):
            stack, n = checkpoint.boxes(state['stack']), state['n']
            out = [(box, st) for box, st in zip(checkpoint.boxes([b for b, _ in state['out']]), [s for _, s in state['out']])]
            self.unique_boxes = set(checkpoint.boxes(state['unique']))
            self.restore_flags(state)
        else:
            known = certify.Certificates(self, base)
            if self.hints:
                known.add_all(self.hints)

        def snapshot():
            return dict(self.flag_state(), stack=stack, out=out, n=n, unique=list(self.unique_boxes), known=known.points)
        while stack:
            if ck and ck.due():
                ck.save(key, snapshot())
            n += 1
            if n > budget:
                raise Inconclusive('search budget exhausted (%d boxes)' % budget)
            ev.tick()
            box = stack.pop()
            if n == certify.PROPOSE_AT:
                known.add_all(known.numeric())
            if known.found and known.covers(box):
                continue
            env = self.box_env(box, base)
            st = self.check(env, ev)
            if st == 'out':
                continue
            if self.newton is not None:
                for _ in range(6):
                    nb, uniq = self.krawczyk(box, base)
                    if nb is None:
                        break
                    shrink = self.size(nb) < 0.7 * self.size(box)
                    box = nb
                    if uniq:
                        self.unique_boxes.add(box)
                    if not shrink:
                        break
                if nb is None:
                    continue
                if known.found and known.covers(box):
                    continue
                env = self.box_env(box, base)
                st = self.check(env, ev)
                if st == 'out':
                    continue
            sz = self.size(box)
            if early and (sz < 1e-6 or (sz < 1e-3 and box in self.unique_boxes)):
                try:
                    tv = ev.ev(target, env)
                except NOWHERE:
                    # Only the givens may exclude a box. Continue refining
                    # until feasibility or the ordinary stopping condition.
                    pass
                else:
                    if _width(tv) < ttol * max(1.0, _mag(tv)):
                        out.append((box, st))
                        continue
            if sz < tol:
                out.append((box, st))
                continue
            kids = self.split(box)
            if kids is None:
                out.append((box, st))
            else:
                stack.extend(kids)
        if ck:
            ck.save(key, snapshot())
        self._flags.add('BOUNDED')
        out += known.leaves()
        self.certified_roots = max(self.certified_roots, len(known.found))
        if not out:
            self.never([dict(base, **{v.name: v.full() for v in self.reals})])
        return out

    def clusters(self, leaves, members=False):
        boxes = [[v.x_of(*c) for v, c in zip(self.reals, bx)] for bx, _ in leaves]
        n = len(boxes)
        parent = list(range(n))

        def find(i):
            while parent[i] != i:
                parent[i] = parent[parent[i]]
                i = parent[i]
            return i

        order = sorted(range(n), key=lambda i: boxes[i][0].lo)
        for idx, i in enumerate(order):
            for j in order[idx + 1: idx + 80]:
                if all(_touch(p, q) for p, q in zip(boxes[i], boxes[j])):
                    parent[find(i)] = find(j)
        groups = {}
        for i in range(n):
            groups.setdefault(find(i), []).append(i)
        res = []
        for g in groups.values():
            hull = boxes[g[0]]
            for i in g[1:]:
                hull = [h.hull(b) for h, b in zip(hull, boxes[i])]
            res.append((hull, g) if members else hull)
        return res

    # ------------------------------------------------------------ linear systems
    def linear_point(self, asg):
        """If the equality givens are linear in the real unknowns with rational coefficients and fix
        all of them, the only possible solution, found by exact elimination and tested against every
        given and the domains. Returns None (does not apply), [] (no solution) or [environment]."""
        self.specialize(asg)
        names = [v.name for v in self.reals]
        lets = set(self.mk('exact').lets)
        eqs = [g for g in self.givens if g[0] == 'cmp' and g[1] == ['=']
               and all(_degree(e, set(names), lets) <= 1 for e in g[2])]
        if not eqs:
            return None

        def residual(env):
            out = []
            for g in eqs:
                a, b = (self.mk('exact').ev(e, dict(env)) for e in g[2])
                a, b = _entries(a), _entries(b)
                if len(a) != len(b) or not all(isinstance(x, (int, Fraction)) and not isinstance(x, bool) for x in a + b):
                    raise Inexact('not rational')
                out += [Fraction(x) - y for x, y in zip(a, b)]
            return out
        try:
            zero = {**asg, **{n: Fraction(0) for n in names}}
            r0 = residual(zero)
            cols = [[x - y for x, y in zip(residual({**zero, n: Fraction(1)}), r0)] for n in names]
        except (Inexact, EmptyDomain, FlkError, ZeroDivisionError, OverflowError, TypeError, AttributeError):
            return None
        rows = [[c[i] for c in cols] + [-r0[i]] for i in range(len(r0))]
        k = 0
        for c in range(len(names)):
            piv = next((i for i in range(k, len(rows)) if rows[i][c] != 0), None)
            if piv is None:
                continue
            rows[k], rows[piv] = rows[piv], rows[k]
            rows[k] = [x / rows[k][c] for x in rows[k]]
            for i in range(len(rows)):
                if i != k and rows[i][c] != 0:
                    f = rows[i][c]
                    rows[i] = [x - f * y for x, y in zip(rows[i], rows[k])]
            k += 1
        if any(r[-1] != 0 for r in rows[k:]):
            return []
        if k < len(names):
            return None
        env = {**asg, **{n: rows[i][-1] for i, n in enumerate(names)}}
        if any(not (v.lo <= env[v.name] <= v.hi) for v in self.reals):
            return []
        for g in self.givens:
            try:
                try:
                    r = self.mk('exact').ev(g, dict(env))
                except Inexact:
                    r = self.ev().ev(g, dict(env))
            except (EmptyDomain, Inexact, FlkError, ZeroDivisionError, OverflowError, TypeError, AttributeError):
                return None
            if r is False:
                return []
            if r is not True:
                return None  # undecided at the point: leave it to the search
        return [env]

    def exact_env(self, env):
        """The same point with enclosures for the real unknowns (the form the re-check expects)."""
        return {k: (I.of(v) if any(k == r.name for r in self.reals) else v) for k, v in env.items()}

    # ------------------------------------------------------------ queries
    def fixed_target(self, target):
        """Independent of every unknown, or explicitly equated to such an expression."""
        def fixed(e):
            return not any(symdiff.free_in(e, v.name) for v in self.vars)

        try:
            t = symdiff.inline(target, self.mk('exact').defs, self.inl_lets)
        except symdiff.NotDifferentiable:
            return False
        return fixed(t) or any(g[0] == 'cmp' and g[1] == ['='] and
                               ((g[2][0] == t and fixed(g[2][1])) or (g[2][1] == t and fixed(g[2][0])))
                               for g in self.givens0)

    def values(self, target):
        results = []
        self.one_image = self.fixed_target(target)
        self.image_groups = []
        self.witnesses = []

        def value_at(env, ev=None):
            try:
                if ev is None:
                    try:
                        return self.mk('exact').ev(target, dict(env))
                    except Inexact:
                        ev = self.mk('interval')
                return ev.ev(target, dict(env))
            except NOWHERE as ex:
                raise Inconclusive('target undefined at a possible solution') from ex

        for asg in self.int_candidates():
            if not self.reals:
                self.witnesses.append(dict(asg))
                results.append(value_at(asg))
                continue
            ev = self.ev()
            point = self.linear_point(asg)
            if point is not None:
                for env in point:
                    results.append(value_at(env))
                    self.witnesses.append(self.exact_env(env))
                continue
            try:
                lv = self.snap(self.leaves(asg, target, budget=BUDGET if self.has_eq else 8000), asg)
            except Inconclusive as ex:
                if 'budget' not in str(ex) or self.has_eq:
                    raise
                # a continuum of solutions and an expression asked to be constant on it:
                # check it at many points instead (TESTED, never a proof)
                results.extend(self.sampled_value(target, asg))
                continue
            keep = lv
            equations = self.has_eq or any(_has_equality(g) for g in self.givens)
            groups = []
            if lv and not equations and not self.one_image:
                if any(x.width for hull in self.clusters(lv) for x in hull):
                    raise Inconclusive('a short range does not establish a unique value')
            if (equations or any(_has_special(g) for g in self.givens)) and lv:
                keep = []
                for hull, members in self.clusters(lv, members=True):
                    env = dict(asg)
                    for v, x in zip(self.reals, hull):
                        env[v.name] = x
                    resolved = {v.name for v, x in zip(self.reals, hull) if x.width <= 1e-6 * max(1.0, abs(x.mid))}
                    sure = self.confirm(env, resolved)
                    if sure is not None and not certify.common_root(self, asg, env):
                        raise Inconclusive('cannot prove a simultaneous solution near ' + self.near(env))
                    if sure is not None and not self.one_image:
                        unique = certify.one_root(self, asg, env)
                        if unique is False or (unique is None and len(members) > 1):
                            raise Inconclusive('cannot establish a unique value in a solution cluster')
                        if unique and sure is env and len(members) > 1:
                            groups.append((len(keep), len(keep) + len(members)))
                    if sure is env:
                        keep.extend(lv[i] for i in members)
                    elif sure is not None:
                        results.append(value_at(sure, ev))
                        self.witnesses.append(sure)
                        self._flags.add('TESTED')  # met numerically at one point, not enclosed
                    else:
                        self._flags.add('TESTED')
                        if 'dropped' not in self.notes:
                            self.notes.append('dropped')
            step = max(1, len(keep) // 8)
            self.witnesses.extend(self.box_env(bx, asg) for bx, _ in keep[::step])
            start = len(results)
            for bx, _ in keep:
                results.append(value_at(self.box_env(bx, asg), ev))
            self.image_groups.extend((start + a, start + b) for a, b in groups)
        return results

    def sample_points(self, asg, want=24, tries=None):
        """Points of the domain at which every given is true (deterministic low-discrepancy sample)."""
        ev = self.ev()
        phi = [0.6180339887498949, 0.7548776662466927, 0.5698402909980532]
        found, k = 0, 0
        while found < want and k < (tries or 40 * want):
            k += 1
            env = dict(asg)
            for j, v in enumerate(self.reals):
                frac = (0.5 + k * phi[j % 3] + j * 0.137) % 1.0
                p = int(frac * len(v.pieces)) % len(v.pieces)
                kind, base, (a, b) = v.pieces[p]
                u = a + (b - a) * ((frac * 7.3) % 1.0)
                if kind != 'id':
                    u = max(min(u, 6.0), -6.0)
                x = v.x_of(p, u, u)
                env[v.name] = I(x.mid)
            try:
                if not all(ev.ev(g, dict(env)) is True for g in self.givens):
                    continue
            except (EmptyDomain, NoValue, Inexact, Inconclusive, ZeroDivisionError, OverflowError, TypeError):
                continue
            found += 1
            yield env

    def sampled_value(self, target, asg, want=24):
        ev = self.ev()
        vals = []
        for env in self.sample_points(asg, want, 40 * want):
            try:
                vals.append(I.of(creal(ev.ev(target, dict(env)))))
            except NOWHERE as ex:
                raise Inconclusive('target undefined at a feasible sample') from ex
            except (Inexact, Inconclusive, OverflowError, TypeError):
                continue
            self.witnesses.append(env)
        if len(vals) < want // 2:
            raise Inconclusive('too few sample points satisfy the conditions')
        lo, hi = min(v.lo for v in vals), max(v.hi for v in vals)
        if max(v.lo for v in vals) > min(v.hi for v in vals):
            raise Refuted('the value is not the same at every solution (it ranges over [%.6g, %.6g])' % (lo, hi))
        if lo != hi and not self.one_image:
            raise Inconclusive('overlapping samples do not establish a unique value')
        self._flags.add('TESTED')
        self.notes.append('constant value checked at %d sample points' % len(vals))
        return [I(lo, hi)]

    NOVALUE = object()
    PROBES = 400  # exact midpoint checks per claim

    def at_point(self, cond, pt):
        """(givens, cond) at an exact point: givens True, False or None; cond True, False, None or NOVALUE (no value there).
        Exact evaluation first; where it is inexact, interval evaluation, which counts only when no part of it reached past
        the edge of a domain."""
        for mode in ('exact', 'interval'):
            ev = self.mk(mode)
            env = pt if mode == 'exact' else {k: I.of(v) if isinstance(v, Fraction) else v for k, v in pt.items()}
            edge = brink[0]
            try:
                gs = [ev.ev(g, env) for g in self.givens]
            except NOWHERE:
                return False, None
            except Inexact:
                continue
            except Inconclusive as ex:
                if 'time limit' in str(ex):
                    raise
                return None, None
            if any(g is False for g in gs):
                return False, None
            if brink[0] > edge or not all(g is True for g in gs):
                return None, None
            try:
                c = ev.ev(cond, env)
            except NOWHERE:
                return True, self.NOVALUE
            except Inexact:
                continue
            except Inconclusive as ex:
                if 'time limit' in str(ex):
                    raise
                return True, None
            return True, (None if brink[0] > edge or c not in (True, False) else c)
        return None, None

    def claim(self, kind, cond, budget=BUDGET, tol=1e-9):
        truth, witness = self._claim(kind, cond, budget, tol)
        if witness is not None:
            self.check_total(cond, budget, tol)
        return truth, witness

    def check_total(self, cond, budget, tol):
        """A witness decides the truth, but leaves the domain obligation open."""
        def everywhere(e):
            if e[0] in ('num', 'name'):
                return True
            if e[0] in ('and', 'or', 'not', 'neg'):
                return all(map(everywhere, e[1:]))
            if e[0] == 'cmp':
                return all(map(everywhere, e[2]))
            if e[0] == 'bin' and e[1] in ('+', '-', '*'):
                return everywhere(e[2]) and everywhere(e[3])
            if e[:2] == ('bin', '^') and e[3][0] == 'num':
                return e[3][1] > 0 and e[3][1].denominator == 1 and everywhere(e[2])
            if e[:2] == ('call', 'sqrt') and len(e[2]) == 1 and len(self.reals) == 1:
                v = self.reals[0]
                line = _affine(e[2][0], v.name)
                if line is not None:
                    a, b = line
                    endpoint = getattr(v, 'exact', (None, None))[int(a < 0)]
                    return endpoint is not None and a*endpoint + b >= 0
            return False

        # Do not inline away a partial argument or treat a let as an unknown.
        ev = self.mk('interval')
        if not any(symdiff.free_in(cond, n) for n in ev.lets) and 'sqrt' not in ev.defs and everywhere(cond):
            return
        fail = 'cannot prove the claim defined throughout its domain'
        for base in self.int_candidates():
            if not self.reals:
                g, c = self.at_point(cond, base)
                if g is True and c is self.NOVALUE:
                    raise FlkError('the claim has no value at a point of its domain: %s' % base)
                if g is None or g is True and c is None:
                    raise Inconclusive(fail)
                continue
            self.specialize(base)
            ev = self.ev()

            def covered(env):
                if self.check(env, ev) == 'out':
                    return True
                edge = brink[0]
                try:
                    ev.ev(cond, dict(env))
                    return brink[0] == edge
                except NOWHERE:
                    return False
                except (Inexact, Inconclusive) as ex:
                    if 'time limit' in str(ex):
                        raise
                    return False

            stack = list(self.roots())
            while stack:
                ev.tick()
                budget -= 1
                if budget < 0:
                    raise Inconclusive(fail)
                box = stack.pop()
                env = self.box_env(box, base)
                if covered(env):
                    continue
                pt = dict(base, **{v.name: Fraction(env[v.name].mid) for v in self.reals})
                if all(v.admits(pt[v.name]) for v in self.reals):
                    g, c = self.at_point(cond, pt)
                    if g is True and c is self.NOVALUE:
                        raise FlkError('the claim has no value at a point of its domain: %s' % pt)
                kids = None if self.size(box) < tol else self.split(box)
                if not kids:
                    raise Inconclusive(fail)
                stack.extend(kids)
            for v in self.reals:
                for tail in v.tails:
                    env = dict(base, **{w.name: w.full() for w in self.reals})
                    env[v.name] = tail
                    if not covered(env):
                        raise Inconclusive(fail)
            self._flags.add('BOUNDED')

    def _claim(self, kind, cond, budget, tol):
        """forall / exists of `cond` over the points satisfying the givens: (truth, witness). The witness is a point (exact
        values) or a box on which every point satisfies the givens and decides `cond`. TRUE for forall and FALSE for exists
        need every piece of the domain decided: a box where a given is false, or where `cond` is decided everywhere with no
        part past the edge of a domain. Raises FlkError when `cond` has no value at a point of the domain (the claim is not
        defined throughout it), and Inconclusive when pieces stay undecided (UNKNOWN), never a verdict."""
        want = kind == 'exists'  # a point where cond is `want` settles the claim as `want`
        undecided, probes = 0, [0]
        self.claim_cover = []  # the boxes on which cond was decided (with no part past a domain edge), for a certificate
        self.claim_out, self.claim_nowhere = [], False  # boxes where a given is false; whether a given had no value

        def probe(pt):
            if not all(v.admits(pt[v.name]) for v in self.reals):
                return False
            g, c = self.at_point(cond, pt)
            if g is True and c is self.NOVALUE:
                raise FlkError('the claim has no value at a point of its domain: %s' % ', '.join(
                    '%s = %s' % (k, v) for k, v in sorted(pt.items())))
            if g is True and c is want:
                # Membership can rely on an enclosure of a finite endpoint.
                if any(a is None and math.isfinite(b) for v in self.reals
                       for a, b in zip(getattr(v, 'exact', (None, None)), v.membership[:2])):
                    self._flags.add('BOUNDED')
                return True
            return False

        for asg in self.int_candidates():
            asg = dict(asg)
            if not self.reals:
                g, c = self.at_point(cond, asg)
                if g is not True:
                    undecided += g is None
                    continue
                if c is self.NOVALUE:
                    probe(asg)
                if c is want:
                    return want, asg
                undecided += c is None
                continue
            self.specialize(asg)
            ev = self.ev()
            ends = [getattr(v, 'exact', (None, None)) for v in self.reals]
            # exact candidates: the interval ends, and the solutions of linear equations in one unknown (midpoints of
            # boxes never hit 1/3); each is only a point to try, checked exactly like any other
            cands = []
            for v, ab in zip(self.reals, ends):
                roots = sorted(x for x in _linear_roots(list(self.givens) + [cond], v.name)
                               if (ab[0] is None or x >= ab[0]) and (ab[1] is None or x <= ab[1]))
                cands.append([e for e in ab if e is not None] + roots or [None])
            for corner in itertools.islice(itertools.product(*cands), 64):
                if None not in corner:
                    pt = dict(asg, **{v.name: x for v, x in zip(self.reals, corner)})
                    if probe(pt):
                        return want, pt
            stack, n = list(self.roots()), 0
            while stack:
                n += 1
                if n > budget:
                    raise Inconclusive('search budget exhausted (%d boxes) deciding the claim' % budget)
                ev.tick()
                box = stack.pop()
                env = self.box_env(box, asg)
                edge = brink[0]
                try:
                    st = self.check(env, ev)
                except NOWHERE:
                    st = 'out'  # a given has no real value anywhere on the box: no point of the domain is in it
                    self.claim_nowhere = True
                if st == 'out':
                    self.claim_out.append(env)
                    continue
                if brink[0] > edge:
                    st = 'edge'  # a given reached past the edge of a domain: not every point is known to satisfy it (the evaluator
                    # already leaves such comparisons undecided; this is a second guard, which no test can reach today)
                edge = brink[0]
                try:
                    c = ev.ev(cond, env)
                    if brink[0] > edge or c not in (True, False):
                        c = None
                except NOWHERE:
                    if st == 'in':
                        raise FlkError('the claim has no value at points of its domain near %s' % self.near(env))
                    c = None
                except (Inexact, Inconclusive) as ex:
                    if 'time limit' in str(ex):
                        raise
                    c = None
                if c is (not want):
                    self.claim_cover.append(env)
                    continue
                if c is want and st == 'in' and all(v.admits(env[v.name]) for v in self.reals):
                    self._flags.add('BOUNDED')
                    return want, env
                if probes[0] < self.PROBES:
                    probes[0] += 1
                    mid = {v.name: Fraction(env[v.name].mid) for v in self.reals
                           if isinstance(env[v.name], I) and math.isfinite(env[v.name].mid)}
                    if len(mid) == len(self.reals) and probe(dict(asg, **mid)):
                        return want, dict(asg, **mid)
                kids = None if self.size(box) < tol else self.split(box)
                if kids is None:
                    undecided += 1
                    continue
                stack.extend(kids)
            # The pieces reach only about e^40 into an unbounded domain; the tails beyond are part of the domain too.
            # Each tail is excluded by a given, or cond is decided there as (not want); anything else stays undecided.
            for v in self.reals:
                for tail in v.tails:
                    env = dict(asg)
                    for w in self.reals:
                        env[w.name] = w.full()
                    env[v.name] = tail
                    try:
                        st = self.check(env, ev)
                    except NOWHERE:
                        st = 'out'
                    if st == 'out':
                        continue
                    try:
                        edge = brink[0]
                        c = ev.ev(cond, env)
                        if brink[0] != edge:
                            c = None
                    except NOWHERE:
                        c = None
                    except (Inexact, Inconclusive) as ex:
                        if 'time limit' in str(ex):
                            raise
                        c = None
                    if c is not (not want):
                        undecided += 1
                    else:
                        self.claim_tails = True  # decided on a tail: no finite cover for a certificate
            self._flags.add('BOUNDED')
        if undecided:
            exact = self._affine_claim(kind, cond)
            if exact is not None:
                return exact
            raise Inconclusive('the claim is undecided on %d small pieces of its domain' % undecided)
        return (not want), None

    def _affine_claim(self, kind, cond):
        """One real unknown, and the claim and every given a single comparison that is affine in it: each side of a
        comparison keeps one sign between the roots, so the truth on the whole domain (tails included) is decided
        exactly at the roots, the ends and one point of each piece between them. (truth, witness) or None."""
        import operator
        if self.ints or len(self.reals) != 1:
            return None
        v = self.reals[0]
        ends = getattr(v, 'exact', (None, None))
        lo = None if math.isinf(v.lo) else ends[0]
        hi = None if math.isinf(v.hi) else ends[1]
        if (lo is None and not math.isinf(v.lo)) or (hi is None and not math.isinf(v.hi)):
            return None  # a finite end that is not an exact rational
        ops = {'=': operator.eq, '!=': operator.ne, '<': operator.lt, '<=': operator.le, '>': operator.gt, '>=': operator.ge}
        parts = []
        for g in list(self.givens) + [cond]:
            if not (isinstance(g, tuple) and g[0] == 'cmp' and len(g[1]) == 1 and g[1][0] in ops):
                return None
            r = _affine(('bin', '-', g[2][0], g[2][1]), v.name)
            if r is None:
                return None
            parts.append((r, ops[g[1][0]]))
        cuts = sorted({-b / a for (a, b), _ in parts if a} | {e for e in (lo, hi) if e is not None})
        points = cuts + [(x + y) / 2 for x, y in zip(cuts, cuts[1:])]
        if not cuts:
            points = [Fraction(0)]
        else:
            if lo is None:
                points.append(cuts[0] - 1)
            if hi is None:
                points.append(cuts[-1] + 1)
        want = kind == 'exists'
        for x in sorted(points):
            if (lo is not None and (x < lo or x == lo and v.lo_open)) or (hi is not None and (x > hi or x == hi and v.hi_open)):
                continue
            truths = [op(a * x + b, 0) for (a, b), op in parts]
            if all(truths[:-1]) and truths[-1] is want:
                return (want, {v.name: x}) if v.admits(x) else None
        return (not want), None

    def solutions(self):
        sols = self.witnesses = []
        for asg in self.int_candidates():
            if not self.reals:
                sols.append(dict(asg))
                continue
            point = self.linear_point(asg)
            if point is not None:
                sols.extend(self.exact_env(env) for env in point)
                continue
            for hull in self.join_close(self.clusters(self.snap(self.leaves(asg, None), asg)), asg):
                env = dict(asg)
                for v, x in zip(self.reals, hull):
                    env[v.name] = x
                env = self.confirm(env)
                if env is not None:
                    sols.append(env)
            self._flags.add('TESTED')  # one solution per cluster is assumed
        return sols

    def join_close(self, hulls, asg):
        """A double root leaves several clusters around it (the function is below rounding there).
        Clusters less than 1e-6 apart are one root, unless each is proved to hold a root of its own."""
        def own(h):
            pad = [max(x.width, 1e-9 * max(1.0, abs(x.mid))) for x in h]
            return bool(self.newton) and self.kraw_x([I(x.lo - p, x.hi + p) for x, p in zip(h, pad)], asg)[1]

        def close(p, q):
            return max(p.lo, q.lo) - min(p.hi, q.hi) <= 1e-6 * max(1.0, abs(p.mid))
        out = []
        for h in sorted(hulls, key=lambda h: h[0].mid):
            k = next((k for k, o in enumerate(out) if all(close(p, q) for p, q in zip(o, h)) and not (own(o) and own(h))), None)
            if k is None:
                out.append(h)
            else:
                out[k] = [p.hull(q) for p, q in zip(out[k], h)]
        return out

    def confirm(self, env, resolved=None):
        """confirm_point, but a solution next to a corner is refused: the slopes beside the corner may
        satisfy the conditions although there is no derivative at the corner itself. (Without a solution
        beside it there is none at it either: a derivative is never away from all slopes nearby.)"""
        found = self.confirm_point(env, resolved)
        ev = self.ev()
        guarded = [g for g in self.givens if _has_guard(g, ev.defs)] if found is not None else []
        if guarded:
            ev.rough = False
            near = {n: x + I(-1e-9, 1e-9) * max(1.0, abs(x.mid)) if isinstance(x, I) and x.width < 1e-6 * max(1.0, abs(x.mid)) else x
                    for n, x in env.items()}
            for g in guarded:
                try:
                    ev.ev(g, near)
                except (Inconclusive, EmptyDomain):
                    pass
            if ev.rough:
                raise Inconclusive('a solution lies at a point where the function may have no derivative')
        if found is not None and all(x.width < 1e-3 * max(1.0, abs(x.mid)) for x in found.values() if isinstance(x, I)):
            self.at_pole(found, ev, env)
            self.off_excluded(found, env)
        return found

    def off_excluded(self, env, around=None):
        """x != 2 (or x > 2) beside an equation, with the solution enclosure meeting 2: the search cannot tell the
        solution from the excluded point (a double root of x^2 - 4x + 4 there passes the point check), so it is refused.
        Each such condition (and each part joined by `and`) is decided on the enclosure, widened as in at_pole."""
        def parts(g):
            if isinstance(g, tuple) and g and g[0] == 'and':
                for p in g[1:]:
                    yield from parts(p)
            elif isinstance(g, tuple) and g and g[0] == 'cmp' and any(o in ('!=', '<', '>') for o in g[1]):
                yield g
        strict = [p for g in self.givens for p in parts(g)]
        if not strict:
            return
        names = [v.name for v in self.reals]
        near = {n: x + I(-1e-9, 1e-9) * max(1.0, abs(x.mid)) if isinstance(x, I) else x for n, x in env.items()}
        for n in names:
            box = (around or {}).get(n)
            if isinstance(box, I) and isinstance(near.get(n), I) and box.width < 1e-3 * max(1.0, abs(box.mid)):
                near[n] = near[n].hull(box)
        ev = self.ev()
        for g in strict:
            try:
                ok = ev.ev(g, near)
            except (*NOWHERE, Inexact, Inconclusive, FlkError, TypeError, OverflowError):
                ok = None
            if ok is not True:
                raise Inconclusive('a solution near ' + self.near(env) + ' may be a point the conditions exclude')

    def at_pole(self, env, ev, around=None):
        """(x^2 - 9)/(x - 3) comes as near to 6 as you like, but has no value at 3: such a point is no solution.
        `around` is the cluster the point was found in: when it is small, the hole may lie anywhere in it (the point
        found for this example is 3.0000011, where x + 3 = 6.0000011 passes as 6), so it is looked at whole."""
        from . import attain
        names = [v.name for v in self.reals]
        near = {n: x + I(-1e-9, 1e-9) * max(1.0, abs(x.mid)) if isinstance(x, I) else x for n, x in env.items()}
        for n in names:
            box = (around or {}).get(n)
            if isinstance(box, I) and isinstance(near.get(n), I) and box.width < 1e-3 * max(1.0, abs(box.mid)):
                near[n] = near[n].hull(box)
        for g in self.givens:
            for e in g[2] if g[0] == 'cmp' else []:
                try:
                    if attain.has_value(ev, e, names, near):
                        continue
                except (symdiff.NotDifferentiable, *NOWHERE, Inexact, Inconclusive, FlkError, TypeError, OverflowError):
                    continue  # not of a kind whose poles are known
                q = {n: Fraction(x.mid).limit_denominator(1000) if isinstance(x, I) else x for n, x in env.items()}
                try:
                    if all(near[n].contains(q[n]) for n in names) and self.mk('exact').ev(g, q) is True:
                        continue
                except (*NOWHERE, Inexact, Inconclusive, FlkError):
                    pass
                raise Inconclusive('a condition may have no value at the solution near ' + self.near(env))

    def confirm_point(self, env, resolved=None):
        """A cluster of boxes that the enclosures could not exclude: is there a solution in it?
        Returns the point's environment, or None when there is none. A root where the slope is infinite
        (the start of a square root, a cusp) fails the point check at the cluster's midpoint although it
        is there, so the cluster is searched again far more finely. A cluster that can be neither
        confirmed nor excluded raises Inconclusive: a solution is never left out silently."""
        names = [v.name for v in self.reals]
        point = not (resolved is not None and set(names) - resolved or any(math.isinf(env[n].lo) or math.isinf(env[n].hi) for n in names))
        if self.plausible(env, resolved) and (not point or self.holds({n: I(x.mid) if isinstance(x, I) else x for n, x in env.items()})):
            return env
        if not point:
            return None  # only the filter applies (TESTED)

        def corners(box):
            return [x.mid for x in box], [x.hi for x in box], [x.lo for x in box]

        def at(pt):
            e = dict(env, **{n: I.of(x) for n, x in zip(names, pt)})
            return e if self.plausible(e, resolved) and self.holds(e) else None
        ends = [[v.lo if env[v.name].lo <= v.lo and not v.lo_open else v.hi if env[v.name].hi >= v.hi and not v.hi_open
                 else env[v.name].mid for v in self.reals]]
        simple = [Fraction(env[n].mid).limit_denominator(1000) for n in names]
        if all(I(env[n].lo - 1e-9, env[n].hi + 1e-9).contains(q) for n, q in zip(names, simple)):
            ends.append(simple)
        for pt in ends:
            e = at(pt)
            if e is not None:
                return e
        ev = self.ev()
        stack, left, strict, n, capped = [[]], [], False, 0, False
        for k, q in zip(names, simple):  # cut at the simple point first, so that a pole there is seen as one
            x, c = env[k], float(q)
            stack = [b + [part] for b in stack for part in ([I(x.lo, c), I(c, x.hi)] if x.lo < c < x.hi else [x])]
        while stack:
            n += 1
            if n > 4000:
                left, capped = left or [stack[-1]], True
                break
            ev.tick()
            box = stack.pop()
            if self.check(dict(env, **dict(zip(names, box))), ev) == 'out':
                continue
            k = max(range(len(box)), key=lambda j: box[j].width / max(1.0, abs(box[j].mid)))
            m = box[k].mid
            if box[k].width <= 1e-15 * max(1.0, abs(m)) or not box[k].lo < m < box[k].hi:
                left.append(box)
                continue
            stack += [box[:k] + [I(box[k].lo, m)] + box[k + 1:], box[:k] + [I(m, box[k].hi)] + box[k + 1:]]
        close = math.inf
        for box in left:
            for pt in corners(box):
                e = at(pt)
                if e is not None:
                    return e
                strict = strict or self.on_boundary
                close = min(close, self.error_at(env, pt))
        if not left or strict:
            return None  # excluded, or it lies on the boundary of a strict condition (TESTED)
        # far: at the cluster's two ends only. Its midpoint can lie closer to a root than every box left over (with
        # (x - 1)*(x - 10^15) = 0 it did), and then a root looked like a pole and was dropped (count 1, TESTED)
        hull = [env[k] for k in names]
        far = min(self.error_at(env, pt) for pt in ([x.lo for x in hull], [x.hi for x in hull]))
        if close > 1e-2 and close >= 0.9 * far:
            return None  # far from met, and not better met nearer to it: a pole or a jump, not a root (TESTED)
        raise Inconclusive('cannot confirm or exclude a solution near %s' % self.near(env))

    def holds(self, pt):
        """Every equation is met at this point, to numerical accuracy; undecided is not enough."""
        ev = self.ev()
        try:
            for w in self.guards:
                ev.ev(w, pt)  # no value where a derivative may not exist
            return all(_near(g, ev, pt) and all(p.width < math.inf for e in (g[2] if g[0] == 'cmp' else []) for p in _parts(ev.ev(e, pt)))
                       for g in self.givens if _has_equality(g))
        except (EmptyDomain, FlkError, Inexact, Inconclusive, ZeroDivisionError, OverflowError, TypeError):
            return False

    def error_at(self, env, pt):
        """How far the equations are from being met at a point; infinite where that has no value."""
        ev, worst = self.ev(), 0.0
        e = dict(env, **{v.name: I.of(x) for v, x in zip(self.reals, pt)})
        try:
            for w in self.guards:
                ev.ev(w, e)
        except (*NOWHERE, Inexact, Inconclusive, OverflowError):
            return math.inf  # perhaps no derivative here; the slopes beside it are looked at anyway
        ev.rough = False
        try:
            for g in self.givens:
                if g[0] == 'cmp' and g[1] == ['=']:
                    pairs = _pairs(g, ev, e)
                    if pairs is None:
                        return math.inf  # one side has left the real numbers
                    for a, b in pairs:
                        worst = max(worst, abs(a.mid - b.mid) if a.width + b.width < math.inf else math.inf)
        except (*NOWHERE, OverflowError):
            return math.inf
        except (Inexact, Inconclusive) as ex:
            if ev.rough:
                return math.inf  # the same, inside the condition
            raise Inconclusive('cannot confirm or exclude a solution near %s: %s' % (self.near(env), ex))
        return worst

    def near(self, env):
        return ', '.join('%s = %.10g' % (v.name, env[v.name].mid) for v in self.reals)

    def snap(self, leaves, asg):
        """Exact root snapping, per cluster of leaves. Inflate the cluster hull a little and prove
        with Krawczyk that it holds exactly one root; if a nearby rational point satisfies every
        equality EXACTLY, it is that root, so the other conditions are decided exactly there.
        A cluster whose exact root violates a condition is dropped (sound)."""
        if not self.newton or not leaves:
            return leaves
        eqs = [g for g in self.givens if g[0] == 'cmp' and g[1] == ['=']]
        if not eqs:
            return leaves
        ex = self.mk('exact')
        out = []
        for hull, members in self.clusters(leaves, members=True):
            drop = False
            if all(not (math.isinf(x.lo) or math.isinf(x.hi)) for x in hull):
                pad = [max(x.width, 1e-9 * max(1.0, abs(x.mid))) for x in hull]
                Xin = [I(x.lo - p, x.hi + p) for x, p in zip(hull, pad)]
                K, unique = self.kraw_x(Xin, asg)
                if unique:
                    pt = dict(asg)
                    for v, x in zip(self.reals, Xin):
                        q = Fraction(x.mid).limit_denominator(10000)
                        if not (x.lo <= q <= x.hi):
                            pt = None
                            break
                        pt[v.name] = q
                    if pt is not None:
                        try:
                            if all(ex.ev(g, pt) is True for g in eqs):
                                drop = any(ex.ev(g, pt) is False for g in self.givens)
                        except MemoryError:
                            raise
                        except Exception:
                            drop = False
            if not drop:
                out.extend(leaves[i] for i in members)
        return out

    def plausible(self, env, resolved=None):
        """Point check at the cluster midpoint (TESTED filter). With `resolved`, only the
        givens whose unknowns are all resolved are checked."""
        ev = self.ev()
        pt = {k: (I(v.mid) if isinstance(v, I) else v) for k, v in env.items()}
        names = {v.name for v in self.reals}
        self.on_boundary, jumps = False, []
        for g in self.givens:
            if resolved is not None and any(symdiff.free_in(g, n) for n in names - resolved):
                continue
            if _calls(g, DISCONT):
                r = self.beside_jump(g, pt, ev)
                if r is False:
                    return False
                if r is None:
                    jumps.append(g)
                continue
            ev.rough = False
            try:
                r = ev.ev(g, pt)
            except EmptyDomain:
                return False
            except Inconclusive as ex:
                if 'time limit' in str(ex) or names - set(pt) or resolved is not None and names - resolved or not (_has_equality(g) or ev.rough):
                    raise
                continue  # an equation is asked again by holds, which says no; a corner is looked at by confirm
            if r is False and not (_has_equality(g) and _near(g, ev, pt)):
                return False
            if g[0] == 'cmp' and len(g[1]) == 1 and g[1][0] in ('<', '>'):
                a = I.of(creal(ev.ev(g[2][0], pt))).mid
                b = I.of(creal(ev.ev(g[2][1], pt))).mid
                if abs(a - b) <= 1e-8 * max(1.0, abs(a), abs(b)):
                    self.on_boundary = True
                    return False  # numerically on the boundary of a strict condition
        smooth = [g for g in self.givens if _has_equality(g) and not _calls(g, DISCONT)]
        if jumps and smooth and all(_near(g, ev, pt) for g in smooth):
            raise Inconclusive('a condition jumps at the solution near ' + self.near({k: I.of(v) for k, v in pt.items()}))
        return True

    def beside_jump(self, g, pt, ev):
        """A condition with floor, sgn, rank, ... at a point that is known to about 1e-9: True or False where that is
        certain, None if it may change right there. An exact root nearby decides it exactly."""
        box = {k: x + I(-1e-9, 1e-9) * max(1.0, abs(x.mid)) if isinstance(x, I) else x for k, x in pt.items()}
        try:
            r = ev.ev(g, box)
        except NOWHERE:
            return False
        except Inconclusive as ex:
            if 'time limit' in str(ex):
                raise
            r = None
        if r is not None:
            return r
        near = {k: Fraction(x.mid).limit_denominator(1000) if isinstance(x, I) else x for k, x in pt.items()}
        smooth = [h for h in self.givens if _has_equality(h) and not _calls(h, DISCONT)]
        if smooth and all(not isinstance(box[k], I) or box[k].contains(q) for k, q in near.items()):
            ex = self.mk('exact')
            try:
                if all(ex.ev(h, dict(near)) is True for h in smooth):
                    return ex.ev(g, dict(near))
            except NOWHERE:
                return False
            except (Inexact, Inconclusive):
                pass
        steps = []
        _collect(g, DISCONT, steps)
        try:
            if all(x.width < 1e-6 for s in steps for x in _parts(ev.ev(s, box))):
                return True if _has_equality(g) and _near(g, ev, pt) else ev.ev(g, pt)  # no jump here
        except (*NOWHERE, Inconclusive):
            pass
        return None

    def tighten(self, target):
        """Narrow the domains to what conditions such as x < 0 or x <= 2pi leave; one turn is enough where
        everything repeats after it."""
        from . import attain, converge
        ev, out = self.ev(), []
        for v in self.reals:
            lo, hi, lo_open, hi_open = v.lo, v.hi, v.lo_open, v.hi_open
            for g in self.givens:
                if g[0] != 'cmp':
                    continue
                for op, a, b in zip(g[1], g[2], g[2][1:]):
                    if b == ('name', v.name):
                        op, a, b = {'<': '>', '<=': '>=', '>': '<', '>=': '<='}.get(op), b, a
                    if a != ('name', v.name) or op not in ('<', '<=', '>', '>=') or any(symdiff.free_in(b, w.name) for w in self.vars):
                        continue
                    try:
                        c = I.of(converge.number(ev, b, {}))
                    except (converge.Unknown, EmptyDomain, FlkError, Inexact, Inconclusive, ZeroDivisionError, OverflowError, TypeError):
                        continue
                    if op in ('<', '<=') and (c.hi, not (op == '<' and c.lo == c.hi)) < (hi, not hi_open):
                        hi, hi_open = c.hi, op == '<' and c.lo == c.hi
                    if op in ('>', '>=') and (-c.lo, not (op == '>' and c.lo == c.hi)) < (-lo, not lo_open):
                        lo, lo_open = c.lo, op == '>' and c.lo == c.hi
            if math.isinf(lo) and math.isinf(hi):
                try:
                    n = attain.turns([self.flat(target)] + self.givens0, v.name)
                    if n:
                        lo, hi = 0.0, math.nextafter(n * 6.283185307179587, math.inf)
                        lo_open = hi_open = False
                except (symdiff.NotDifferentiable, *attain.BAD):
                    pass
            if (lo, hi, lo_open, hi_open) == (v.lo, v.hi, v.lo_open, v.hi_open) or not lo < hi:
                out.append(v)
            else:
                out.append(type(v)(v.name, v.kind, lo, hi, lo_open, hi_open))
        self.reals = out

    def flat(self, target):
        """The target with definitions, derivatives and short sums written out."""
        from . import attain
        if id(target) not in self.plain:
            ev = self.ev()
            self.plain[id(target)] = attain.unrolled(symdiff.expand_deriv(symdiff.inline(target, ev.defs, ev.lets)))
        return self.plain[id(target)]

    def equals(self, spot, c):
        """Is the constant c proved to be the extreme value that `optimum` found (spot: what it left in self.spot)?"""
        from . import attain
        return self.exact_peak(*spot, claim=symdiff.fold(attain.unrolled(c))) is not None

    def reaches(self, spot, c):
        """Is the constant c reached by an exact point that every condition allows: then max >= c (min <= c).
        The point is the best one the search found, with each real unknown rounded to a simple fraction strictly
        inside its domain; every condition must hold there exactly, and the value there is compared with c exactly
        or by enclosures that decide it. Integer unknowns are not handled."""
        target, sgn, at, _ = spot
        if self.ints or not at:
            return False
        names = [v.name for v in self.reals]
        if not all(n in at for n in names):
            return False
        ex, iv = self.mk('exact'), self.ev()
        try:
            cv = I.of(creal(iv.ev(c, {})))
        except (EmptyDomain, FlkError, Inexact, Inconclusive, NoValue, ZeroDivisionError, OverflowError, ValueError, TypeError) as e:
            if 'time limit' in str(e):
                raise
            return False
        tried = set()
        for den in (1, 2, 3, 4, 5, 6, 8, 10, 12, 16, 100, 1000):
            pt = {}
            for v in self.reals:
                x = Fraction(at[v.name].mid).limit_denominator(den)
                gap = 1e-9 * max(1.0, abs(float(x)))
                if not (v.lo + gap < x < v.hi - gap):
                    break
                pt[v.name] = x
            else:
                key = tuple(sorted(pt.items()))
                if key in tried:
                    continue
                tried.add(key)
                try:
                    if not all(ex.ev(g, dict(pt)) is True for g in self.givens):
                        continue
                    f = ex.ev(target, dict(pt))
                    cx = ex.ev(c, {})
                    if isinstance(f, (int, Fraction)) and isinstance(cx, (int, Fraction)) and not isinstance(f, bool):
                        if (f >= cx) if sgn == 1 else (f <= cx):
                            return True
                        continue
                    fv = I.of(creal(iv.ev(target, {n: I.of(q) for n, q in pt.items()})))
                    if (fv.lo >= cv.hi) if sgn == 1 else (fv.hi <= cv.lo):
                        return True
                except (EmptyDomain, FlkError, Inexact, Inconclusive, NoValue, ZeroDivisionError, OverflowError, ValueError, TypeError) as e:
                    if 'time limit' in str(e):
                        raise
                    continue
        return False

    def peak_witness(self, target, point, expected, symbol=None):
        """The algebra proves the bound. Check attainment on the original expressions."""
        from . import attain
        if not all(v.admits(point[v.name]) for v in self.reals):
            return False
        for mode in ('exact', 'interval'):
            if mode == 'exact' and any(isinstance(t, I) for t in point.values()):
                continue
            ev = self.mk(mode)
            ev.flags, ev.letcache = set(), {}
            edge = ev.unhandled()
            try:
                for g in self.original_givens:
                    result = ev.ev(g, dict(point))
                    if result is True:
                        continue
                    # Comparing two enclosures of the same exact endpoint can
                    # be undecided. Accept only the identical, closed bound.
                    name = ('name', self.reals[0].name)
                    if not (result is None and symbol is not None and g[0] == 'cmp'
                            and g[1] in (['<='], ['>='])
                            and g[2] in ([name, symbol], [symbol, name])):
                        return False
                raw = creal(ev.ev(target, dict(point)))
                if ev.unhandled() != edge or 'TESTED' in ev.flags:
                    return False
                if type(raw) in (int, Fraction):
                    return expected is None or raw == expected
                # The symbolic proof supplies equality for irrational witnesses.
                # Demand a finite, unclipped real evaluation as a domain check.
                return (isinstance(raw, I) and math.isfinite(raw.width)
                        and (expected is None or raw.lo <= expected <= raw.hi))
            except Inexact:
                continue
            except attain.BAD as ex:
                if 'time limit' in str(ex):
                    raise
                return False
        return False

    def at_ones(self, target, sgn):
        """Several positive unknowns: the extreme value, if it is reached where all of them are 1 and proved there. Else None."""
        from . import attain
        if self.ints or len(self.reals) < 2 or not all(0 <= v.lo < 1 < v.hi and (v.lo > 0 or v.lo_open) for v in self.reals):
            return None
        ones = {v.name: Fraction(1) for v in self.reals}
        try:
            e = self.flat(target)
            v = attain.least_at_ones(e if sgn == -1 else ('neg', e), [v.name for v in self.reals])
            if v is None or not self.peak_witness(target, ones, -sgn * v):
                return None
        except (symdiff.NotDifferentiable, *attain.BAD) as ex:
            if 'time limit' in str(ex):
                raise
            return None
        self.witnesses = [{n: I.of(q) for n, q in ones.items()}]
        return I.of(-sgn * v)

    def exact_peak(self, target, sgn, best, rest, claim=None):
        """One unknown: is the extreme value a rational number that is certainly reached?"""
        from . import attain
        if self.ints or len(self.reals) != 1 or self.has_eq or best is None:
            return None
        v, ev = self.reals[0], self.ev()
        near = [best[v.name].mid] + [c for c in (v.lo, v.hi) if math.isfinite(c)] + [env[v.name].mid for _, env in rest[:200] if env[v.name].width < 1e-3]

        def feasible(p, candidate):
            P = I.of(creal(ev.ev(p, {})))
            # an open end such as pi/2 is known to rounding only: what is next to it does not count as inside
            gap = 1e-9 * max(1.0, abs(P.mid))
            if P.lo < v.lo or P.hi > v.hi or P.lo <= v.lo + gap and v.lo_open or P.hi >= v.hi - gap and v.hi_open:
                return False
            point = p[1] if p[0] == 'num' else P
            return self.peak_witness(target, {v.name: point}, None if claim else candidate, p)
        try:
            return attain.exact_peak(ev, self.flat(target), sgn, v.name, v.lo, v.hi, near, feasible,
                                     lambda X: self.check({v.name: X}, ev) == 'out', {}, claim)
        except (symdiff.NotDifferentiable, *attain.BAD) as ex:
            if 'time limit' in str(ex):
                raise
            return None

    def optimum(self, target, which):
        sgn = 1 if which in ('max', 'sup') else -1
        self.spot = None
        if not self.ints and len(self.reals) == 1:
            from . import attain
            var = self.reals[0]
            if var.lo == -math.inf and var.hi == math.inf:
                peak = attain.step_peak(self.mk('exact'), target, self.original_givens, var.name, sgn)
                if peak is not None:
                    value, point = peak
                    self.witnesses = [{var.name: I.of(point)}]
                    return value
        v = self.at_ones(target, sgn)
        if v is not None:
            return v
        self.tighten(target)
        best, at, open_ = [], [], []
        undefined = False
        for asg in self.int_candidates():
            if not self.reals:
                try:
                    val = I.of(creal(self.mk('interval').ev(target, dict(asg))))
                except NOWHERE:
                    undefined = True
                    continue  # optimise over the defined part of the domain
                best.append(val)
                at.append(dict(asg))
                open_.append([])
                continue
            best.append(self.bb(target, asg, sgn))
            at.append(self.best_env)
            open_.append(self.rest)
        if not best:
            if undefined:
                raise Inconclusive('target undefined at every feasible integer assignment')
            raise Refuted('no feasible point')
        k = max(range(len(best)), key=lambda j: best[j].lo if sgn == 1 else -best[j].hi)
        self.witnesses = [at[k]] if at[k] is not None else []
        self.spot = target, sgn, at[k], open_[k]
        if which in ('max', 'min'):
            top = best[k].lo if sgn == 1 else -best[k].hi
            for rest in open_:
                rest = [r for r in rest if r[0] > top]
                if rest and self.ints:
                    # Each group of remaining boxes came from one integer
                    # assignment. Restore its constraints for attainment.
                    self.specialize({v.name: rest[0][1][v.name] for v in self.ints})
                if rest and self.reached_in(target, {n: I(min(e[n].lo for _, e in rest), max(e[n].hi for _, e in rest)) if n in {v.name for v in self.reals}
                                                     else q for n, q in rest[0][1].items()}):
                    continue  # one closed box around them all
                for ub, env in sorted(rest, key=lambda r: -r[0]):
                    if not self.reached(target, env, sgn, top):
                        v = self.exact_peak(target, sgn, at[k], rest)
                        if v is not None:
                            self.witnesses = [{self.reals[0].name: I.of(creal(self.ev().ev(v[1], {})))}]
                            return I.of(v[0])
                        if not math.isfinite(ub):
                            raise Inconclusive('cannot prove attainment on the original domain: no finite bound on a remaining box')
                        raise Inconclusive('cannot prove that the %s is reached: the values come up to %.10g (%s asks for that bound)'
                                           % ({'max': 'greatest value', 'min': 'least value'}[which], sgn * ub, {'max': 'sup', 'min': 'inf'}[which]))
        if sgn == 1:
            return I(max(b.lo for b in best), max(b.hi for b in best))
        return I(min(b.lo for b in best), min(b.hi for b in best))

    def reached(self, target, env, sgn, top):
        """Is the supremum over this box certainly reached, if values above top occur in it? A box where
        that is not clear is cut up: only the parts that may hold such values count."""
        ev, stack, n = self.ev(), [env], 0
        while stack:
            env = stack.pop()
            if self.reached_in(target, env):
                continue
            n += 1
            xs = {v.name: env[v.name] for v in self.reals}
            k = max(xs, key=lambda q: xs[q].width / max(1.0, abs(xs[q].mid)))
            if n > 2000 or not xs[k].width < math.inf or xs[k].width <= 1e-12 * max(1.0, abs(xs[k].mid)):
                return False
            for part in (I(xs[k].lo, xs[k].mid), I(xs[k].mid, xs[k].hi)):
                e = dict(env, **{k: part})
                try:
                    if self.check(e, ev) == 'out':
                        continue
                    v = I.of(creal(ev.ev(target, e)))
                except EmptyDomain:
                    continue
                if (v.hi if sgn == 1 else -v.lo) > top:
                    stack.append(e)
        return True

    def reached_in(self, target, env):
        """Is the supremum over this box certainly reached in it, if it lies in it at all?"""
        from . import attain
        ev = self.ev()
        ev.tick()
        names = [v.name for v in self.reals]
        try:
            tgt = self.flat(target)
            for v in self.reals:
                x = env[v.name]
                if v.lo_open and x.lo <= v.lo and not math.isinf(v.lo) or v.hi_open and x.hi >= v.hi and not math.isinf(v.hi):
                    return False
                if (math.isinf(x.lo) or math.isinf(x.hi)) and not all(attain.periodic(e, v.name) for e in [tgt] + self.givens):
                    return False
            return all(attain.closed(ev, g, names, env) for g in self.givens) and attain.continuous(ev, tgt, names, env)
        except attain.BAD as ex:
            if 'time limit' in str(ex):
                raise
            return False

    def equations(self):
        """Each condition l = r that holds outright: [(l - r, its slopes or None, [(x, what x must be)])]."""
        out = []
        for g in self.givens:
            if g[0] != 'cmp' or g[1] != ['=']:
                continue
            f = symdiff.sub(g[2][0], g[2][1])
            grad, solved = None, []
            try:
                if not symdiff.has_nonsmooth(f) and not _has_special(f):
                    grad = [symdiff.fold(symdiff.d(f, v.name)) for v in self.reals]
                    for v, c in zip(self.reals, grad):
                        if c[0] == 'num' and c[1] != 0:
                            rest = symdiff.fold(symdiff.subst(f, {v.name: symdiff.ZERO}))
                            solved.append((v.name, symdiff.div(('neg', rest), c)))
            except symdiff.NotDifferentiable:
                grad = None
            out.append((f, grad, solved))
        return out

    def contract(self, env, ev):
        """Shrink each unknown to what a linear equation leaves of it; None if nothing is left."""
        for _, _, solved in self.eqs:
            for x, e in solved:
                try:
                    v = I.of(creal(ev.ev(e, env)))
                except (EmptyDomain, FlkError, Inexact, ZeroDivisionError, OverflowError):
                    continue
                lo, hi = max(v.lo, env[x].lo), min(v.hi, env[x].hi)
                if lo > hi:
                    return None
                if math.isfinite(lo) or math.isfinite(hi):
                    env = dict(env, **{x: I(lo, hi)})
        return env

    def certified(self, env, ev):
        """A small box that certainly contains a feasible point, near the middle of env. One equation: the other
        unknowns stay fixed, and the two sides change order across the box, so they are equal somewhere in it."""
        from . import attain
        if len(self.eqs) != 1 or self.eqs[0][1] is None or sum(_has_equality(g) for g in self.givens) != 1:
            return None
        f, grad, _ = self.eqs[0]
        at = dict(env, **{v.name: I(env[v.name].mid) for v in self.reals})
        if any(not math.isfinite(at[v.name].lo) for v in self.reals):
            return None
        try:
            slopes = [I.of(creal(ev.ev(g, at))).mid for g in grad]
            k = max(range(len(grad)), key=lambda j: abs(slopes[j]))
            v = self.reals[k]
            x = at[v.name].lo
            for _ in range(12):
                here = dict(at, **{v.name: I(x)})
                step = I.of(creal(ev.ev(f, here))).mid / I.of(creal(ev.ev(grad[k], here))).mid
                x -= step
                if abs(step) <= 1e-15 * max(1.0, abs(x)):
                    break
            for r in (1e-15, 1e-13, 1e-11):
                X = I(x - r * max(1.0, abs(x)), x + r * max(1.0, abs(x)))
                if X.lo < v.lo or X.hi > v.hi or X.lo <= v.lo and v.lo_open or X.hi >= v.hi and v.hi_open:
                    return None
                l, h = (I.of(creal(ev.ev(f, dict(at, **{v.name: I(q)})))) for q in (X.lo, X.hi))
                if l.hi < 0 < h.lo or h.hi < 0 < l.lo:
                    here = dict(at, **{v.name: X})
                    if attain.continuous(ev, f, [v.name], here) and all(ev.ev(g, here) is True for g in self.givens if not _has_equality(g)):
                        return here
                    return None
        except Inconclusive as ex:
            if 'time limit' in str(ex):
                raise
        except (EmptyDomain, FlkError, Inexact, ZeroDivisionError, OverflowError, TypeError, ValueError, AttributeError):
            pass
        return None

    def multipliers(self, grad, at, ev):
        """Numbers l_i that make the slopes of target - sum l_i * equation_i small at a point (least squares)."""
        rows = [[I.of(creal(ev.ev(g, at))).mid for g in eq[1]] for eq in self.eqs]
        g = [I.of(creal(ev.ev(q, at))).mid for q in grad]
        n = len(rows)
        m = [[sum(p * q for p, q in zip(r, w)) for w in rows] + [sum(p * q for p, q in zip(r, g))] for r in rows]
        for i in range(n):
            k = max(range(i, n), key=lambda j: abs(m[j][i]))
            m[i], m[k] = m[k], m[i]
            for j in range(n):
                if j != i:
                    c = m[j][i] / m[i][i]
                    m[j] = [p - c * q for p, q in zip(m[j], m[i])]
        out = [m[i][n] / m[i][i] for i in range(n)]
        return out if all(math.isfinite(l) for l in out) else [0.0] * n

    def centered(self, tgt, grad, box, base, ev, natural, env=None):
        """Mean-value form f(m) + sum f_j(X) (X_j - m_j), intersected with the natural enclosure. Where equations
        hold, f - sum l_i * equation_i has the same values for all numbers l_i, and flatter slopes for the right ones."""
        if grad is None:
            return natural
        try:
            X = [(env or {}).get(v.name) or v.x_of(*c) for v, c in zip(self.reals, box)]
            if any(math.isinf(x.lo) or math.isinf(x.hi) for x in X):
                return natural
            menv, xenv = dict(base), dict(base)
            for v, x in zip(self.reals, X):
                menv[v.name] = I(x.mid)
                xenv[v.name] = x
            eqs = [q for q in self.eqs if q[1] is not None]
            ls = []
            if eqs and len(eqs) == len(self.eqs):
                try:
                    ls = self.multipliers(grad, menv, ev)
                except (ZeroDivisionError, OverflowError):
                    pass
            acc = I.of(creal(ev.ev(tgt, menv)))
            for l, (f, _, _) in zip(ls, eqs):
                acc = acc - I(l) * I.of(creal(ev.ev(f, menv)))
            for j, (x, gj) in enumerate(zip(X, grad)):
                slope = I.of(creal(ev.ev(gj, xenv)))
                for l, (_, fg, _) in zip(ls, eqs):
                    slope = slope - I(l) * I.of(creal(ev.ev(fg[j], xenv)))
                acc = acc + slope * (x - I(x.mid))
            lo, hi = max(acc.lo, natural.lo), min(acc.hi, natural.hi)
            return I(lo, hi) if lo <= hi else natural
        except MemoryError:
            raise
        except Exception:
            return natural

    def tail_values(self, tgt, base, sgn):
        """Upper bounds over the parts of the domain that the search leaves out: beyond e^T, and beside an open end."""
        from . import attain
        ev, out = self.ev(), []
        for v in self.reals:
            for tail in v.tails:
                env = dict(base, **{w.name: w.full() for w in self.reals})
                env[v.name] = tail
                env = self.contract(env, ev)
                if env is None or self.check(env, ev) == 'out':
                    continue
                inner = tail.lo if math.isinf(tail.hi) or tail.hi == v.hi else tail.hi
                try:
                    b = attain.tail_bound(ev, tgt, v.name, tail, inner, env)
                except EmptyDomain:
                    continue
                out.append((b.hi if sgn == 1 else -b.lo, env))
        return out

    def bb(self, target, base, sgn):
        self.specialize(base)
        ev = self.ev()
        tgt, grad = target, None
        try:
            tgt = symdiff.peval(symdiff.expand_deriv(symdiff.inline(target, ev.defs, ev.lets)), lambda e: None)
            if not symdiff.has_nonsmooth(tgt) and not _has_special(tgt):
                grad = [symdiff.d(tgt, v.name) for v in self.reals]
        except MemoryError:
            raise
        except Exception:
            tgt, grad = target, None
        # no check_tails here: the far parts of an infinite domain are bounded below (tail_values) and their bounds
        # enter the enclosure; for max and min, optimum refuses unless every part that may beat the best value reaches it
        self.eqs = self.equations()
        heap, cnt, tiny = [], 0, []
        for r in self.roots():
            cnt += 1
            heap.append((-math.inf, cnt, r))
        heapq.heapify(heap)
        best_lo, n, tested = -math.inf, 0, self.has_eq
        self.best_env = None  # where the best certified value was found
        ck = checkpoint.store
        if ck:
            key = self.search_name('bb', sorted(base.items()), target, sgn)
            state = ck.load(key)
            if state:
                heap = [(u, c, box) for (u, c, _), box in zip(state['heap'], checkpoint.boxes([h[2] for h in state['heap']]))]
                cnt, n, best_lo, tested = state['cnt'], state['n'], state['best'], state['tested']
                self.best_env = checkpoint.unpack(state['at'])
                tiny = [(u, checkpoint.unpack(e)) for u, e in state['tiny']]
                self.restore_flags(state)
        while heap:
            if ck and ck.due():
                ck.save(key, dict(self.flag_state(), heap=heap, cnt=cnt, n=n, best=best_lo, tested=tested,
                                  at=checkpoint.pack(self.best_env), tiny=[(u, checkpoint.pack(e)) for u, e in tiny]))
            n += 1
            if n > BUDGET:
                break
            ev.tick()
            negub, _, box = heapq.heappop(heap)
            if negub != -math.inf and -negub <= best_lo + 1e-12 * max(1.0, abs(best_lo)):
                heapq.heappush(heap, (negub, cnt, box))
                break
            env = self.contract(self.box_env(box, base), ev)
            if env is None or self.check(env, ev) == 'out':
                continue
            try:
                tv = I.of(creal(ev.ev(target, env)))
            except EmptyDomain:
                continue
            tv = self.centered(tgt, grad, box, base, ev, tv, env)
            ub = tv.hi if sgn == 1 else -tv.lo
            if ub <= best_lo:
                continue
            mid = tuple((p, a / 2 + b / 2, a / 2 + b / 2) for p, a, b in box)
            menv = self.box_env(mid, base)
            if not self.has_eq and self.check(menv, ev) == 'in':
                try:
                    mv = I.of(creal(ev.ev(target, menv)))
                    new = mv.lo if sgn == 1 else -mv.hi
                    if new > best_lo:
                        best_lo, self.best_env = new, menv
                except EmptyDomain:
                    pass
            there = self.certified(env, ev) if self.eqs else None
            if there is not None:
                try:
                    mv = I.of(creal(ev.ev(target, there)))
                    new = mv.lo if sgn == 1 else -mv.hi
                    if new > best_lo:
                        best_lo, self.best_env, tested = new, there, False
                except EmptyDomain:
                    pass
            if self.size(box) < 1e-10:
                tiny.append((ub, env))
                if self.has_eq:
                    new = tv.lo if sgn == 1 else -tv.hi
                    if new > best_lo:
                        best_lo, self.best_env, tested = new, env, True
                continue
            kids = self.split(box)
            if kids is None:
                tiny.append((ub, env))
                continue
            for k in kids:
                cnt += 1
                heapq.heappush(heap, (-ub, cnt, k))
        ub_all, rest = -math.inf, tiny
        for negub, _, box in heap:
            env = self.contract(self.box_env(box, base), ev)
            try:
                if env is None or self.check(env, ev) == 'out':
                    continue
                tv = I.of(creal(ev.ev(target, env)))
            except EmptyDomain:
                continue
            rest.append((min(-negub, tv.hi if sgn == 1 else -tv.lo), env))  # the search may have found a better bound
        rest += self.tail_values(tgt, base, sgn)
        ub_all = max([ub_all] + [ub for ub, _ in rest])
        self.rest = [r for r in rest if r[0] > best_lo]
        if best_lo == -math.inf:
            raise Inconclusive('no certified feasible point found')
        self._flags.add('TESTED' if tested else 'BOUNDED')
        lo, hi = best_lo, max(ub_all, best_lo)
        return I(lo, hi) if sgn == 1 else I(-hi, -lo)


EXPENSIVE = {'rank': 50, 'integral': 40, 'area2': 60, 'identity': 30, 'antiderivative': 30, 'substitution': 30, 'telescope': 30, 'closed_form': 40, 'limit': 30, 'suminf': 30,
             'roots': 60, 'det': 5, 'inv': 8, 'adj': 8}


def _entries(v):
    v = creal(v)
    return [y for x in v for y in _entries(x)] if isinstance(v, list) else [v]


def _degree(e, unknowns, lets):
    """An upper bound for the degree of e in the unknowns, from its structure; 99 = not polynomial
    or not known. Sums of products and dot products of such expressions are followed."""
    t = e[0]
    if t in ('num', 'str', 'const'):
        return 0
    if t == 'name':
        return 1 if e[1] in unknowns else 99 if e[1] in lets else 0
    if t == 'neg':
        return _degree(e[1], unknowns, lets)
    if t == 'list':
        return max([_degree(x, unknowns, lets) for x in e[1]] or [0])
    if t == 'bin':
        a, b = _degree(e[2], unknowns, lets), _degree(e[3], unknowns, lets)
        if e[1] in '+-':
            return max(a, b)
        if e[1] == '*':
            return min(99, a + b)
        if b == 0 and (a == 0 or e[1] == '/'):
            return a
        if e[1] == '^' and e[3][0] == 'num' and e[3][1].denominator == 1 and e[3][1] > 0:
            return min(99, a * int(e[3][1]))
        return 99
    if t == 'index':
        return _degree(e[1], unknowns, lets) if _degree(e[2], unknowns, lets) == 0 else 99
    if t == 'call' and e[1] in ('dot', 'cross'):
        return min(99, sum(_degree(x, unknowns, lets) for x in e[2]))
    names = set()
    _all_names(e, names)
    return 99 if names & (unknowns | lets) else 0


def _block_safe(e, ints, lets, defs):
    """Is e plain real arithmetic in the integer unknowns `ints`: + - * /, powers with an exponent free of them, and
    the functions of BLOCK_FNS? Then an enclosure of e over a block of real numbers also encloses its value at each
    whole number in the block. Whole-number-only operations ((-1)^n, factorial, mod, floor, ...), functions with a
    restricted domain (sqrt, log, ...), user functions and other names are refused."""
    t = e[0]
    if t in ('num', 'const'):
        return True
    if t == 'name':
        return e[1] in ints or e[1] in ('pi', 'e') and e[1] not in lets and e[1] not in defs
    if t in ('neg', 'not'):
        return _block_safe(e[1], ints, lets, defs)
    if t == 'bin':
        if e[1] == '^':
            names = set()
            _all_names(e[3], names)
            if names & ints:
                return False
        elif e[1] not in ('+', '-', '*', '/'):
            return False
        return _block_safe(e[2], ints, lets, defs) and _block_safe(e[3], ints, lets, defs)
    if t == 'cmp':
        return all(_block_safe(x, ints, lets, defs) for x in e[2])
    if t in ('and', 'or'):
        return all(_block_safe(x, ints, lets, defs) for x in e[1:])
    if t == 'call':
        return e[1] in BLOCK_FNS and e[1] not in defs and all(_block_safe(x, ints, lets, defs) for x in e[2])
    return False


def _all_names(e, out):
    if isinstance(e, tuple):
        if e[:1] == ('name',):
            out.add(e[1])
        for p in e[1:]:
            _all_names(p, out)
    elif isinstance(e, list):
        for p in e:
            _all_names(p, out)


def _cost(e):
    if not isinstance(e, tuple):
        return 0
    c = 1
    if e[0] == 'call':
        c += EXPENSIVE.get(e[1], 0)
    if e[0] == 'comp':
        c += 20
    for part in e[1:]:
        if isinstance(part, tuple):
            c += _cost(part)
        elif isinstance(part, list):
            c += sum(_cost(q) for q in part if isinstance(q, tuple))
    return c


DISCONT = {'rank', 'floor', 'ceil', 'frac', 'sgn', 'int', 'mod', 'round', 'isprime'}


def _collect(e, names, out):
    """Every call of one of these functions inside e."""
    if isinstance(e, (tuple, list)):
        if isinstance(e, tuple) and e and e[0] == 'call' and e[1] in names:
            out.append(e)
        for part in e:
            _collect(part, names, out)


def _calls(e, names):
    if not isinstance(e, tuple):
        return False
    if e[0] == 'call' and e[1] in names:
        return True
    for part in e[1:]:
        if isinstance(part, tuple) and _calls(part, names):
            return True
        if isinstance(part, list) and any(isinstance(q, tuple) and _calls(q, names) for q in part):
            return True
    return False


def _limit_needs(g):
    """limit(n/d, x, a) = c with d = 0 at a: there is a finite limit only if n = 0 at a. That equation, or None."""
    from .converge import ratio
    if g[0] != 'cmp' or g[1] != ['=']:
        return None
    for e, c in (g[2], g[2][::-1]):
        if e[:2] == ('call', 'limit') and len(e[2]) in (3, 4) and e[2][1][0] == 'name' and not _calls(c, {'limit', 'inf'}) and c != ('name', 'inf'):
            x, a = e[2][1][1], symdiff.fold(e[2][2])
            n, d = ratio(e[2][0])
            if a[0] == 'num' and symdiff.fold(symdiff.subst(d, {x: a})) == symdiff.ZERO and _plain_terms(n) and _plain_terms(d):
                return ('cmp', ['='], [symdiff.fold(symdiff.subst(n, {x: a})), symdiff.ZERO])
    return None


def _plain_terms(e):
    """Continuous everywhere, by its form: sums, products and whole powers of names, numbers, sin, cos and exp."""
    if e[0] in ('num', 'name', 'const'):
        return True
    if e[0] == 'neg':
        return _plain_terms(e[1])
    if e[0] == 'bin' and e[1] in '+-*':
        return _plain_terms(e[2]) and _plain_terms(e[3])
    if e[0] == 'bin' and e[1] == '^':
        return _plain_terms(e[2]) and e[3][0] == 'num' and e[3][1].denominator == 1 and e[3][1] >= 0
    return e[0] == 'call' and e[1] in ('sin', 'cos', 'exp', 'abs') and len(e[2]) == 1 and _plain_terms(e[2][0])


def _unguard(e, special, guards):
    """e with each smooth(v, where) replaced by v; smooth(0, where) goes to guards."""
    if isinstance(e, list):
        return [_unguard(q, special, guards) for q in e]
    if not isinstance(e, tuple) or e[0] == 'comp' or e[0] == 'call' and e[1] in special and e[1] != 'smooth':
        return e
    if e[0] == 'call' and e[1] == 'smooth':
        guards.append(('call', 'smooth', [('num', Fraction(0))] + e[2][1:]))
        return _unguard(e[2][0], special, guards)
    return tuple(_unguard(q, special, guards) for q in e)


def _has_guard(e, defs, seen=frozenset()):
    """Does it take a derivative, itself or through a defined function?"""
    if isinstance(e, tuple) and len(e) > 1 and e[0] == 'call':
        f = e[1]
        if f in ('smooth', 'deriv') or f.endswith("'"):
            return True
        if f in defs and f not in seen and _has_guard(defs[f][1], defs, seen | {f}):
            return True
    return isinstance(e, (tuple, list)) and any(_has_guard(q, defs, seen) for q in e)


def _has_special(e):
    if not isinstance(e, tuple):
        return False
    if e[0] == 'call' and e[1] in ('integral', 'limit', 'suminf', 'limseq', 'identity', 'area2', 'deriv'):
        return True
    for part in e[1:]:
        if isinstance(part, tuple) and _has_special(part):
            return True
        if isinstance(part, list) and any(isinstance(q, tuple) and _has_special(q) for q in part):
            return True
    return False


def _row_choices(Jall, n):
    """Square subsystems to try: first the rows picked by pivoted elimination on the midpoint
    Jacobian (best conditioned), then the leading rows."""
    m = [[x.mid if math.isfinite(x.mid) else 0.0 for x in row] for row in Jall]
    rows, chosen = list(range(len(m))), []
    a = [list(r) for r in m]
    for c in range(n):
        best = max((r for r in rows if r not in chosen), key=lambda r: abs(a[r][c]), default=None)
        if best is None or abs(a[best][c]) < 1e-300:
            break
        chosen.append(best)
        for r in rows:
            if r != best and r not in chosen and a[best][c] != 0:
                f = a[r][c] / a[best][c]
                a[r] = [x - f * y for x, y in zip(a[r], a[best])]
    out = []
    if len(chosen) == n:
        out.append(sorted(chosen))
    lead = list(range(n))
    if len(Jall) >= n and lead not in out:
        out.append(lead)
    return out


def _inv(a):
    n = len(a)
    m = [list(map(float, row)) + [1.0 if i == j else 0.0 for j in range(n)] for i, row in enumerate(a)]
    for c in range(n):
        piv = max(range(c, n), key=lambda r: abs(m[r][c]))
        if abs(m[piv][c]) < 1e-300 or not math.isfinite(m[piv][c]):
            return None
        m[c], m[piv] = m[piv], m[c]
        p = m[c][c]
        m[c] = [x / p for x in m[c]]
        for r in range(n):
            if r != c and m[r][c] != 0:
                f = m[r][c]
                m[r] = [x - f * y for x, y in zip(m[r], m[c])]
    out = [row[n:] for row in m]
    if not all(math.isfinite(x) for row in out for x in row):
        return None
    return out


def _width(v):
    v = creal(v)
    if isinstance(v, I):
        return v.width
    if isinstance(v, CI):
        return max(v.re.width, v.im.width)
    if isinstance(v, list):
        return max([_width(x) for x in v] or [0])
    return 0.0


def _mag(v):
    v = creal(v)
    if isinstance(v, I):
        return max(abs(v.lo), abs(v.hi)) if not math.isinf(v.width) else 1.0
    if isinstance(v, list):
        return max([_mag(x) for x in v] or [1])
    return 1.0


def _touch(p, q):
    eps = 1e-12 * max(1.0, abs(p.mid))
    return p.lo <= q.hi + eps and q.lo <= p.hi + eps


def _has_equality(g):
    if g[0] == 'cmp':
        return '=' in g[1]
    if g[0] in ('and', 'or'):
        return _has_equality(g[1]) or _has_equality(g[2])
    return False


def _parts(v):
    """The real components of a number, complex number, vector or matrix."""
    v = creal(v)
    if isinstance(v, list):
        return [y for x in v for y in _parts(x)]
    if isinstance(v, (QC, CI)):
        return [I.of(v.re), I.of(v.im)]
    return [I.of(v)]


def _pairs(g, ev, env):
    """The real components of both sides of an equation, side by side; None if they do not match.
    A real side has imaginary part 0, but only where the equation itself writes complex numbers:
    elsewhere a complex value means that a real function has left its domain."""
    def pair(u, v):
        u, v = creal(u), creal(v)
        if isinstance(u, list) or isinstance(v, list):
            if not (isinstance(u, list) and isinstance(v, list) and len(u) == len(v)):
                return None
            rows = [pair(x, y) for x, y in zip(u, v)]
            return None if None in rows else [p for r in rows for p in r]
        a, b = _parts(u), _parts(v)
        if len(a) != len(b):
            if not _writes_complex(g, ev, frozenset(env)):
                return None
            a, b = [x + [I(0.0)] * (2 - len(x)) for x in (a, b)]
        return list(zip(a, b))
    return pair(ev.ev(g[2][0], env), ev.ev(g[2][1], env))


def _writes_complex(e, ev, bound=frozenset(), seen=frozenset()):
    """Does the expression contain i or cis, directly or through definitions?"""
    if isinstance(e, (QC, CI)):
        return True
    if isinstance(e, list):
        return any(_writes_complex(x, ev, bound, seen) for x in e)
    if not isinstance(e, tuple) or not e:
        return False
    if e[0] == 'name':
        n = e[1]
        if n in bound or n in seen:
            return False
        return _writes_complex(ev.lets[n], ev, bound, seen | {n}) if n in ev.lets else n == 'i'
    if e[0] == 'comp':
        for v, _ in e[3]:
            bound = bound | set(v if isinstance(v, list) else [v])
        return _writes_complex([e[2], e[4]] + [it for _, it in e[3]], ev, bound, seen)
    if e[0] == 'call':
        f = e[1].rstrip("'")
        if f == 'cis':
            return True
        if f in ev.SPECIAL and f != 'cases':
            bound = bound | {a[1] for a in e[2] if a[0] == 'name'}
        elif f in ev.defs and f not in seen and _writes_complex(ev.defs[f][1], ev, bound | set(ev.defs[f][0]), seen | {f}):
            return True
    return any(_writes_complex(x, ev, bound, seen) for x in e[1:])


def _near(g, ev, pt):
    if g[0] == 'cmp' and g[1] == ['=']:
        pairs = _pairs(g, ev, pt)
        return pairs is not None and all(
            abs(x.mid - y.mid) <= 1e-6 * max(1.0, abs(x.mid), abs(y.mid)) for x, y in pairs)
    return True


class Ode:
    """y' = f(x, y) or y'' = f(x, y, y'), RK4 with step doubling. TESTED."""

    def __init__(self, name, var, order, rhs, x0, inits):
        self.name, self.var, self.order, self.rhs = name, var, order, rhs
        self.x0, self.inits = x0, inits
        self.cache = {}
        self.ranges = {}
        self.paths = {}

    def over(self, ev, t, k=0, depth=0):
        """Bounds for y (k = 0) or y' (k = 1) on the whole interval t, not only at its midpoint: the value
        at the midpoint plus the slope times the distance, where the slope is bounded on a box that the
        solution provably cannot leave (Picard). Without such a box the bounds are infinite."""
        ev.flags.add('TESTED')  # also when the bounds come from the cache
        if t.width == 0:
            return self.point(ev, t.lo)[k]
        key = (t.lo, t.hi)
        if key not in self.ranges:
            self.ranges[key] = self._bounds(ev, t, depth)
        return self.ranges[key][k]

    def _bounds(self, ev, t, depth):
        nowhere = [I(-math.inf, math.inf)] * self.order
        if math.isinf(t.lo) or math.isinf(t.hi):
            return nowhere
        m = t.mid
        try:
            at = self.point(ev, m) if t.width < 1e-9 else self.along(ev, m)
        except Inconclusive as ex:
            if 'time limit' in str(ex) or t.width < 1e-9:
                raise
            return nowhere
        far = t - I(m)
        save, ev.mode = ev.mode, 'interval'
        try:
            box = at
            for _ in range(12):
                env = {self.var: t, self.name: box[0]}
                if self.order == 2:
                    env[self.name + "'"] = box[1]
                slopes = box[1:] + [I.of(creal(ev.ev(self.rhs, env)))]
                new = [a + far * s for a, s in zip(at, slopes)]
                if all(b.lo <= n.lo and n.hi <= b.hi for b, n in zip(box, new)):
                    return new
                grown = [b.hull(n) for b, n in zip(box, new)]
                box = [I(g.lo - 0.1 * g.width - 1e-15, g.hi + 0.1 * g.width + 1e-15) for g in grown]
        except (EmptyDomain, ZeroDivisionError, OverflowError, ValueError, TypeError):
            pass
        finally:
            ev.mode = save
        if depth < 6 and t.lo < m < t.hi:
            halves = [[self.over(ev, h, k, depth + 1) for k in range(self.order)] for h in (I(t.lo, m), I(m, t.hi))]
            return [a.hull(b) for a, b in zip(*halves)]
        return nowhere

    def point(self, ev, t):
        """A single point: solved on its own, unless a path stored for a range already passes it."""
        path = self.paths.get(t > self.start(ev)[0]) if self.paths and t not in self.cache else None
        return self.along(ev, t) if path and abs(t - path[3]) <= abs(path[0] - path[3]) else self.value(ev, t)

    def start(self, ev):
        return I.of(ev.ev(self.x0, {})).mid, [I.of(ev.ev(v, {})).mid for v in self.inits]

    def stepper(self, ev):
        """One Runge-Kutta step (fourth order)."""
        def f(x, ys):
            env = {self.var: I(x), self.name: I(ys[0])}
            if self.order == 2:
                env[self.name + "'"] = I(ys[1])
            r = I.of(creal(ev.ev(self.rhs, env))).mid
            return [ys[1], r] if self.order == 2 else [r]

        def step(x, ys, h):
            k1 = f(x, ys)
            k2 = f(x + h / 2, [a + h / 2 * b for a, b in zip(ys, k1)])
            k3 = f(x + h / 2, [a + h / 2 * b for a, b in zip(ys, k2)])
            k4 = f(x + h, [a + h * b for a, b in zip(ys, k3)])
            return [a + h / 6 * (b + 2 * c + 2 * d + e) for a, b, c, d, e in zip(ys, k1, k2, k3, k4)]
        return step

    def along(self, ev, t):
        """Like value, for many points of one range: a short step from the nearest earlier node of one
        stored path. The error is the largest change at any node when the steps are halved, twice."""
        ev.flags.add('TESTED')
        save, ev.mode = ev.mode, 'interval'
        try:
            x0, y0 = self.start(ev)
            if t == x0:
                return [I.of(y) for y in y0]
            step = self.stepper(ev)
            path = self.paths.get(t > x0)
            if path is None or abs(t - x0) > abs(path[0] - x0):
                old = None
                for k in range(6, 17):
                    n = 2 ** k
                    h, nodes = (t - x0) / n, [y0]
                    for j in range(n):
                        nodes.append(step(x0 + j * h, nodes[-1], h))
                    ev.tick()
                    if old is not None:
                        gap = [max(abs(a[c] - b[c]) for a, b in zip(nodes[::2], old)) for c in range(self.order)]
                        size = max(1.0, max(abs(a[0]) for a in nodes))
                        if gap[0] < 1e-10 * size:
                            break
                    old = nodes
                else:
                    raise Inconclusive('ODE solution did not converge')
                path = self.paths[t > x0] = (t, h, nodes, x0, [2 * g for g in gap])
            _, h, nodes, _, err = path
            j = min(int((t - x0) / h), len(nodes) - 1)
            x = x0 + j * h
            one = step(x, nodes[j], t - x)
            two = step(x + (t - x) / 2, step(x, nodes[j], (t - x) / 2), (t - x) / 2)
            out = []
            for a, b, e in zip(one, two, err):
                e += 2 * abs(a - b) + 1e-12
                out.append(I(b - e, b + e))
            return out
        finally:
            ev.mode = save

    def value(self, ev, t):
        """[y] or [y, y'] at one point."""
        ev.flags.add('TESTED')
        if t in self.cache:
            return self.cache[t]
        save = ev.mode
        ev.mode = 'interval'
        try:
            x0, y0 = self.start(ev)
            step = self.stepper(ev)
            prev = None
            for k in range(6, 17):
                n = 2 ** k
                h = (t - x0) / n
                x, ys = x0, list(y0)
                for _ in range(n):
                    ys = step(x, ys, h)
                    x += h
                ev.tick()
                if prev is not None and abs(ys[0] - prev[0]) < 1e-10 * max(1.0, abs(ys[0])):
                    res = []
                    for a, b in zip(ys, prev):
                        err = max(abs(a - b) * 2, 1e-12)
                        res.append(I(a - err, a + err))
                    self.cache[t] = res
                    return res
                prev = ys
            raise Inconclusive('ODE solution did not converge')
        finally:
            ev.mode = save
