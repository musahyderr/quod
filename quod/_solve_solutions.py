"""Quantified claims, solution reconstruction and point confirmation."""
import itertools
import math
from fractions import Fraction
from . import symdiff
from .evaluate import CI, QC, FlkError, Inconclusive, Inexact, NOWHERE, creal
from .interval import I, EmptyDomain, brink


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


def _has_guard(e, defs, seen=frozenset()):
    """Does it take a derivative, itself or through a defined function?"""
    if isinstance(e, tuple) and len(e) > 1 and e[0] == 'call':
        f = e[1]
        if f in ('smooth', 'deriv') or f.endswith("'"):
            return True
        if f in defs and f not in seen and _has_guard(defs[f][1], defs, seen | {f}):
            return True
    return isinstance(e, (tuple, list)) and any(_has_guard(q, defs, seen) for q in e)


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


def _neighbourhood(names, env, around):
    """Enclose the point and any sufficiently narrow surrounding cluster."""
    near = {n: x + I(-1e-9, 1e-9) * max(1.0, abs(x.mid)) if isinstance(x, I) else x for n, x in env.items()}
    for n in names:
        box = (around or {}).get(n)
        if isinstance(box, I) and isinstance(near.get(n), I) and box.width < 1e-3 * max(1.0, abs(box.mid)):
            near[n] = near[n].hull(box)
    return near


def _near(g, ev, pt):
    if g[0] == 'cmp' and g[1] == ['=']:
        pairs = _pairs(g, ev, pt)
        return pairs is not None and all(
            abs(x.mid - y.mid) <= 1e-6 * max(1.0, abs(x.mid), abs(y.mid)) for x, y in pairs)
    return True


class _Solutions:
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

    def endpoint_solution(self, v, k, box):
        """A narrow box touching a closed end can contain that exact solution."""
        from . import claims, guard
        gs = getattr(self, 'declared_givens', ())
        if len(self.vars) != 1 or len(gs) != 1 or gs[0][:2] != ('cmp', ['=']):
            return False
        ev = self.mk('interval')
        end = v.endpoints[k]
        if claims.names(end) - {'pi', 'e'} or guard.calls([end, gs[0]], set(ev.defs) | set(ev.odes)):
            return False
        try:
            x = I.of(ev.ev(end, {}))
            if not (box.lo <= x.lo <= x.hi <= box.hi):
                return False
            if not (x.hi < v.membership[1] if not k else x.lo > v.membership[0]):
                return False
            a, b = symdiff.subst(gs[0], {v.name: end}, ev.defs)[2]
            if claims.names([a, b]) - {'pi', 'e'}:
                return False
            return claims.equal(ev, claims.Range(ev, None, claims.N(0), claims.N(1)), a, b)
        except (claims.Unknown, claims.Restart, *claims.BAD) as ex:
            claims.quiet(ex)
            return False

    def confirm(self, env, resolved=None):
        """confirm_point, but a solution next to a corner is refused: the slopes beside the corner may
        satisfy the conditions although there is no derivative at the corner itself. (Without a solution
        beside it there is none at it either: a derivative is never away from all slopes nearby.)"""
        found = self.confirm_point(env, resolved)
        if found is not None:
            for v in self.reals:
                if not hasattr(v, 'endpoints') or v.admits(found[v.name]):
                    continue
                box = I.of(found[v.name])
                for k, bound in enumerate(v.membership[:2]):
                    if not isinstance(bound, float) or not math.isfinite(bound):
                        continue
                    strict = v.membership[k+2]
                    edge = box.hi if k else box.lo
                    if (edge < bound if k else edge > bound) or not strict and edge == bound:
                        continue
                    if strict or not self.endpoint_solution(v, k, box):
                        raise Inconclusive('cannot confirm a solution at a domain endpoint')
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
        near = _neighbourhood(names, env, around)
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
        near = _neighbourhood(names, env, around)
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
        stack, left, strict, n = [[]], [], False, 0
        for k, q in zip(names, simple):  # cut at the simple point first, so that a pole there is seen as one
            x, c = env[k], float(q)
            stack = [b + [part] for b in stack for part in ([I(x.lo, c), I(c, x.hi)] if x.lo < c < x.hi else [x])]
        while stack:
            n += 1
            if n > 4000:
                left = left or [stack[-1]]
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
