"""Exact domain and affine scale for elementary images of unbounded intervals."""
from .k1bind import polynomial, rational, require, token
from .parse import parse_expr


def query(q, shared):
    require(len(q.vars) == len(q.finds) == 1 and not (q.lets or q.defs or q.givens))
    (x, domain), = q.vars
    (target, mode, body), = q.finds
    names = {'atan', 'exp', 'i', 'pi', 'e', 'inf', 'R', 'true', 'false'}
    require(x != target and names.isdisjoint({x, target}) and q.answer == ('name', target))
    require(shared is None or (names | {x, target}).isdisjoint(set(shared.lets) | set(shared.defs)))
    if domain == 'R':
        require(body[0] == 'call' and (body[1], mode) in (('atan', 'sup'), ('exp', 'inf')))
        require(len(body[2]) == 1)
        p = polynomial(body[2][0], [x])
        require(set(p) <= {(0,), (1,)} and p.get((1,)))
        return ['unbounded_range', body[1], mode, token(p[(1,)])]
    require(domain[0] == '[' and domain[-1] == ')' and domain.count(',') == 1)
    a, b = [parse_expr(s.strip()) for s in domain[1:-1].split(',')]
    require(rational(a) == 0 and b == ('name', 'inf') and mode == 'max')
    require(body[:2] == ('bin', '*') and body[2] == ('name', x))
    require(body[3][:2] == ('call', 'exp') and len(body[3][2]) == 1)
    p = polynomial(body[3][2][0], [x])
    require(set(p) == {(1,)} and p[(1,)] < 0)
    return ['unbounded_range', 'xexp', mode, token(p[(1,)])]
