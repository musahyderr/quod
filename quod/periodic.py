"""suminf of terms with floor, ceil and mod of an affine function of k, or with a short finite sum inside.

A finite `sum(body for r in lo..hi)` with constant ends (at most 64 terms) is written out. Then k = a + L m + r
for r = 0, ..., L - 1 and whole m >= 0, with L the least number for which every floor(alpha k + beta),
ceil(alpha k + beta) and mod(alpha k + beta, c) has a whole slope in m: alpha L whole, (alpha/c) L whole for mod.
mod is split only with whole alpha, beta and c, because Quod's mod takes whole numbers only.
For whole m, floor(s m + t) = s m + floor(t) with s whole, ceil likewise, and mod(s c m + t, c) = mod(t, c),
since mod(x, c) = x - c floor(x/c). The rewritten term is a polynomial in m times powers, which the exact
method of quod/converge.py sums; the sum over k is the sum over m of the L terms, as all of them converge
absolutely there. Anything else returns None: the term is left as it was and stays refused.
"""
from fractions import Fraction
import math

LIMIT = 64


class Outside(Exception):
    pass


def need(c):
    if not c:
        raise Outside


def mentions(t, name):
    if isinstance(t, tuple):
        if t[0] == 'name':
            return t[1] == name
        return any(mentions(x, name) for x in t[1:])
    if isinstance(t, list):
        return any(mentions(x, name) for x in t)
    return False


def number(t):
    from .solve import _affine
    r = _affine(t, '\0')
    need(r is not None and r[0] == 0)
    return r[1]


def replace(t, name, value):
    if isinstance(t, list):
        return [replace(x, name, value) for x in t]
    if not isinstance(t, tuple):
        return t
    if t[0] == 'name' and t[1] == name:
        return value
    if t[0] == 'comp':
        _, agg, body, gens, guard = t
        if any(g[0] == name for g in gens):
            return t  # the name is bound again inside
        return ('comp', agg, replace(body, name, value), [(g[0], replace(g[1], name, value)) for g in gens],
                replace(guard, name, value) if guard is not None else None)
    return tuple(replace(x, name, value) for x in t)


def expand(t):
    """Write out short finite sums with constant ends."""
    if isinstance(t, list):
        return [expand(x) for x in t]
    if not isinstance(t, tuple):
        return t
    if t[0] == 'comp':
        _, agg, body, gens, guard = t
        need(agg == 'sum' and guard is None and len(gens) == 1 and gens[0][1][0] == 'range')
        r, (_, lo, hi) = gens[0]
        lo, hi = number(lo), number(hi)
        need(lo.denominator == hi.denominator == 1 and 0 <= hi - lo < LIMIT)
        body = expand(body)
        out = None
        for v in range(int(lo), int(hi) + 1):
            term = replace(body, r, ('num', Fraction(v)))
            out = term if out is None else ('bin', '+', out, term)
        return out if out is not None else ('num', Fraction(0))
    return tuple(expand(x) for x in t)


def slopes(t, k, out):
    """The slopes in k that floor, ceil and mod need to be whole."""
    from .solve import _affine
    if isinstance(t, list):
        for x in t:
            slopes(x, k, out)
        return
    if not isinstance(t, tuple):
        return
    if t[0] == 'call' and t[1] in ('floor', 'ceil', 'mod') and mentions(t, k):
        args = t[2]
        need(len(args) == (2 if t[1] == 'mod' else 1))
        r = _affine(args[0], k)
        need(r is not None)
        if t[1] == 'mod':
            need(not mentions(args[1], k))
            c = number(args[1])
            # Quod's mod takes whole numbers only: a whole slope, offset and divisor keep it whole at every k
            need(c != 0 and c.denominator == 1 and r[0].denominator == 1 and r[1].denominator == 1)
            out.append(r[0] / c)
        else:
            out.append(r[0])
        slopes(args, k, out)  # an inner floor needs its own period
        return
    for x in t[1:]:
        slopes(x, k, out)


def simplify(t, m):
    """floor, ceil and mod of s m + t with whole slope, for whole m."""
    from .solve import _affine
    if isinstance(t, list):
        return [simplify(x, m) for x in t]
    if not isinstance(t, tuple):
        return t
    t = tuple(simplify(x, m) for x in t) if t[0] != 'num' else t
    if t[0] == 'call' and t[1] in ('floor', 'ceil', 'mod') and mentions(t, m):
        r = _affine(t[2][0], m)
        need(r is not None)
        s, b = r
        if t[1] == 'mod':
            c = number(t[2][1])
            need((s / c).denominator == 1)
            return ('num', b - c * math.floor(b / c))
        need(s.denominator == 1)
        whole = math.floor(b) if t[1] == 'floor' else math.ceil(b)
        return ('bin', '+', ('bin', '*', ('num', s), ('name', m)), ('num', Fraction(whole)))
    return t


def split(e, k, a):
    """(body in k, start 0) equal to the sum of e over k >= a, or None."""
    try:
        e2 = expand(e)
        found = []
        slopes(e2, k, found)
        if e2 == e and not found:
            return None
        period = 1
        for s in found:
            period = period * s.denominator // math.gcd(period, s.denominator)
            need(period <= LIMIT)
        out = None
        for r in range(period):
            at = ('bin', '+', ('num', Fraction(a + r)), ('bin', '*', ('num', Fraction(period)), ('name', k)))
            term = simplify(replace(e2, k, at), k)
            out = term if out is None else ('bin', '+', out, term)
        return out
    except Outside:
        return None
