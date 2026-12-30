"""TRUSTED: turn a claim that is *proved* into a replacement for one integral or one sum.

apply(ev, rule, target, params) returns the replacement, or None. A proposal supplies only the params (an
antiderivative, a period, another form of the term); every replacement is built here, so a false or hostile
proposal can only be turned down. Each rule = one verifier of claims.py + the side conditions that the
conclusion needs and the claim alone does not give.

target: integral(f, x, a, b) with finite a < b, or sum(t for k in a..b) with whole a <= b + 1.
"""
import math
from fractions import Fraction
from . import claims, symdiff
from .evaluate import FlkError, Inconclusive, creal
from .interval import I

# continuous wherever they are defined and finite: no jumps, no binders, nothing that runs code
SMOOTH = {'sqrt', 'ln', 'exp', 'sin', 'cos', 'tan', 'cot', 'sec', 'csc', 'asin', 'acos', 'atan', 'abs'}
PERIOD_MAX = 1000
BOXES, SPLITS = 64, 4000


class No(Exception):
    """This proposal is not proved."""


def need(ok):
    if not ok:
        raise No


def elementary(e, ev, names):
    """e with definitions written in, built only from + - * / ^, the functions above and the given names"""
    e = symdiff.inline(e, ev.defs, ev.lets)

    def walk(e):
        if e[0] == 'num':
            return
        if e[0] == 'name':
            need(e[1] in names or e[1] in ('pi', 'e'))
        elif e[0] == 'neg':
            walk(e[1])
        elif e[0] == 'bin':
            need(e[1] in '+-*/^')
            walk(e[2]), walk(e[3])
        else:
            need(e[0] == 'call' and e[1] in SMOOTH and e[1] not in ev.defs and len(e[2]) == 1)
            walk(e[2][0])
    walk(e)
    return e


def whole(ev, e):
    v = claims.rational(ev, elementary(e, ev, ()), {})
    need(v is not None and v.denominator == 1)
    return int(v)


def free(ev, x):
    """May x be a bound letter? A name the question gives a meaning would be written over it by inline."""
    return x not in ('pi', 'e', 'inf') and x not in ev.lets and x not in ev.defs


def split(ev, target):
    """('sum', term, k, a, b) or ('integral', f, x, a, b)"""
    need('sum' not in ev.defs and 'integral' not in ev.defs)
    if target[0] == 'comp' and target[1] == 'sum':
        _, _, body, gens, cond = target
        need(cond is None and len(gens) == 1 and isinstance(gens[0][0], str) and gens[0][1][0] == 'range')
        k, (_, a, b) = gens[0]
        need(free(ev, k))
        a, b = whole(ev, a), whole(ev, b)
        need(a <= b + 1)
        return 'sum', elementary(body, ev, (k,)), k, a, b
    need(target[0] == 'call' and target[1] == 'integral' and len(target[2]) == 4 and target[2][1][0] == 'name')
    f, (_, x), a, b = target[2]
    need(free(ev, x))
    a, b = elementary(a, ev, ()), elementary(b, ev, ())
    claims.Range(ev, x, a, b)  # raises unless a < b
    return 'integral', elementary(f, ev, (x,)), x, a, b


def parts(e):
    yield e
    for q in (e[2:] if e[0] == 'bin' else e[1:] if e[0] == 'neg' else e[2] if e[0] == 'call' else ()):
        yield from parts(q)


def bounded(ev, e, x, a, b):
    """Has every part of e a finite enclosure on all of [a, b]? Then e is bounded and continuous there."""
    lo, hi = claims.Range(ev, x, a, b).A.lo, claims.Range(ev, x, a, b).B.hi
    need(math.isfinite(lo) and math.isfinite(hi))
    step = (hi - lo) / BOXES
    stack = [(lo + k * step, hi if k == BOXES - 1 else lo + (k + 1) * step) for k in range(BOXES)]
    budget = SPLITS
    todo = list(parts(e))
    while stack:
        u, v = stack.pop()
        try:
            ok = all(finite(I.of(creal(ev.ev(q, {x: I(u, v)})))) for q in todo)
        except claims.BAD:
            ok = False
        if not ok:
            m = u / 2 + v / 2
            budget -= 1
            if budget < 0 or not u < m < v or v - u < 1e-9 * max(1.0, abs(m)):
                return False
            stack += [(u, m), (m, v)]
    return True


def finite(q):
    return math.isfinite(q.lo) and math.isfinite(q.hi)


def num(n):
    return ('num', Fraction(n))


def total(body, k, a, b):
    return ('comp', 'sum', body, [(k, ('range', num(a), num(b)))], None)


def integral(f, x, a, b):
    return ('call', 'integral', [f, ('name', x), a, b])


def proved(verifier, ev, *args):
    need(verifier(ev, list(args), {}) is True)


def telescope(ev, target, F):
    kind, t, k, a, b = split(ev, target)
    need(kind == 'sum')
    F = elementary(F, ev, (k,))
    proved(claims.telescope, ev, F, t, ('name', k), num(a))  # F(k+1) - F(k) = t for every k >= a
    return ('bin', '-', symdiff.subst(F, {k: num(b + 1)}), symdiff.subst(F, {k: num(a)}))


def periodic(ev, target, p):
    kind, t, k, a, b = split(ev, target)
    need(kind == 'sum')
    p = whole(ev, p)
    need(1 <= p <= PERIOD_MAX)
    later = symdiff.subst(t, {k: ('bin', '+', ('name', k), num(p))})
    proved(claims.identity, ev, later, t, ('name', k))  # t(k+p) = t(k) at every real k
    turns, rest = divmod(b - a + 1, p)
    out = ('bin', '*', num(turns), total(t, k, a, a + p - 1))
    return ('bin', '+', out, total(t, k, a, a + rest - 1)) if rest else out


def rewrite(ev, target, g):
    kind, f, x, a, b = split(ev, target)
    g = elementary(g, ev, (x,))
    if kind == 'sum':
        proved(claims.identity, ev, f, g, ('name', x), num(a - 1), num(b + 1))
        return total(g, x, a, b)
    proved(claims.identity, ev, f, g, ('name', x), a, b)
    return integral(g, x, a, b)


def reflect(ev, target, h):
    """f(x) + f(a+b-x) = h(x) gives integral f = integral h/2, if integral f exists."""
    kind, f, x, a, b = split(ev, target)
    need(kind == 'integral')
    h = elementary(h, ev, (x,))
    mirror = symdiff.subst(f, {x: ('bin', '-', ('bin', '+', a, b), ('name', x))})
    proved(claims.identity, ev, ('bin', '+', f, mirror), h, ('name', x), a, b)
    # the integral exists: 0 < f < h with h bounded, or f itself bounded
    positive = claims.Range(ev, x, a, b).sign(f) == 1 and bounded(ev, h, x, a, b)
    need(positive or bounded(ev, f, x, a, b))
    if not symdiff.free_in(h, x):
        return ('bin', '/', ('bin', '*', h, ('bin', '-', b, a)), num(2))
    return integral(('bin', '/', h, num(2)), x, a, b)


def antiderivative(ev, target, F):
    kind, f, x, a, b = split(ev, target)
    need(kind == 'integral')
    F = elementary(F, ev, (x,))
    proved(claims.antiderivative, ev, F, f, ('name', x), a, b)  # F' = f inside
    need(bounded(ev, F, x, a, b) and bounded(ev, f, x, a, b))     # F continuous up to the ends
    return ('bin', '-', symdiff.subst(F, {x: b}), symdiff.subst(F, {x: a}))


def substitution(ev, target, u, other):
    kind, f, x, a, b = split(ev, target)
    need(kind == 'integral' and other[0] == 'call' and other[1] == 'integral' and len(other[2]) == 4 and other[2][1][0] == 'name')
    g, (_, t), c, d = other[2]
    need(t != x and free(ev, t))
    other = integral(elementary(g, ev, (t,)), t, elementary(c, ev, ()), elementary(d, ev, ()))
    u = elementary(u, ev, (x, t))
    proved(claims.substitution, ev, u, integral(f, x, a, b), other)
    return other


RULES = {f.__name__: f for f in (telescope, periodic, rewrite, reflect, antiderivative, substitution)}


def apply(ev, rule, target, params):
    if rule not in RULES:
        return None
    try:
        return RULES[rule](ev, target, *params)
    except (No, FlkError, Inconclusive, symdiff.NotDifferentiable, TypeError) + claims.BAD:
        return None
