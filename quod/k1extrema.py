"""Translate a single rational objective. Cuts and candidates are untrusted hints."""
from fractions import Fraction as F
from .k1bind import polynomial, rational, require, token
from .parse import parse_expr


def query(q, shared):
    require(1 <= len(q.vars) <= 2 and len(q.finds) == 1 and not q.lets)
    x = q.vars[0][0]
    (name, mode, objective), = q.finds
    require(q.answer == ('name', name) and mode in ('min', 'max', 'inf', 'sup', 'value'))
    require(x != name and x not in ('e', 'i', 'inf', 'pi'))
    if shared is not None:
        require({x, name, 'inf'}.isdisjoint(set(shared.lets) | set(shared.defs)))

    guards = []
    if len(q.vars) == 2:
        # A globally invertible parametrisation, never an engine substitution.
        # Only a constant nonzero pivot makes every x determine exactly one y.
        y = q.vars[1][0]
        require(y not in (x, name, 'e', 'i', 'pi', 'inf'))
        g = q.givens[0] if q.givens else None
        require(g and g[0] == 'cmp' and g[1] in (['='], ['==']) and len(g[2]) == 2)
        p = polynomial(('bin', '-', *g[2]), [x, y])
        require(set(p) <= {(0, 0), (1, 0), (0, 1)} and p.get((0, 1)))
        a, b = (-p.get(i, F(0))/p[0, 1] for i in ((0, 0), (1, 0)))
        line = ('bin', '+', ('num', a), ('bin', '*', ('num', b), ('name', x)))

        def replace(e):
            if e[0] == 'bin':
                return ('bin', e[1], replace(e[2]), replace(e[3]))
            if e[0] == 'neg':
                return ('neg', replace(e[1]))
            require(e[0] in ('name', 'num'))
            return line if e == ('name', y) else e

        objective = replace(objective)
    else:
        def replace(e):
            return e

    def coeffs(e):
        p = polynomial(e, [x])
        degree = max((k for k, in p), default=0)
        require(degree <= 16)
        return [token(p.get((i,), F(0))) for i in range(degree+1)]

    for variable, domain in q.vars:
        if domain == 'R':
            continue
        require(domain[0] in '[(' and domain[-1] in '])' and domain.count(',') == 1)
        a, b = [parse_expr(t.strip()) for t in domain[1:-1].split(',')]
        t = replace(('name', variable))
        if a != ('neg', ('name', 'inf')):
            guards.append(['>=' if domain[0] == '[' else '>', coeffs(('bin', '-', t, ('num', rational(a))))])
        if b != ('name', 'inf'):
            guards.append(['<=' if domain[-1] == ']' else '<', coeffs(('bin', '-', t, ('num', rational(b))))])
    for g in q.givens:
        require(g[0] == 'cmp' and len(g[1]) == 1 and len(g[2]) == 2)
        op = g[1][0]
        require(op in ('<', '>', '<=', '>=', '=', '==', '!='))
        guards.append(['=' if op == '==' else op, coeffs(replace(('bin', '-', *g[2])))])
    # Keep the original denominator, even when the numerator shares a factor.
    p, d = objective, ('num', F(1))
    if p[:2] == ('bin', '/'):
        p, d = p[2:]
    elif p[0] == 'bin' and p[1] in ('+', '-') and p[3][:2] == ('bin', '/'):
        d = p[3][3]
        p = ('bin', p[1], ('bin', '*', p[2], d), p[3][2])
    return ['extremum', mode, coeffs(p), coeffs(d), guards]


def propose(query, result):
    _, _, p, d, guards = query
    a, b = map(F, result)
    for n in (1, 10, 100, 1000, 10000):
        v = ((a+b)/2).limit_denominator(n)
        if a <= v <= b:
            break
    else:
        require(a == b)
        v = a
    require(len(guards) <= 10)
    from sympy import Poly, QQ, Symbol
    x = Symbol('x')

    def poly(cs):
        return Poly.from_list(list(map(F, reversed(cs))), x, domain=QQ)

    factors = [poly(p)-poly(d)*v, poly(d), *(poly(c) for _, c in guards)]
    product = poly([1])
    limit = F(2)
    for f in factors:
        if f.degree() > 0:
            product *= f
            require(product.degree() <= 32)
            limit = max(limit, 2+max(abs(F(c)/F(f.LC())) for c in f.all_coeffs()))
    cuts = [token(-limit)]
    for (l, h), _ in product.intervals(eps=QQ(1, 10**12)):
        cuts.append(token(F(l)) if l == h else [token(F(l)), token(F(h))])
    return [token(v), cuts + [token(limit)]]
