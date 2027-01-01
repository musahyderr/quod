"""Certificates for the independent checker K1 (kernel/k1), written without
reading K1's code beyond its published certificate format: one JSON query line and one JSON proof line.

Supported today: a claim `find t = forall c` / `exists c` whose condition and givens are each one comparison between
polynomials in the unknowns, over closed intervals with rational ends (givens: the claim_given format Musa approved on
27 December, base reason only). Quod's own proof (a covering of the domain by
boxes on which the condition is decided, or a witness point) is written out with exact rational ends; K1 recomputes every
bound itself. Anything else raises Unsupported: no certificate, never a partial one.

This module is not trusted: a wrong certificate is rejected by K1, never accepted because Quod wrote it."""
import json
from fractions import Fraction

from .interval import I


class Unsupported(Exception):
    pass


MAX_TERMS = 2000
OPS = {'<': '<', '<=': '<=', '=': '=', '==': '=', '!=': '!=', '>=': '>=', '>': '>'}


def _poly(ast, names):
    """{exponents: coefficient} of a polynomial expression in `names`, exactly"""
    k = ast[0] if isinstance(ast, tuple) else None
    n = len(names)
    if k == 'num':
        return {(0,) * n: Fraction(ast[1])}
    if k == 'name' and ast[1] in names:
        e = [0] * n
        e[names.index(ast[1])] = 1
        return {tuple(e): Fraction(1)}
    if k == 'neg':
        return {e: -c for e, c in _poly(ast[1], names).items()}
    if k == 'bin' and ast[1] in '+-':
        out = dict(_poly(ast[2], names))
        for e, c in _poly(ast[3], names).items():
            out[e] = out.get(e, 0) + (c if ast[1] == '+' else -c)
        return {e: c for e, c in out.items() if c}
    if k == 'bin' and ast[1] == '/':
        d = _poly(ast[3], names)
        if set(d) - {(0,) * n} or not d:
            raise Unsupported('a quotient')  # division by a constant (such as 1/2) only
        c = d[(0,) * n]
        return {e: v / c for e, v in _poly(ast[2], names).items()}
    if k == 'bin' and ast[1] == '*':
        return _times(_poly(ast[2], names), _poly(ast[3], names))
    if k == 'bin' and ast[1] == '^' and isinstance(ast[3], tuple) and ast[3][0] == 'num':
        m = Fraction(ast[3][1])
        if m.denominator != 1 or not 0 <= m <= 64:
            raise Unsupported('a power that is not a small whole number')
        out, base = {(0,) * n: Fraction(1)}, _poly(ast[2], names)
        for _ in range(int(m)):
            out = _times(out, base)
            if len(out) > MAX_TERMS:
                raise Unsupported('too many terms')
        return out
    raise Unsupported('not a polynomial: %s' % (k,))


def _times(a, b):
    if len(a) * len(b) > MAX_TERMS * 8:
        raise Unsupported('too many terms')
    out = {}
    for ea, ca in a.items():
        for eb, cb in b.items():
            e = tuple(x + y for x, y in zip(ea, eb))
            out[e] = out.get(e, 0) + ca * cb
    return {e: c for e, c in out.items() if c}


def rat(q):
    """K1's rational syntax: an integer, or the string 'p/q'"""
    q = Fraction(q)
    return q.numerator if q.denominator == 1 else '%d/%d' % (q.numerator, q.denominator)


COMPLEMENT = {'<': '>=', '<=': '>', '=': '!=', '!=': '=', '>=': '<', '>': '<='}
IMPOSSIBLE = {  # the comparison p op 0 holds nowhere on a box where p lies in [l, h] (ChatGPT's base reason)
    '<': lambda l, h: l >= 0, '<=': lambda l, h: l > 0, '=': lambda l, h: h < 0 or l > 0,
    '!=': lambda l, h: l == h == 0, '>=': lambda l, h: h < 0, '>': lambda l, h: h <= 0}
HOLDS = {'<': lambda v: v < 0, '<=': lambda v: v <= 0, '=': lambda v: v == 0, '!=': lambda v: v != 0,
         '>=': lambda v: v >= 0, '>': lambda v: v > 0}


def _comparison(cond, names):
    """(terms {exponents: coefficient} of lhs - rhs, K1 operator) for one comparison"""
    if not (isinstance(cond, tuple) and cond[0] == 'cmp' and len(cond[1]) == 1 and cond[1][0] in OPS):
        raise Unsupported('a condition that is not one comparison')
    return _poly(('bin', '-', cond[2][0], cond[2][1]), names), OPS[cond[1][0]]


def _wire(terms, n):
    return [[rat(c), list(e)] for e, c in sorted(terms.items())] or [[0, [0] * n]]


def _bound(terms, box):
    """an enclosure of a polynomial on a box of exact intervals, term by term as K1 computes it"""
    def mul(a, b):
        v = (a[0] * b[0], a[0] * b[1], a[1] * b[0], a[1] * b[1])
        return min(v), max(v)

    def power(ab, k):
        a, b = ab
        if k == 0:
            return Fraction(1), Fraction(1)
        if k % 2:
            return a ** k, b ** k
        return (Fraction(0) if a <= 0 <= b else min(a ** k, b ** k)), max(a ** k, b ** k)
    lo = hi = Fraction(0)
    for e, c in terms.items():
        v = (c, c)
        for axis, k in zip(box, e):
            v = mul(v, power(axis, k))
        lo, hi = lo + v[0], hi + v[1]
    return lo, hi


def _value(terms, pt):
    total = Fraction(0)
    for e, c in terms.items():
        t = c
        for x, k in zip(pt, e):
            t *= x ** k
        total += t
    return total


def _ends(variables):
    ends = []
    for v in variables:
        lo, hi = getattr(v, 'exact', (None, None))
        if v.kind != 'real' or lo is None or hi is None or v.lo_open or v.hi_open:
            raise Unsupported('an unknown without a closed interval with rational ends')
        ends.append((lo, hi))
    return ends


def claim_query(kind, cond, variables, givens=()):
    """the K1 query for a claim, its exact domain and the list H of (terms, operator) that no point may satisfy
    together in a cover: the givens, then the goal (exists) or its complement (forall)"""
    names = [v.name for v in variables]
    n = len(names)
    ends = _ends(variables)
    goal, op = _comparison(cond, names)
    gs = [_comparison(g, names) for g in givens]
    mode = 'all' if kind == 'forall' else 'some'
    dom = [[rat(a), rat(b)] for a, b in ends]
    if gs:
        query = ['claim_given', mode, dom, [[_wire(t, n), o] for t, o in gs], _wire(goal, n), op]
    else:
        query = ['claim', mode, dom, _wire(goal, n), op]
    H = gs + [(goal, op if kind == 'exists' else COMPLEMENT[op])]
    return query, ends, H


def _clip(env, names, ends):
    box = []
    for n, (lo, hi) in zip(names, ends):
        a, b = max(lo, Fraction(env[n].lo)), min(hi, Fraction(env[n].hi))
        if a > b:
            return None
        box.append((a, b))
    return box


def _reasons(H, box, depth):
    """[(box, index of a test in H impossible on it by K1's bound)] covering box, halving the widest side"""
    i = next((i for i, (t, o) in enumerate(H, 1) if IMPOSSIBLE[o](*_bound(t, box))), None)
    if i is not None:
        return [(box, i)]
    k = max(range(len(box)), key=lambda j: box[j][1] - box[j][0]) if box else None
    if depth == 0 or k is None or box[k][0] == box[k][1]:
        raise Unsupported('a box on which no condition is impossible by K1\'s bound')
    m = (box[k][0] + box[k][1]) / 2
    left, right = list(box), list(box)
    left[k], right[k] = (box[k][0], m), (m, box[k][1])
    return _reasons(H, left, depth - 1) + _reasons(H, right, depth - 1)


def witness_value(x):
    """A box witness certifies every point. Export its exact rational midpoint."""
    return Fraction(x.mid if isinstance(x, I) else x)


def claim_certificate(kind, cond, variables, givens, truth, witness, cover, out=(), nowhere=False):
    """(query line, proof line) for K1. `cover` holds the boxes on which Quod decided the condition and `out` those on
    which a given is false (for forall TRUE and exists FALSE); `witness` the point or box that settled it otherwise. Boxes
    are clipped to the exact domain. Every cover box gets a reason K1 recomputes (with givens: the index of a test that is
    impossible on the whole box, by K1's own term-wise bound); a box without one means no certificate at all."""
    if nowhere:
        raise Unsupported('a given without a value on part of the domain')
    query, ends, H = claim_query(kind, cond, variables, givens)
    names = [v.name for v in variables]
    witness_kind = (kind == 'exists') == truth
    if witness_kind:
        if witness is None:
            raise Unsupported('no witness was recorded')
        pt = []
        for n, (lo, hi) in zip(names, ends):
            x = witness_value(witness[n])
            if not lo <= x <= hi:
                raise Unsupported('the witness lies outside the exact domain')
            pt.append(x)
        if not all(HOLDS[o](_value(t, pt)) for t, o in H):
            raise Unsupported('the witness does not satisfy every condition exactly')
        evidence = ['witness', [rat(x) for x in pt]]
    else:
        if not cover and not out:
            raise Unsupported('no covering was recorded')
        entries = []
        for env in list(out) + list(cover):
            box = _clip(env, names, ends)
            if box is None:
                continue
            # M07: every box, with or without givens, gets a reason K1's term-wise bound recomputes; a box too wide
            # for the bound is halved, and a certificate is withheld when that does not settle it
            for part, i in _reasons(H, box, 12):
                wire = [[rat(a), rat(b)] for a, b in part]
                entries.append([wire, ['impossible', i]] if givens else wire)
        evidence = ['cover', entries]
    rule = query[0]
    proof = {'rule': rule, 'inputs': [query, evidence], 'result': 'TRUE' if truth else 'FALSE'}
    return json.dumps(query, separators=(',', ':')), json.dumps(proof, separators=(',', ':'))
