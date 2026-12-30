"""Areas by sections: area{(x, y) in a box | condition} = integral over x of the length of the section at x.

The condition must be a conjunction of comparisons that are linear in y, or of the form "a y^2 + b y + c <= 0 with a > 0", or
bounds of such an abs(...). Then the section is one interval [max of lower ends, min of upper ends]. The outer integral uses
Taylor's formula of order 2 with an enclosed remainder, and plain enclosures where an end has a corner or crosses the other one,
with adaptive bisection (R. E. Moore, Interval Analysis, 1966; Corliss and Rall, SIAM J. Sci. Stat. Comput. 8 (1987)
831-847). Cavalieri's principle does the rest. If x suits better than y, the two change places."""
import heapq
import math
from fractions import Fraction
from . import symdiff
from .interval import I, EmptyDomain
from .evaluate import creal, QC, CI

ZERO, ONE = symdiff.N(0), symdiff.N(1)
SMOOTH = {'exp', 'sin', 'cos', 'atan', 'sinh', 'cosh'}


class No(Exception):
    """The condition has not the needed form."""


def neg(e):
    return symdiff.mul(symdiff.N(-1), e)


def poly(e, v):
    """[c0, c1, c2] with e = c0 + c1 v + c2 v^2."""
    if not symdiff.free_in(e, v):
        return [e]
    if e == ('name', v):
        return [ZERO, ONE]
    if e[0] == 'neg':
        return [neg(c) for c in poly(e[1], v)]
    if e[0] == 'bin' and e[1] in '+-':
        a, b = poly(e[2], v), poly(e[3], v)
        n = max(len(a), len(b))
        a, b = a + [ZERO] * (n - len(a)), b + [ZERO] * (n - len(b))
        return [(symdiff.add if e[1] == '+' else symdiff.sub)(p, q) for p, q in zip(a, b)]
    if e[0] == 'bin' and e[1] == '*' or e[0] == 'bin' and e[1] == '^' and e[3] == symdiff.N(2):
        a, b = poly(e[2], v), poly(e[3] if e[1] == '*' else e[2], v)
        if len(a) + len(b) > 4:
            raise No
        out = [ZERO] * (len(a) + len(b) - 1)
        for i, p in enumerate(a):
            for j, q in enumerate(b):
                out[i + j] = symdiff.add(out[i + j], symdiff.mul(p, q))
        return out
    if e[0] == 'bin' and e[1] == '/' and not symdiff.free_in(e[3], v):
        return [symdiff.div(c, e[3]) for c in poly(e[2], v)]
    raise No


def allowed(e, x, y, guards):
    """Only operations that have a value wherever every guard is >= 0."""
    if not isinstance(e, tuple) or not (symdiff.free_in(e, x) or symdiff.free_in(e, y)) or e[0] == 'name':
        return
    if e[0] == 'neg':
        return allowed(e[1], x, y, guards)
    if e[0] == 'bin' and (e[1] in '+-*' or e[1] == '/' and not symdiff.free_in(e[3], x) and not symdiff.free_in(e[3], y)):
        allowed(e[2], x, y, guards)
        return allowed(e[3], x, y, guards)
    if e[0] == 'bin' and e[1] == '^' and e[3][0] == 'num' and e[3][1] == int(e[3][1]) >= 1:
        return allowed(e[2], x, y, guards)
    if e[0] == 'call' and len(e[2]) == 1 and e[1] in SMOOTH | {'sqrt', 'abs'}:
        if e[1] == 'sqrt':
            guards.append(e[2][0])
        return allowed(e[2][0], x, y, guards)
    raise No


class Section:
    def __init__(self, sign, x, y):
        """sign(e): the certain sign of an expression without x and y, else None."""
        self.sign, self.x, self.y, self.low, self.up, self.guards = sign, x, y, [], [], []

    def condition(self, c):
        if c[0] == 'and':
            self.condition(c[1])
            self.condition(c[2])
        elif c[0] == 'cmp':
            for op, a, b in zip(c[1], c[2], c[2][1:]):
                allowed(a, self.x, self.y, self.guards)
                allowed(b, self.x, self.y, self.guards)
                if op in ('<', '<='):
                    self.at_most(a, b)
                elif op in ('>', '>='):
                    self.at_most(b, a)
                else:
                    raise No  # an equation has area 0 only if it is no identity; the boxes decide
        else:
            raise No

    def at_most(self, a, b):
        if a[0] == 'call' and a[1] == 'abs' and symdiff.free_in(a, self.y):
            self.at_most(a[2][0], b)
            return self.at_most(neg(a[2][0]), b)
        cs = poly(symdiff.sub(a, b), self.y)
        while len(cs) > 1 and cs[-1] == ZERO:
            cs.pop()
        if len(cs) == 1:
            raise No  # no y in it: the other variable suits better, or the boxes
        if symdiff.free_in(cs[-1], self.x):
            raise No
        s = self.sign(cs[-1])
        if len(cs) == 2 and s:
            (self.up if s > 0 else self.low).append(symdiff.div(neg(cs[0]), cs[1]))
        elif len(cs) == 3 and s == 1:
            half, D = symdiff.div(neg(cs[1]), symdiff.mul(symdiff.N(2), cs[2])), None
            # y^2 - 2 half y + c0/c2 <= 0: half -+ sqrt(half^2 - c0/c2)
            D = symdiff.sub(symdiff.mul(half, half) if half == ZERO else ('bin', '^', half, symdiff.N(2)), symdiff.div(cs[0], cs[2]))
            root = symdiff.call('sqrt', D)
            self.guards.append(D)
            self.low.append(symdiff.sub(half, root))
            self.up.append(symdiff.add(half, root))
        else:
            raise No


def area(ev, cond, x, a, b, y, c, d, env):
    """Bounds of the area, or No. a, b, c, d: enclosures of the ends."""
    env = {**env, '#c': c, '#d': d}

    def value(e, here):
        v = creal(ev.ev(e, here))
        if isinstance(v, (QC, CI)):
            raise EmptyDomain('not real')
        return I.of(v)

    def sign(e):
        v = value(e, env)
        return 1 if v.lo > 0 else -1 if v.hi < 0 else None
    s = Section(sign, x, y)
    s.condition(cond)
    low, up = s.low + [('name', '#c')], s.up + [('name', '#d')]
    slopes, corners = {}, []

    def find(e):
        if isinstance(e, tuple) and e and e[0] == 'call' and e[1] == 'abs' and symdiff.free_in(e, x):
            corners.append(e[2][0])
        if isinstance(e, (tuple, list)):
            for p in e:
                find(p)
    find(low + up)

    def slope(e, n):
        if (id(e), n) not in slopes:
            try:
                slopes[(id(e), n)] = symdiff.d(e if n == 1 else slope(e, 1), x)
            except symdiff.NotDifferentiable:
                raise No
        return slopes[(id(e), n)]

    def length(here):
        ls, us = [value(e, here) for e in low], [value(e, here) for e in up]
        top, bottom = I(min(u.lo for u in us), min(u.hi for u in us)), I(max(v.lo for v in ls), max(v.hi for v in ls))
        return ls, us, top - bottom

    def piece(l, r):
        """The area over [l, r]."""
        h, here = I(r) - I(l), {**env, x: I(l, r)}
        sure = True
        for g in s.guards:
            G = value(g, here)
            if G.hi < 0:
                return I(0.0)
            sure = sure and G.lo >= 0
        ls, us, gap = length(here)
        if gap.hi <= 0:
            return I(0.0)
        plain = I(max(0.0, gap.lo) if sure else 0.0, gap.hi) * h
        if not (sure and gap.lo >= 0):
            return plain
        # the least upper end is one of them, less at most the amount by which it can exceed another one; likewise below
        j, i = min(range(len(us)), key=lambda k: us[k].hi), max(range(len(ls)), key=lambda k: ls[k].lo)
        over = max([0.0] + [(us[j] - u).hi for k, u in enumerate(us) if k != j])
        under = max([0.0] + [(v - ls[i]).hi for k, v in enumerate(ls) if k != i])
        for u in corners:  # Taylor's formula holds on one side of a corner only
            U = value(u, here)
            if U.lo < 0 < U.hi:
                return plain
        e, f = up[j], low[i]
        m = l / 2 + r / 2
        M, mid = I(m), {**env, x: I(m)}
        try:
            v = (value(e, mid) - value(f, mid)) * h
            v = v + (value(slope(e, 1), mid) - value(slope(f, 1), mid)) * (((I(r) - M).ipow(2) - (I(l) - M).ipow(2)) / 2)
            v = v + (value(slope(e, 2), here) - value(slope(f, 2), here)) * (((I(r) - M).ipow(3) - (I(l) - M).ipow(3)) / 6)
        except (EmptyDomain, No):
            return plain
        v = v - (I(0.0, over) + I(0.0, under)) * h
        if math.isnan(v.lo) or math.isnan(v.hi):
            return plain
        return I(max(v.lo, plain.lo), min(v.hi, plain.hi)) if max(v.lo, plain.lo) <= min(v.hi, plain.hi) else plain

    lo, hi = a.hi, b.lo
    whole = max(0.0, (d - c).hi)
    ends = I(0.0, whole) * (I(0.0, a.width) + I(0.0, b.width))
    pts = [lo + (hi - lo) * k / 16 for k in range(16)] + [hi]
    heap, n = [], 0
    for l, r in zip(pts, pts[1:]):
        v = piece(l, r)
        n += 1
        heap.append((-v.width, n, l, r, v))
    heapq.heapify(heap)
    # the unknowns in env leave a width that no bisection of x removes: seen at single points x
    blur = []
    for l, r in zip(pts, pts[1:]):
        try:
            gap = length({**env, x: I(l / 2 + r / 2)})[2]
            blur.append(max(gap.hi, 0.0) - max(gap.lo, 0.0))
        except EmptyDomain:
            pass
    rest = sum(w for w in blur if math.isfinite(w)) / 16 * (hi - lo)
    goal = max(1e-10 * max(1.0, whole * (hi - lo)), 1.5 * rest)
    budget, wide = 6000, sum(-h[0] for h in heap)
    while budget > 0 and wide > goal:
        ev.tick()
        budget -= 1
        w, _, l, r, v = heapq.heappop(heap)
        m = l / 2 + r / 2
        if not l < m < r:
            break
        wide += w
        for p, q in ((l, m), (m, r)):
            u = piece(p, q)
            n += 1
            wide += u.width
            heapq.heappush(heap, (-u.width, n, p, q, u))
    total = ends
    for h in heap:
        total = total + h[4]
    return total
