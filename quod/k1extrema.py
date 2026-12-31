"""Translate a single rational objective. Cuts and candidates are untrusted hints."""
from fractions import Fraction as F
from .k1bind import polynomial, rational, require, token
from .parse import parse_expr


def query(q, shared):
    require(len(q.vars) == len(q.finds) == 1 and not q.lets)
    (x, domain), = q.vars
    (name, mode, objective), = q.finds
    require(q.answer == ('name', name) and mode in ('min', 'max', 'inf', 'sup', 'value'))
    require(x != name and x not in ('e', 'i', 'inf', 'pi'))
    if shared is not None:
        require({x, name, 'inf'}.isdisjoint(set(shared.lets) | set(shared.defs)))

    def coeffs(e):
        p = polynomial(e, [x])
        degree = max((k for k, in p), default=0)
        require(degree <= 16)
        return [token(p.get((i,), F(0))) for i in range(degree+1)]

    guards = []
    if domain != 'R':
        require(domain[0] in '[(' and domain[-1] in '])' and domain.count(',') == 1)
        a, b = [parse_expr(t.strip()) for t in domain[1:-1].split(',')]
        if a != ('neg', ('name', 'inf')):
            guards.append(['>=' if domain[0] == '[' else '>', [token(-rational(a)), 1]])
        if b != ('name', 'inf'):
            guards.append(['<=' if domain[-1] == ']' else '<', [token(-rational(b)), 1]])
    for g in q.givens:
        require(g[0] == 'cmp' and len(g[1]) == 1 and len(g[2]) == 2)
        op = g[1][0]
        require(op in ('<', '>', '<=', '>=', '=', '==', '!='))
        guards.append(['=' if op == '==' else op, coeffs(('bin', '-', *g[2]))])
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
