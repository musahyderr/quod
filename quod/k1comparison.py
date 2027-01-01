"""Compare one independently proved extremum with exact rational constants."""
from copy import copy
from fractions import Fraction as F

from . import k1extrema
from .k1bind import rational, require, token


def query(q, shared):
    require(len(q.vars) == len(q.finds) == 1 and not (q.lets or q.defs))
    (name, mode, _), = q.finds
    require(mode in ('min', 'max'))
    require({name, q.vars[0][0]}.isdisjoint({'i', 'e', 'pi', 'inf', 'true', 'false'}))
    sub = copy(q)
    sub.answer = target = ('name', name)
    base = k1extrema.query(sub, shared)
    require(base[3] == [1] and len(base[2]) <= 5 and len(base[4]) <= 8)
    many = q.answer[0] == 'list'
    xs = q.answer[1] if many else [q.answer]
    require(1 <= len(xs) <= 16)
    ops = []
    flip = {'>': '<', '<': '>', '<=': '>=', '>=': '<=', '=': '=', '!=': '!='}
    for t in xs:
        if t[0] != 'cmp':
            ops.append(['literal', token(rational(t))])
            continue
        require(len(t[1]) == 1 and len(t[2]) == 2)
        op = '=' if t[1][0] == '==' else t[1][0]
        require(op in flip)
        a, b = t[2]
        if b == target:
            a, b, op = b, a, flip[op]
        require(a == target)
        ops.append([op, token(rational(b))])
    require(any(op != 'literal' for op, _ in ops))
    return ['compare_ext', base, 'list' if many else 'single', ops]


def expected(query, answer):
    if query[2] == 'single':
        require(answer in ('true', 'false'))
        return answer.upper()
    require(answer.startswith('[') and answer.endswith(']'))
    return [x.upper() if x in ('true', 'false') else token(F(x)) for x in answer[1:-1].split(', ')]


def propose(query):
    """Untrusted candidate search on rational stationary points and boundaries."""
    import operator
    from sympy import Poly, Symbol, QQ
    _, mode, p, _, guards = query
    x = Symbol('x')

    def poly(cs):
        require(len(cs) <= 5)
        return Poly.from_list(list(map(F, reversed(cs))), x, domain=QQ)

    f = poly(p)
    compare = {'<': operator.lt, '>': operator.gt, '=': operator.eq,
               '<=': operator.le, '>=': operator.ge, '!=': operator.ne}
    tests = [(compare[op], poly(cs)) for op, cs in guards]
    points = set()
    for g in [f.diff(), *(g for _, g in tests)]:
        if g.degree() > 0:
            roots = g.ground_roots()
            require(sum(roots.values()) == g.degree())
            points.update(roots)
    values = [F(f.eval(t)) for t in points if all(op(g.eval(t), 0) for op, g in tests)]
    require(values)
    v = token((min if mode == 'min' else max)(values))
    return k1extrema.propose(query, [v, v])
