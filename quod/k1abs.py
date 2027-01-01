"""Bind sums and differences of absolute affine functions."""
from fractions import Fraction as F
from .k1bind import polynomial, rational, require, token
from .parse import parse_expr


def query(q, shared):
    require(len(q.vars) == len(q.finds) == 1 and not (q.lets or q.defs or q.givens))
    (x, domain), = q.vars
    (target, mode, body), = q.finds
    require(mode in ('min', 'max') and q.answer == ('name', target))
    names = {'abs', 'e', 'i', 'pi', 'inf', 'R', 'true', 'false'}
    require(x != target and names.isdisjoint({x, target}))
    require(shared is None or (names | {x, target}).isdisjoint(set(shared.lets) | set(shared.defs)))
    bounds = []
    if domain != 'R':
        require(domain[0] == '[' and domain[-1] == ']' and domain.count(',') == 1)
        bounds = [token(rational(parse_expr(s.strip()))) for s in domain[1:-1].split(',')]
    terms = []

    def read(t, sign):
        if t[0] == 'neg':
            return read(t[1], -sign)
        if t[0] == 'bin' and t[1] in ('+', '-'):
            return read(t[2], sign) + read(t[3], sign if t[1] == '+' else -sign)
        if t[:2] != ('call', 'abs'):
            return sign*rational(t)
        require(len(t[2]) == 1 and len(terms) < 32)
        p = polynomial(t[2][0], [x])
        require(set(p) <= {(1,), (0,)} and p.get((1,)))
        terms.append([sign, token(p[(1,)]), token(p.get((0,), F(0)))])
        return F(0)

    offset = read(body, 1)
    require(terms)
    return ['abs_ext', mode, bounds, token(offset), terms]
