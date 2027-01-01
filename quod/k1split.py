"""Bind both sides of one ordered cut. No partition is supplied by the solver."""
from copy import copy
from fractions import Fraction as F
from . import k1extrema
from .k1bind import polynomial, rational, require, token
from .parse import parse_expr


def query(q, shared):
    require(len(q.vars) == len(q.finds) == 1 and not (q.lets or q.defs or q.givens))
    (x, domain), = q.vars
    (name, mode, body), = q.finds
    require(q.answer == ('name', name) and mode in ('max', 'min'))
    reserved = {'sgn', 'cases', 'e', 'i', 'inf', 'pi', 'true', 'false'}
    require(x != name and reserved.isdisjoint({x, name}))
    require(shared is None or (reserved | {x, name}).isdisjoint(set(shared.defs) | set(shared.lets)))
    require(domain[0] == '[' and domain[-1] == ']' and domain.count(',') == 1)
    a, b = [rational(parse_expr(s.strip())) for s in domain[1:-1].split(',')]
    require(a < b)
    if body[:2] == ('call', 'cases'):
        require(len(body[2]) == 3)
        cond, left, right = body[2]
        require(cond[0] == 'cmp' and cond[1] in (['<'], ['<=']) and cond[2][0] == ('name', x))
        c, closed = rational(cond[2][1]), cond[1] == ['<=']
        require((a < c or a == c and closed) and (c < b or c == b and not closed))
    else:
        require(a == 0 and body[:2] == ('bin', '-') and body[2] == ('call', 'sgn', [('name', x)]))
        k = rational(body[3])
        c, closed, left, right = F(0), True, ('num', -k), ('num', 1-k)

    def piece(expr, lo, hi, flags):
        sub = copy(q)
        sub.vars = [(x, flags[0]+str(lo)+','+str(hi)+flags[1])]
        sub.finds = [(name, mode, expr)]
        base = k1extrema.query(sub, shared)
        require(len(base[2]) <= 3 and base[3] == [1])
        return base

    return ['split_ext', mode, [piece(left, a, c, '[]' if closed else '[)'),
                                piece(right, c, b, '(]' if closed else '[]')]]


def mixed(q, shared):
    """For each fixed real, an affine function on an integer interval
    takes both extrema at its endpoints, regardless of the slope's sign.
    """
    require(len(q.vars) == 2 and len(q.finds) == 1 and not (q.givens or q.lets or q.defs))
    (j, discrete), (x, continuous) = sorted(q.vars, key=lambda v: '..' not in v[1])
    (name, mode, expr), = q.finds
    require(mode in ('max', 'min') and q.answer == ('name', name))
    names = {j, x, name}
    require(len(names) == 3 and names.isdisjoint({'e', 'i', 'pi', 'inf', 'true', 'false'}))
    require(shared is None or names.isdisjoint(set(shared.lets) | set(shared.defs)))
    source = parse_expr(discrete)
    require(source[0] == 'range' and continuous[0] in '[(' and continuous[-1] in '])')
    lo, hi = map(rational, source[1:])
    require(lo.denominator == hi.denominator == 1 and lo <= hi)
    p = polynomial(expr, [j, x])
    require(all(i <= 1 and k <= 2 for i, k in p))
    sub = copy(q)
    sub.vars = [(x, continuous)]
    sub.finds = [(name, mode, ('name', x))]
    guards = k1extrema.query(sub, shared)[4]
    require(len(guards) == 2)

    def at(n):
        cs = [token(p.get((0, k), F(0)) + n*p.get((1, k), F(0))) for k in range(3)]
        return ['extremum', mode, cs, [1], guards]

    return ['split_ext', mode, [at(lo), at(hi)]]


def propose(query):
    """Suggest exact values. K1 rechecks every branch and the attaining index."""
    _, mode, parts = query
    best = min if mode == 'min' else max
    values, attained, charts = [], [], []
    for part in parts:
        (lop, ls), (hop, hs) = part[4]
        a, b = -F(ls[0]), -F(hs[0])
        k, m, n = (list(map(F, part[2])) + [F(0)]*2)[:3]
        points = {a, b, (a+b)/2}
        if n and a < -m/(2*n) < b:
            points.add(-m/(2*n))
        data = {t: k+t*(m+n*t) for t in points}
        v = best(data.values())
        values.append(v)
        attained.append(any(y == v and (t > a or lop == '>=') and (t < b or hop == '<=')
                            for t, y in data.items()))
        charts.append(k1extrema.propose(part, [token(v), token(v)]))
    for i, v in enumerate(values):
        if attained[i] and v == best(values):
            return [i, charts]
    require(False)
