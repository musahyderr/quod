"""Verify, don't search: certificates for proposed solutions.

A candidate (from a `hint` line or the float proposer below) is UNTRUSTED. It is used only when this module
proves that a box X holds exactly one solution of some of the equations, and finds that solution in it:
  * the Krawczyk operator maps X strictly inside itself (existence and uniqueness for a square subsystem), and
  * the solution satisfies every given: either an exact rational point at which all of them are exactly true,
    or, when there is one equation per unknown, the small enclosure K of the root on which every other given is true.
Completeness stays with the search (solve.Solver.leaves): every part of the domain outside the certified boxes
is excluded or examined as before. A candidate that cannot be certified changes nothing.
"""
import math
import time
from fractions import Fraction
from .interval import I
from .evaluate import creal
from .parse import parse_expr
from . import attain

PROPOSE_AT = 5000     # boxes searched before the float proposer is tried: short searches run as before
MAX_HINTS = 32
SECONDS = 2.0         # all certification of one search together: a bad hint must not use up the question's time
STARTS = 48
RADII = (1e-1, 1e-2, 1e-4, 1e-7, 1e-10, 1e-13)


def _split(text):
    out, depth, cur = [], 0, ''
    for ch in text:
        depth += (ch in '([') - (ch in ')]')
        if ch == ',' and depth == 0:
            out, cur = out + [cur], ''
        else:
            cur += ch
    return out + [cur]


def _number(e):
    """A written number: literals with + - * / and small integer powers. Nothing is evaluated by the engine."""
    if e[0] == 'num':
        v = Fraction(e[1])
    elif e[0] == 'neg':
        v = -_number(e[1])
    elif e[0] == 'bin':
        a, b = _number(e[2]), _number(e[3])
        if e[1] == '^':
            if b.denominator != 1 or abs(b) > 64:
                raise ValueError('power')
            v = a ** int(b)
        else:
            v = {'+': a.__add__, '-': a.__sub__, '*': a.__mul__, '/': a.__truediv__}[e[1]](b)
    else:
        raise ValueError('not a number')
    if v.numerator.bit_length() + v.denominator.bit_length() > 2000:
        raise ValueError('too long')
    return v


def parse_hints(lines):
    """`x = 1.5, y = -2/3` -> {name: Fraction}. A line that is not that is left out: a hint is never an error."""
    out = []
    for line in lines[:MAX_HINTS]:
        try:
            point = {}
            for item in _split(line[:2000]):
                name, value = item.split('=', 1)
                point[name.strip()] = _number(parse_expr(value.strip()))
            out.append(point)
        except MemoryError:
            raise
        except Exception:
            continue
    return out


def common_root(s, base, env):
    """Is there a solution in this cluster? A numerical residual is not evidence."""
    from .interval import brink
    from .evaluate import Inconclusive
    cert = Certificates(s, base)
    if any(not math.isfinite(env[v.name].mid) for v in s.reals):
        return False
    xs = [env[v.name].mid for v in s.reals]
    point = {v.name: Fraction(x) for v, x in zip(s.reals, xs)}

    def within(box):
        return all(v.admits(q) and env[v.name].lo <= (q.lo if isinstance(q, I) else q)
                   and (q.hi if isinstance(q, I) else q) <= env[v.name].hi for v, q in zip(s.reals, box))

    edge = brink[0]
    exact = cert.exact_point(point, xs)
    if exact is not None and within(exact) and brink[0] == edge:
        return True
    if s.newton is not None:
        edge = brink[0]
        cert.add_all([point])
        if brink[0] == edge and any(within(root) for _, root, _ in cert.found):
            return True
    if len(s.reals) != 1:
        return False
    v = s.reals[0]
    x = env[v.name]
    if not v.admits(x) or not math.isfinite(x.width):
        return False
    # Rational points can also settle equations involving exact special forms.
    q = point[v.name].limit_denominator(10**6)
    if x.lo <= q <= x.hi:
        try:
            edge = brink[0]
            if _at_rational(s, dict(base, **{v.name: q})) and brink[0] == edge:
                return True
        except Inconclusive as ex:
            if 'time limit' in str(ex):
                raise
        except (ArithmeticError, *attain.BAD):
            pass
    # Over R, several polynomial residuals vanish simultaneously iff
    # their sum of squares vanishes. Replay the exact root count on this hull.
    from .exactcore.adapter import call
    total = [Fraction(0)]
    ev = s.mk('interval')
    ev.flags, ev.letcache = set(), {}
    edge = brink[0]
    for g in s.givens:
        if g[0] == 'cmp' and g[1] == ['=']:
            c = attain.poly(('bin', '-', *g[2]), v.name)
            if c is None or len(c) > 65:
                return False
            total.extend([Fraction(0)] * (2*len(c)-1-len(total)))
            for i, a in enumerate(c):
                for j, b in enumerate(c):
                    total[i+j] += a*b
        elif ev.ev(g, dict(env)) is not True:
            return False
    if edge != brink[0] or 'TESTED' in ev.flags:
        return False
    if not any(total):
        return True
    result = call('countroots', total, Fraction(x.lo), Fraction(x.hi))
    return result['level'] == 'EXACT' and result['value'] > 0


def one_root(s, base, env):
    """Can several surviving boxes be parts of one root? None means outside these tests."""
    from .interval import brink
    from .exactcore.adapter import call
    if all(env[v.name].width == 0 for v in s.reals):
        return True
    if s.newton is not None:
        cert = Certificates(s, base)
        edge = brink[0]
        cert.add_all([{v.name: Fraction(env[v.name].mid) for v in s.reals}])
        if brink[0] == edge and any(all(b.lo <= env[v.name].lo and env[v.name].hi <= b.hi
                                        for v, b in zip(s.reals, box)) for box, _, _ in cert.found):
            return True
    if len(s.reals) != 1:
        return None
    name = s.reals[0].name
    x = env[name]
    if not math.isfinite(x.width):
        return False
    lo, hi = Fraction(x.lo), Fraction(x.hi)
    polynomial = True
    for g in s.givens:
        if g[0] != 'cmp' or g[1] != ['=']:
            continue
        c = attain.poly(('bin', '-', *g[2]), name)
        if c is None:
            polynomial = False
        elif any(c) and len(c) <= 65:
            result = call('countroots', c, lo, hi)
            if result['level'] == 'EXACT' and result['value'] == 1:
                return True
        for a, b in (g[2], g[2][::-1]):
            rhs = attain.poly(b, name)
            if rhs is None or len(rhs) != 1:
                continue
            if a == ('call', 'frac', [('name', name)]) and math.floor(lo) == math.floor(hi):
                return True
            if a[:2] == ('call', 'area2') and len(a[2]) == 7:
                # y <= t*x cuts out a trapezoid of strictly increasing area
                # while the whole edge stays inside the rectangle.
                cond, u, l, h, v, bottom, top = a[2]
                if (u != v and ('name', name) not in (u, v)
                        and cond == ('cmp', ['<='], [v, ('bin', '*', ('name', name), u)])
                        and all(z[0] == 'num' for z in (l, h, bottom, top))
                        and 0 <= l[1] < h[1] and 0 <= lo and bottom[1] <= lo*l[1] and hi*h[1] <= top[1]):
                    return True
    return False if polynomial else None


def _at_rational(s, point):
    """Specialise before testing a removable limit or a polynomial integral."""
    from . import symdiff
    from .solve import _plain_terms
    ev = s.mk('exact')
    ev.flags, ev.letcache = set(), {}

    def number(e):
        x = ev.ev(e, {})
        if type(x) not in (int, Fraction):
            raise ValueError
        return Fraction(x)

    def side(e):
        if e[:2] == ('call', 'limit') and len(e[2]) == 3:
            body, _, _ = e[2]
            if body[:2] == ('bin', '/') and all(_plain_terms(t) for t in body[2:]):
                return symdiff.expand_deriv(e)
        if e[:2] == ('call', 'integral'):
            f, x, a, b = e[2]
            c = attain.poly(f, x[1])
            if c is not None:
                lo, hi = number(a), number(b)
                return ('num', sum(t * (hi**k-lo**k)/k for k, t in enumerate(c, 1)))
        if e[:2] == ('call', 'area2'):
            cond, x, a, b, y, c, d = e[2]
            # An affine upper edge inside the rectangle gives a trapezoid.
            if cond[0] == 'cmp' and cond[1] in (['<'], ['<=']) and cond[2][0] == y and x != y:
                f = attain.poly(cond[2][1], x[1])
                if f is not None and len(f) <= 2:
                    lo, hi, bottom, top = map(number, (a, b, c, d))
                    u, v = (f[0] + (f[1] if len(f) == 2 else 0)*z for z in (lo, hi))
                    if lo <= hi and bottom <= min(u, v) <= max(u, v) <= top:
                        return ('num', (hi-lo)*(u+v-2*bottom)/2)
        return e

    replacements = {n: ('num', Fraction(v)) for n, v in point.items()}
    for g in s.givens:
        if g[0] == 'cmp' and g[1] == ['=']:
            g = ('cmp', ['='], [side(symdiff.subst(t, replacements, ev.defs)) for t in g[2]])
        if ev.ev(g, dict(point)) is not True:
            return False
    return 'TESTED' not in ev.flags


class Certificates:
    """The certified solutions of one integer case of a search: (unique box X, small enclosure of the root)."""

    def __init__(self, solver, asg):
        self.s, self.asg = solver, asg
        self.found, self.points = [], []  # points: what was proposed, for a checkpoint to prove again
        self.left = SECONDS

    def add_all(self, points):
        t0 = time.time()
        mk = self.s.mk

        def apart(mode):  # what a proposal raises or flags is not evidence about the answer
            e = mk(mode)
            e.flags = set()
            return e
        evs, self.s._evs = self.s._evs, []
        self.s.mk = apart
        try:
            for p in points:
                if time.time() - t0 > self.left:
                    break
                try:
                    self.add(p)
                except MemoryError:
                    raise
                except Exception:
                    continue
        finally:
            self.s.mk, self.s._evs = mk, evs
            self.left -= time.time() - t0

    def add(self, point):
        s = self.s
        if s.newton is None or not s.reals or any(v.name not in point for v in s.reals):
            return
        if any(k in point and point[k] != v for k, v in self.asg.items()):
            return
        res, jac, used = s.newton
        if len(used) != len(s.reals):
            return
        xs = [float(point[v.name]) for v in s.reals]
        if not all(math.isfinite(x) for x in xs):
            return
        xs = self.polish(xs)
        if any(all(X.lo <= x <= X.hi for X, x in zip(box, xs)) for box, _, _ in self.found):
            return
        exact = self.exact_point(point, xs)
        for r in RADII:
            at = xs if exact is None else [float(q) for q in exact]
            X = [I(x - r * max(1.0, abs(x)), x + r * max(1.0, abs(x))) for x in at]
            root = self.unique_root(X)
            if root is None:
                continue
            if exact is not None:
                if not all(b.lo < q < b.hi for b, q in zip(X, exact)):
                    continue
                root = [I.of(q) for q in exact]
            elif not self.solves(root):
                return
            leaf = self.leaf(root)  # a region is skipped only if its root is handed to the search
            if leaf and not any(all(p.lo <= q.hi and q.lo <= p.hi for p, q in zip(old, root)) for _, old, _ in self.found):
                self.found.append((X, root, leaf))
                self.points.append({k: str(Fraction(v)) for k, v in point.items()})
            return

    def env(self, box):
        return dict(self.asg, **{v.name: x for v, x in zip(self.s.reals, box)})

    def unique_root(self, X):
        """K, strictly inside X and holding the only zero in X of a square subsystem; else None."""
        s = self.s
        res, jac, used = s.newton
        ev = s.ev()
        env = self.env(X)
        names = [v.name for v in s.reals]
        if not all(attain.continuous(ev, r, names, env) for r in res):
            return None
        K, unique = s.kraw_x(X, dict(self.asg))
        if K is None or not unique or ev.flags & {'TESTED'}:
            return None
        for _ in range(4):
            K2, _ = s.kraw_x(K, dict(self.asg))
            if K2 is None:
                return None
            K = [I(max(a.lo, b.lo), min(a.hi, b.hi)) for a, b in zip(K, K2)]
        return K

    def solves(self, root):
        """Is the root of the square system a solution: one equation per unknown, all else true on its enclosure."""
        s = self.s
        res = s.newton[0]
        equations = [g for g in s.givens if g[0] == 'cmp' and g[1] == ['=']]
        if not len(equations) == len(res) == len(s.reals) or any(r[0] == 'index' for r in res):
            return False
        if not self.inside(root):
            return False
        ev = s.ev()
        env = self.env(root)
        return all(ev.ev(g, dict(env)) is True for g in s.givens if g not in equations) and 'TESTED' not in ev.flags

    def inside(self, box):
        for v, x in zip(self.s.reals, box):
            lo, hi = (x.lo, x.hi) if isinstance(x, I) else (x, x)
            if not (v.lo <= lo and hi <= v.hi) or v.lo_open and lo <= v.lo or v.hi_open and hi >= v.hi:
                return False
        return True

    def exact_point(self, point, xs):
        """A rational point near the candidate (or the one written) at which every given is exactly true."""
        names = [v.name for v in self.s.reals]
        tries = [[point[n] for n in names]] + [[Fraction(x).limit_denominator(d) for x in xs] for d in (1000, 10 ** 6)]
        for k, q in enumerate(tries):
            q = [Fraction(v) for v in q]
            if q in [list(map(Fraction, t)) for t in tries[:k]] or not self.inside(q):
                continue
            try:
                env = dict(self.asg, **dict(zip(names, q)))
                if all(self.s.mk('exact').ev(g, dict(env)) is True for g in self.s.givens):
                    return q
            except MemoryError:
                raise
            except Exception:
                continue
        return None

    def restore(self, points):
        """Certificates of a checkpoint are not believed: proved again. False if one cannot be (the search then starts afresh)."""
        self.left = 60.0
        self.add_all([{k: Fraction(v) for k, v in p.items()} for p in points])
        self.left = SECONDS
        return len(self.found) == len(points)

    # ------------------------------------------------------------ float proposer (nothing here is trusted)
    def step(self, xs):
        res, jac, used = self.s.newton
        ev = self.s.ev()
        env = self.env([I(x) for x in xs])

        def mid(e):
            return I.of(creal(ev.ev(e, dict(env)))).mid
        rows = [[mid(jac[i][j]) for j in range(len(xs))] + [mid(r)] for i, r in enumerate(res)]
        n = len(xs)
        for c in range(n):  # Gauss with partial pivoting; extra equations are taken where they help
            k = max(range(c, len(rows)), key=lambda i: abs(rows[i][c]))
            rows[c], rows[k] = rows[k], rows[c]
            rows[c] = [v / rows[c][c] for v in rows[c]]
            for i in range(len(rows)):
                if i != c:
                    rows[i] = [a - rows[i][c] * b for a, b in zip(rows[i], rows[c])]
        return [rows[i][n] for i in range(n)]

    def newton_from(self, xs, steps):
        for _ in range(steps):
            d = self.step(xs)
            xs = [x - h for x, h in zip(xs, d)]
            if not all(math.isfinite(x) and abs(x) < 1e15 for x in xs):
                return None
            if all(abs(h) <= 1e-14 * max(1.0, abs(x)) for x, h in zip(xs, d)):
                return xs
        return None

    def polish(self, xs):
        try:
            return self.newton_from(list(xs), 8) or xs
        except (ArithmeticError, ValueError, TypeError):
            return xs
        except Exception as ex:
            if 'time limit' in str(ex):
                raise
            return xs

    def numeric(self):
        """Float Newton from a fixed low-discrepancy set of starts."""
        s = self.s
        if s.newton is None or not s.reals:
            return []
        t0, out = time.time(), []
        evs = list(s._evs)
        phi = (0.6180339887498949, 0.7548776662466927, 0.5698402909980532, 0.8191725133961645)
        for k in range(STARTS):
            if time.time() - t0 > self.left / 2:
                break
            xs = []
            for j, v in enumerate(s.reals):
                lo, hi = max(float(v.lo), -20.0), min(float(v.hi), 20.0)
                if lo > hi:
                    lo, hi = float(v.lo), float(v.lo) + 40 if math.isfinite(v.lo) else float(v.hi)
                xs.append(lo + (hi - lo) * ((0.5 + (k + 1) * phi[j % 4] + j * 0.137) % 1.0))
            try:
                ev = s.mk('interval')
                ev.flags = set()
                keep, s.mk = s.mk, lambda mode, ev=ev: ev
                try:
                    root = self.newton_from(xs, 20)
                finally:
                    s.mk = keep
            except MemoryError:
                raise
            except Exception:
                continue
            if root is not None and not any(all(abs(a - b) <= 1e-8 * max(1.0, abs(a)) for a, b in zip(root, o.values())) for o in out):
                out.append({v.name: x for v, x in zip(s.reals, root)})
        s._evs = evs
        self.left -= time.time() - t0
        return out

    # ------------------------------------------------------------ for the search
    def covers(self, box):
        """Is this box inside a region whose only solution is certified already?"""
        s = self.s
        xs = [v.x_of(*c) for v, c in zip(s.reals, box)]
        return any(all(X.lo <= x.lo and x.hi <= X.hi for X, x in zip(unique, xs)) for unique, _, _ in self.found)

    def leaf(self, root):
        """The root as a box in the search's own coordinates; None if it lies beyond the searched pieces."""
        box = []
        for v, x in zip(self.s.reals, root):
            box.append(next((u for u in (v.u_of(p, *piece[2], x) for p, piece in enumerate(v.pieces)) if u), None))
        return None if None in box else tuple(box)

    def leaves(self):
        return [(leaf, 'edge') for _, _, leaf in self.found]
