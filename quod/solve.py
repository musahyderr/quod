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
from ._solve_solutions import (
    _Solutions, DISCONT, _affine, _linear_roots, _collect, _calls, _has_guard,
    _has_equality, _parts, _pairs, _writes_complex, _neighbourhood, _near,
)
from ._solve_search import (
    _Search, BLOCK_MIN, BLOCK_SHARE, BLOCK_FNS, EXPENSIVE,
    _entries, _degree, _block_safe, _all_names, _cost, _has_special, _row_choices, _inv,
)

BUDGET = 60000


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

    def contains_rational(self, x, defs):
        """Separate exclusion from uncertainty at either declared endpoint."""
        from . import quadratic
        lo, hi, left, right = self.membership
        for k, (bound, strict) in enumerate(((lo, left), (hi, right))):
            if (x < bound if k else x > bound) or not strict and x == bound:
                continue
            if isinstance(bound, Fraction) or not hasattr(self, 'endpoints'):
                return False
            try:
                field = quadratic.Field()
                a, b = quadratic.value(self.endpoints[k], {}, field)
                sign = field.sign((x - a, -b)) * (-1 if k else 1)
            except quadratic.Unsupported:
                raise Inconclusive('cannot decide membership at a domain endpoint')
            if 'sqrt' in defs:
                raise Inconclusive('cannot decide membership at a domain endpoint')
            if sign < 0 or strict and sign == 0:
                return False
        return True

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


class Solver(_Search, _Solutions):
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
        # In real comparisons sqrt(u) needs u >= 0 even when a negative
        # argument would promote to complex and make != trivially true.
        bound = frozenset(v.name for v in variables)
        for g in list(pre):
            for arg in _real_radicals(g, e0, bound):
                condition = ('cmp', ['>='], [arg, symdiff.ZERO])
                if condition not in pre:
                    pre.append(condition)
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

    def claim(self, kind, cond, budget=BUDGET, tol=1e-9):
        truth, witness = self._claim(kind, cond, budget, tol)
        if witness is not None:
            self.check_total(cond, budget, tol)
        return truth, witness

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


def _real_radicals(g, ev, bound):
    """Necessary domains only. Never pull a root out of a binder or a lazy branch."""
    if g[0] in ('not', 'and', 'or'):
        for h in g[1:]:
            yield from _real_radicals(h, ev, bound)
    elif (g[0] == 'cmp' and any(op in ('=', '!=') for op in g[1])
          and 'sqrt' not in ev.defs and _calls(g, {'sqrt'}) and not _writes_complex(g, ev, bound)):
        todo = list(g[2])
        while todo:
            term = todo.pop()
            if term[:2] == ('call', 'sqrt') and len(term[2]) == 1:
                arg = term[2][0]
                if arg[0] != 'num' or arg[1] < 0:
                    yield arg
                todo.append(arg)
            elif term[0] == 'bin':
                todo.extend(term[2:])
            elif term[0] == 'neg':
                todo.append(term[1])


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
