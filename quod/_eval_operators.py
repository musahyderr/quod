"""Comprehensions and special forms for limits, claims, polynomials and regions."""
import math
from fractions import Fraction
from . import interval as iv
from . import polys, symdiff
from .interval import I, EmptyDomain
from ._eval_values import (
    FlkError, Inconclusive, Inexact, NOWHERE, NoValue, creal, is_real_exact, _conjuncts,
)


def _jumps(e):
    """Does e contain a function made of pieces, outside of integrals (which are continuous)?"""
    if isinstance(e, tuple) and e[:1] == ('call',):
        if e[1] in ('cases', 'sgn'):
            return True
        if e[1] == 'integral':
            return _jumps(e[2][2:])
    return isinstance(e, (tuple, list)) and any(_jumps(q) for q in e)


class _Operators:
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
            e = symdiff.subst_comp(e, {}, outer, self.defs)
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
                    if c is not None and not isinstance(c, bool):  # as for any: a number is not a truth value
                        raise FlkError('a filter needs a truth value, got a number')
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
        if agg in ('list', 'set'):
            return out if agg == 'list' else self.distinct(out)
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
            if any(x is not None and not isinstance(x, bool) for x in out):
                raise FlkError('all needs truth values, got a number')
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
        # In polynomial mode check_call has excluded references to each
        # outer Poly. If those are the only bindings, the inner polynomial
        # can be evaluated in isolation. Never mix two formal variables.
        nested = (self.poly and self.mode == 'exact' and len(args) == 3
                  and all(isinstance(v, polys.Poly) for v in env.values()))
        if not self.poly or nested:
            scope = {} if nested else env
            c = self.coeffs_exact(args, scope, self.as_int(self.ev(args[2], scope)))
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
            name = 'localmaxima' if kind == 1 else 'localminima'
            raise FlkError(name + '(f [, lo, hi]) with f a defined function of one variable')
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
