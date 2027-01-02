"""Solver setup, Newton contraction, box checks and integer enumeration."""
import itertools
import math
from fractions import Fraction
from . import checkpoint, symdiff
from .evaluate import CI, QC, FlkError, Inconclusive, Inexact, NOWHERE, NoValue, creal
from .interval import I, EmptyDomain, brink

BLOCK_MIN = 64      # integer searches smaller than this are counted one by one
BLOCK_SHARE = 16    # blocks are given up after one check per this many assignments: then counted one by one
BLOCK_FNS = frozenset({'exp', 'sin', 'cos', 'atan', 'cbrt'})  # defined and continuous on all real numbers


class _Search:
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
            deps = _let_deps(n, e0.lets, e0.defs, freezing=True)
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
            m = {k: node for k, v in asg.items() if (node := symdiff.scalar_literal(v)) is not None}
            gs = []
            for g in self.givens0:
                h = symdiff.subst(g, m, ex.defs) if m else g
                for _ in range(4):  # inline and partially evaluate until nothing changes
                    try:
                        h2 = symdiff.peval(symdiff.expand_deriv(symdiff.inline(h, ex.defs, self.inl_lets)), closed, defs=ex.defs)
                    except MemoryError:
                        raise
                    except Exception:
                        try:
                            h2 = symdiff.peval(h, closed, defs=ex.defs)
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
                    eqs.append(symdiff.subst(g[2][0], m, ev.defs))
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
        for v in self.reals:
            x = env[v.name]
            if not v.admits(x):
                if not v.contains_rational(x, self.mk('exact').defs):
                    return []
        return [env]

    def exact_env(self, env):
        """The same point with enclosures for the real unknowns (the form the re-check expects)."""
        return {k: (I.of(v) if any(k == r.name for r in self.reals) else v) for k, v in env.items()}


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
