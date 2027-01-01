"""Exact vertical slices for a bilinear graph entirely inside a rectangle."""
from fractions import Fraction as F
from .k1bind import polynomial, rational, require
from .parse import parse_expr


def height_integral(q, shared, args):
    require(len(q.vars) == 1 and len(args) == 7 and not (q.defs or q.lets))
    (c, domain), = q.vars
    test, x, left, right, y, bottom, top = args
    require(x[0] == y[0] == 'name')
    names = {c, x[1], y[1], q.finds[0][0]}
    require(len(names) == 4 and names.isdisjoint({'i', 'e', 'pi', 'inf', 'true', 'false', 'area2'}))
    require(shared is None or (names | {'area2'}).isdisjoint(set(shared.lets) | set(shared.defs)))
    require(domain[0] in '[(' and domain[-1] in '])' and domain.count(',') == 1)
    lo, hi = [rational(parse_expr(s.strip())) for s in domain[1:-1].split(',')]
    a, b, l, h = map(rational, (left, right, bottom, top))
    require(lo < hi and a < b and l < h)
    require(test[0] == 'cmp' and test[1] in (['<'], ['<=']) and test[2][0] == y)
    p = polynomial(test[2][1], [c, x[1]])
    require(set(p) <= {(0, 0), (0, 1), (1, 0), (1, 1)})

    def line(v):
        return (p.get((0, 0), F(0)) + v*p.get((0, 1), F(0)),
                p.get((1, 0), F(0)) + v*p.get((1, 1), F(0)))

    # Affine separately in both variables. Four corners exclude all clipping.
    for u, v in (line(a), line(b)):
        require(all(l <= u+v*t <= h for t in (lo, hi)))
    coefficient, slope = line((a+b)/2)
    return ('bin', '+', ('num', (b-a)*(coefficient-l)),
            ('bin', '*', ('num', (b-a)*slope), ('name', c)))
