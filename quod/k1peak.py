"""Bind an unscaled sine or cosine and exact endpoints in units of pi."""
from fractions import Fraction as F
from .k1bind import polynomial, rational, require, token
from .parse import parse_expr


def multiple(e):
    p = polynomial(e, ['pi'])
    require(all(k == (1,) or not c for k, c in p.items()))
    return token(p.get((1,), F(0)))


def query(q, shared):
    (x, domain), = q.vars
    (target, mode, body), = q.finds
    require(not (q.defs or q.lets) and mode == 'max' and q.answer == ('name', target))
    names = {'pi', 'e', 'inf', 'i', 'true', 'false', 'sin', 'cos', 'abs'}
    require(x != target and names.isdisjoint({x, target}))
    require(shared is None or (names | {x, target}).isdisjoint(set(shared.defs) | set(shared.lets)))
    require(domain[0] in '[(' and domain[-1] in '])' and domain.count(',') == 1)
    a, b = [parse_expr(s.strip()) for s in domain[1:-1].split(',')]
    right = domain[-1]
    if q.givens:
        require(b == ('name', 'inf') and right == ')' and len(q.givens) == 1)
        g = q.givens[0]
        require(g[0] == 'cmp' and g[1] in (['<'], ['<=']) and g[2][0] == ('name', x))
        b = g[2][1]
        right = ']' if g[1] == ['<='] else ')'
    outer = 'plain'
    if body[:2] == ('call', 'abs'):
        require(len(body[2]) == 1)
        outer, body = 'abs', body[2][0]
    elif body[:2] == ('bin', '^'):
        require(rational(body[3]) == 2)
        outer, body = 'square', body[2]
    require(body[0] == 'call' and body[1] in ('sin', 'cos') and body[2] == [('name', x)])
    return ['peak', body[1], outer, multiple(a), multiple(b), domain[0]+right]
