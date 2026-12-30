"""`find s = set x`: the exact solution set of conditions in one real unknown.

Supported: conditions joined by and, or, not, whose sides are rational functions of x with rational coefficients,
with abs of such a function (not nested). Every endpoint is a real algebraic number: a rational number, or a root of
an irreducible polynomial isolated in a rational interval by a Sturm sequence. Between consecutive critical points
(the roots of every abs argument, every denominator and every difference of two sides) each condition has a constant
truth value, decided at a rational point exactly; each critical point is decided by exact sign computation. A point
where a denominator is zero is not in the set (a condition with no value is not satisfied). Anything else raises
NotSet, and the question is refused: nothing is approximated."""
import math
from fractions import Fraction
from functools import cmp_to_key

from flint import fmpq_poly, fmpq

last = None  # the most recent set (for tests)
MAX_DEGREE, MAX_ABS = 24, 4


class NotSet(Exception):
    pass


def _q(c):
    c = Fraction(c)
    return fmpq(c.numerator, c.denominator)


def _ev(p, t):
    v = p(_q(t))
    return Fraction(int(v.p), int(v.q))


def _sgn(v):
    return (v > 0) - (v < 0)


ONE, X = fmpq_poly([1]), fmpq_poly([0, 1])


# ---------------------------------------------------------------- real algebraic numbers

def _sturm(p):
    s = [p, p.derivative()]
    while s[-1].degree() > 0:
        r = divmod(s[-2], s[-1])[1]
        if r == 0:
            break
        s.append(-r)
    return s


def _changes(signs):
    signs = [x for x in signs if x]
    return sum(a != b for a, b in zip(signs, signs[1:]))


def _var(seq, t):
    if t == math.inf:
        return _changes([_sgn(int(q.coeffs()[-1].p)) if q.degree() >= 0 else 0 for q in seq])
    if t == -math.inf:
        return _changes([_sgn(int(q.coeffs()[-1].p)) * (-1) ** q.degree() if q.degree() >= 0 else 0 for q in seq])
    return _changes([_sgn(_ev(q, t)) for q in seq])


def _count(p, a, b):
    """distinct roots of the squarefree p in (a, b], a and b not roots (or infinite)"""
    seq = _sturm(p)
    return _var(seq, a) - _var(seq, b)


def _squarefree(p):
    g = p.gcd(p.derivative())
    return divmod(p, g)[0] if g.degree() > 0 else p


def _monic(p):
    c = p.coeffs()[-1]
    return p * fmpq(1) / c


class Alg:
    """The one root of the irreducible f (degree >= 2, no rational root) in the open interval (lo, hi)."""
    def __init__(self, f, lo, hi):
        self.f, self.lo, self.hi = f, lo, hi
        self.seq = _sturm(f)

    def refine(self):
        m = (self.lo + self.hi) / 2
        if _var(self.seq, self.lo) - _var(self.seq, m) == 1:
            self.hi = m
        else:
            self.lo = m

    def width(self):
        return self.hi - self.lo


def _roots(p):
    """all real roots of p, sorted: Fraction or Alg"""
    if p.degree() <= 0:
        return []
    if p.degree() > MAX_DEGREE:
        raise NotSet('a polynomial of degree %d is too large' % p.degree())
    out = []
    for f, _ in p.factor()[1]:
        f = _monic(fmpq_poly(f))
        if f.degree() == 1:
            c = f.coeffs()
            out.append(-Fraction(int(c[0].p), int(c[0].q)))
            continue
        cs = [Fraction(int(c.p), int(c.q)) for c in f.coeffs()]
        B = 1 + max(abs(c) for c in cs[:-1])
        stack = [(-B, B)]
        while stack:
            a, b = stack.pop()
            n = _count(f, a, b)
            if n == 0:
                continue
            if n == 1:
                out.append(Alg(f, a, b))
                continue
            m = (a + b) / 2
            stack += [(a, m), (m, b)]
    return sorted(out, key=cmp_to_key(cmp))


def _lo(u):
    return u.lo if isinstance(u, Alg) else u


def _hi(u):
    return u.hi if isinstance(u, Alg) else u


def cmp(u, v):
    """-1, 0, 1 for two real algebraic numbers (Fraction or Alg)"""
    if not isinstance(u, Alg) and not isinstance(v, Alg):
        return _sgn(u - v)
    if isinstance(u, Alg) and isinstance(v, Alg) and u.f == v.f:
        a, b = max(u.lo, v.lo), min(u.hi, v.hi)
        if a < b and _count(u.f, a, b) >= 1:
            return 0  # each interval holds exactly one root of f, and both hold the one in (a, b)
    while not (_hi(u) <= _lo(v) or _hi(v) <= _lo(u)):  # distinct numbers (rational against irrational, or other f)
        for w in (u, v):
            if isinstance(w, Alg):
                w.refine()
    return -1 if _hi(u) <= _lo(v) else 1


def sign_at(p, u):
    """the sign of the rational polynomial p at u"""
    if not isinstance(u, Alg):
        return _sgn(_ev(p, u))
    if p == 0:
        return 0
    if divmod(p, u.f)[1] == 0:
        return 0
    sq = _squarefree(p)
    while True:
        if _ev(p, u.lo) != 0 and _ev(p, u.hi) != 0 and _count(sq, u.lo, u.hi) == 0:
            return _sgn(_ev(p, u.lo))
        u.refine()


def between(u, v):
    """a rational number strictly between u < v (either may be infinite)"""
    if u == -math.inf and v == math.inf:
        return Fraction(0)
    if u == -math.inf:
        return Fraction(math.floor(_lo(v))) - 1
    if v == math.inf:
        return Fraction(math.ceil(_hi(u))) + 1
    while _hi(u) >= _lo(v):
        for w in (u, v):
            if isinstance(w, Alg):
                w.refine()
    return (_hi(u) + _lo(v)) / 2


def _up(d):
    """A two-digit decimal at least d > 0, as '3.4e-13'; Fraction(result) >= d exactly."""
    e = len(str(d.numerator // d.denominator)) - 1 if d >= 1 else -len(str(d.denominator // d.numerator))
    while Fraction(10) ** e > d:
        e -= 1
    while Fraction(10) ** (e + 1) <= d:
        e += 1
    m = -(-d * Fraction(10) ** (1 - e) // 1)  # ceil: 10 <= m <= 100
    if m == 100:
        m, e = 10, e + 1
    return '%d.%de%+03d' % (m // 10, m % 10, e)


def _decimal(u):
    # The printed centre is rounded, so the radius is measured from that printed number to both ends of the
    # isolating interval, exactly, and rounded up (review of c991dec, T11: the old radius missed the root).
    while u.width() > Fraction(1, 10 ** 12) * max(1, abs(u.lo)):
        u.refine()
    shown = '%.12g' % float((u.lo + u.hi) / 2)
    c = Fraction(shown)
    d = max(u.hi - c, c - u.lo)
    if d <= 0:
        return shown
    return '%s (+/- %s)' % (shown, _up(d))


def text(u):
    if not isinstance(u, Alg):
        return str(u)
    if u.f.degree() != 2:
        return _decimal(u)
    c = u.f.coeffs()
    den = math.lcm(*[int(x.q) for x in c])
    C, B, A = [int(x * den) for x in c]
    g = math.gcd(math.gcd(A, B), C)
    A, B, C = A // g, B // g, C // g
    if A < 0:
        A, B, C = -A, -B, -C
    disc = B * B - 4 * A * C
    s, d = 1, disc
    k = 2
    while k * k <= d:
        while d % (k * k) == 0:
            d //= k * k
            s *= k
        k += 1
    plus = cmp(u, Fraction(-B, 2 * A)) > 0
    p, q = -B, 2 * A
    g = math.gcd(math.gcd(p, s), q)
    p, s, q = p // g, s // g, q // g
    root = ('%d*' % s if s != 1 else '') + 'sqrt(%d)' % d
    if p == 0:
        num = root if plus else '-' + root
    else:
        num = '%d %s %s' % (p, '+' if plus else '-', root)
    if q == 1:
        return num
    return ('(%s)/%d' % (num, q)) if p != 0 else '%s/%d' % (num, q)


# ---------------------------------------------------------------- the conditions

class _Conv:
    """A rational expression as (numerator, denominator) polynomials, with abs replaced by +arg or -arg."""
    def __init__(self, name, signs):
        self.name, self.signs, self.nonzero = name, signs, []

    def __call__(self, e):
        t = e[0]
        if t == 'num':
            if not isinstance(e[1], (int, Fraction)) or isinstance(e[1], bool):
                raise NotSet('a number that is not rational')
            return fmpq_poly([_q(e[1])]), ONE
        if t == 'name':
            if e[1] != self.name:
                raise NotSet('a name other than the unknown: %s' % e[1])
            return X, ONE
        if t == 'neg':
            n, d = self(e[1])
            return -n, d
        if t == 'call' and e[1] == 'abs' and len(e[2]) == 1:
            if e[2][0] not in self.signs:
                raise NotSet('abs inside abs')
            n, d = self(e[2][0])
            return (n, d) if self.signs[e[2][0]] > 0 else (-n, d)
        if t != 'bin':
            raise NotSet('a form other than a rational function or abs')
        op = e[1]
        if op == '^':
            k = e[3]
            k = k[1] if k[0] == 'num' else -k[1][1] if k[0] == 'neg' and k[1][0] == 'num' else None
            if not isinstance(k, (int, Fraction)) or isinstance(k, bool) or Fraction(k).denominator != 1 or abs(k) > MAX_DEGREE:
                raise NotSet('a power that is not a small whole number')
            n, d = self(e[2])
            k = int(k)
            if k < 0:
                self.nonzero.append(n)
                n, d, k = d, n, -k
            return n ** k, d ** k
        a, b = self(e[2]), self(e[3])
        if op == '+':
            return a[0] * b[1] + b[0] * a[1], a[1] * b[1]
        if op == '-':
            return a[0] * b[1] - b[0] * a[1], a[1] * b[1]
        if op == '*':
            return a[0] * b[0], a[1] * b[1]
        if op == '/':
            self.nonzero.append(b[0])
            return a[0] * b[1], a[1] * b[0]
        raise NotSet('the operation %s' % op)


def _abs_args(e, out):
    if isinstance(e, tuple):
        if len(e) > 2 and e[0] == 'call' and e[1] == 'abs' and len(e[2]) == 1:
            if e[2][0] not in out:
                out.append(e[2][0])
        for x in e[1:]:
            if isinstance(x, (tuple, list)):
                for y in (x if isinstance(x, list) else [x]):
                    _abs_args(y, out)
    return out


def _atoms(c, conv):
    """the condition as a nested ('and'|'or'|'not', ...) of (op, numerator, denominator) atoms"""
    t = c[0]
    if t in ('and', 'or'):
        return (t,) + tuple(_atoms(p, conv) for p in c[1:])
    if t == 'not':
        return ('not', _atoms(c[1], conv))
    if t != 'cmp':
        raise NotSet('a condition that is not a comparison')
    parts = []
    for op, a, b in zip(c[1], c[2], c[2][1:]):
        if op not in ('<', '<=', '>', '>=', '=', '!='):
            raise NotSet('the comparison %s' % op)
        (n1, d1), (n2, d2) = conv(a), conv(b)
        parts.append((op, n1 * d2 - n2 * d1, d1 * d2))
    return ('and',) + tuple(parts)


def _polys(tree):
    if tree[0] in ('and', 'or'):
        return [p for x in tree[1:] for p in _polys(x)]
    if tree[0] == 'not':
        return _polys(tree[1])
    return [tree[1], tree[2]]


TABLE = {'<': lambda s: s < 0, '<=': lambda s: s <= 0, '>': lambda s: s > 0, '>=': lambda s: s >= 0,
         '=': lambda s: s == 0, '!=': lambda s: s != 0}


def _truth(tree, at):
    t = tree[0]
    if t == 'and':
        return all(_truth(x, at) for x in tree[1:])
    if t == 'or':
        return any(_truth(x, at) for x in tree[1:])
    if t == 'not':
        return not _truth(tree[1], at)
    op, n, d = tree
    return TABLE[op](sign_at(n, at) * sign_at(d, at))


class RealSet:
    """A finite union of intervals and points with real algebraic ends; None for an infinite end."""
    def __init__(self, name, pieces):
        self.name, self.pieces = name, pieces  # (lo, lo_closed, hi, hi_closed)

    def contains(self, t):
        for lo, lc, hi, hc in self.pieces:
            a = 1 if lo is None else cmp(Fraction(t), lo)
            b = -1 if hi is None else cmp(Fraction(t), hi)
            if (a > 0 or a == 0 and lc) and (b < 0 or b == 0 and hc):
                return True
        return False

    def __repr__(self):
        v = self.name
        if not self.pieces:
            return 'no real %s' % v
        out = []
        for lo, lc, hi, hc in self.pieces:
            if lo is None and hi is None:
                out.append('every real %s' % v)
            elif lo is not None and hi is not None and cmp(lo, hi) == 0:
                out.append('%s = %s' % (v, text(lo)))
            elif lo is None:
                out.append('%s %s %s' % (v, '<=' if hc else '<', text(hi)))
            elif hi is None:
                out.append('%s %s %s' % (v, '>=' if lc else '>', text(lo)))
            else:
                out.append('%s %s %s %s %s' % (text(lo), '<=' if lc else '<', v, '<=' if hc else '<', text(hi)))
        return ' or '.join(out)

    def __eq__(self, other):
        return isinstance(other, RealSet) and repr(self) == repr(other)

    __hash__ = None


def solve(solver, name, mk):
    """The solution set of the solver's conditions in its one real unknown `name`."""
    global last
    from . import symdiff
    if len(solver.vars) != 1 or solver.vars[0].kind != 'real' or solver.vars[0].name != name:
        raise NotSet('a set needs exactly one real unknown, the one named after set')
    v = solver.vars[0]
    lo_e, hi_e = getattr(v, 'exact', (None, None)) or (None, None)
    if not math.isinf(v.lo) and lo_e is None or not math.isinf(v.hi) and hi_e is None:
        raise NotSet('a domain end that is not rational')
    lo = -math.inf if math.isinf(v.lo) else lo_e
    hi = math.inf if math.isinf(v.hi) else hi_e
    ev = mk('exact')
    conds = [symdiff.inline(g, ev.defs, ev.lets) for g in getattr(solver, 'base_givens', solver.givens)]
    args = []
    for c in conds:
        _abs_args(c, args)
    if len(args) > MAX_ABS:
        raise NotSet('more than %d abs' % MAX_ABS)
    plain = _Conv(name, {})
    arg_nd = [plain(a) for a in args]  # NotSet for abs inside abs

    def inside(u):
        a = 1 if lo == -math.inf else cmp(u, lo)
        b = -1 if hi == math.inf else cmp(u, hi)
        return (a > 0 or a == 0 and not v.lo_open) and (b < 0 or b == 0 and not v.hi_open)

    def setup(at):
        """the atoms and the polynomials that must not vanish, with abs signs taken at the point `at`"""
        signs = {a: (1 if sign_at(n, at) * sign_at(d, at) >= 0 else -1) for a, (n, d) in zip(args, arg_nd)}
        conv = _Conv(name, signs)
        tree = ('and',) + tuple(_atoms(c, conv) for c in conds)
        return tree, conv.nonzero + plain.nonzero + [d for _, d in arg_nd]

    def member(at, tree, nonzero):
        return inside(at) and all(sign_at(p, at) != 0 for p in nonzero) and _truth(tree, at)

    base = [lo] if lo != -math.inf else []
    base += [hi] if hi != math.inf else []
    for n, d in arg_nd:
        base += _roots(n) + _roots(d)
    base += [r for p in plain.nonzero for r in _roots(p)]
    base = _unique(base)
    seq = []  # (point or None, open cell (u, w), member)
    edges = [-math.inf] + base + [math.inf]
    for k in range(len(edges) - 1):
        u, w = edges[k], edges[k + 1]
        if k > 0:
            tree, nz = setup(u)
            seq.append(('pt', u, member(u, tree, nz)))
        tree, nz = setup(between(u, w))
        inner = _unique([r for p in nz + _polys(tree) for r in _roots(p)
                         if (u == -math.inf or cmp(r, u) > 0) and (w == math.inf or cmp(r, w) < 0)])
        sub = [u] + inner + [w]
        for j in range(len(sub) - 1):
            if j > 0:
                seq.append(('pt', sub[j], member(sub[j], tree, nz)))
            s = between(sub[j], sub[j + 1])
            seq.append(('cell', (sub[j], sub[j + 1]), member(s, tree, nz)))
    last = RealSet(name, _pieces(seq))
    return last


def _unique(xs):
    xs = sorted(xs, key=cmp_to_key(cmp))
    out = []
    for x in xs:
        if not out or cmp(out[-1], x) != 0:
            out.append(x)
    return out


def _pieces(seq):
    pieces, cur = [], None  # cur: [lo, lo_closed]
    for k, (kind, where, inn) in enumerate(seq):
        if kind == 'cell':
            u, w = where
            if inn and cur is None:
                cur = [None if u == -math.inf else u, False]
            if not inn and cur is not None:
                pieces.append((cur[0], cur[1], u, False))
                cur = None
            if inn and w == math.inf:
                pieces.append((cur[0], cur[1], None, False))
                cur = None
        else:
            if inn and cur is None:
                cur = [where, True]
            elif not inn and cur is not None:
                pieces.append((cur[0], cur[1], where, False))
                cur = None
            nxt = seq[k + 1] if k + 1 < len(seq) else None
            if cur is not None and cur[0] is where and (nxt is None or not nxt[2]):
                pieces.append((where, True, where, True))
                cur = None
            elif cur is not None and (nxt is None or not nxt[2]):
                pieces.append((cur[0], cur[1], where, True))
                cur = None
    return pieces
