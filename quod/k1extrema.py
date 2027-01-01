"""Translate a single rational objective. Cuts and candidates are untrusted hints."""
from fractions import Fraction as F
from .k1bind import polynomial, rational, require, token
from .parse import parse_expr


def scoped(q, shared, expr):
    """Only a closed rational local or a single small literal sum. No capture."""
    reserved = {'e', 'pi', 'i', 'inf', 'true', 'false', 'sum', q.finds[0][0]}
    reserved.update(n for n, _ in q.vars)
    if shared is not None:
        reserved.update(shared.lets)
        reserved.update(shared.defs)
    if q.lets:
        require(len(q.lets) == 1)
        name, value = next(iter(q.lets.items()))
        require(name not in reserved)
        value = rational(value)
        lo = hi = value
    else:
        require(expr[:2] == ('comp', 'sum') and len(expr[3]) == 1 and expr[4] is None)
        (name, source), = expr[3]
        require(name not in reserved and source[0] == 'range')
        lo, hi = map(rational, source[1:])
        require(lo.denominator == hi.denominator == 1 and 0 <= hi-lo < 32)
        expr = expr[2]

    used = False

    def expand(e, v):
        nonlocal used
        if e == ('name', name):
            used = True
            return ('num', v)
        if e[0] == 'neg':
            return ('neg', expand(e[1], v))
        if e[0] == 'bin':
            return ('bin', e[1], expand(e[2], v), expand(e[3], v))
        require(e[0] in ('num', 'name'))
        return e

    result = expand(expr, lo)
    require(used)
    for i in range(1, int(hi-lo)+1):
        result = ('bin', '+', result, expand(expr, lo+i))
    return result


def query(q, shared):
    require(1 <= len(q.vars) <= 2 and len(q.finds) == 1)
    x = q.vars[0][0]
    (name, mode, objective), = q.finds
    require(q.answer == ('name', name) and mode in ('min', 'max', 'inf', 'sup', 'value'))
    require(x != name and x not in ('e', 'i', 'inf', 'pi'))
    if shared is not None:
        require({x, name, 'inf'}.isdisjoint(set(shared.lets) | set(shared.defs)))

    alias = None
    if len(q.lets) == 1 and objective[0] == 'name' and objective[1] in q.lets:
        require(len(q.vars) == 1)
        key = objective[1]
        require(key not in (x, name, 'i', 'e', 'pi', 'inf', 'true', 'false', 'sum'))
        require(shared is None or (key not in shared.lets and key not in shared.defs))
        alias, objective = objective, q.lets[key]
        # Total polynomial over the declared unknown only. No lexical capture.
        polynomial(objective, [x])
    elif q.lets or objective[0] == 'comp':
        require(len(q.vars) == 1)
        objective = scoped(q, shared, objective)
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
        if g[0] == 'or':
            require(len(q.vars) == 1 and len(g) == 3 and not q.lets)
            left, right = g[1:]
            require(left[0] == right[0] == 'cmp' and left[2][0] == right[2][0] == ('name', x))
            require(left[1] in (['<'], ['<=']) and right[1] in (['>'], ['>=']))
            a, b = rational(left[2][1]), rational(right[2][1])
            require(a < b)
            # Total predicates only. Outside the open gap the product
            # is nonnegative. Exclude each strict endpoint separately.
            guards.append(['>=', [token(a*b), token(-a-b), 1]])
            if left[1] == ['<']:
                guards.append(['!=', [token(-a), 1]])
            if right[1] == ['>']:
                guards.append(['!=', [token(-b), 1]])
            continue
        if g[:2] == ('comp', 'any'):
            # A true witness is necessary and sufficient. The least j makes
            # x-j largest, so it witnesses whenever any defined term does.
            require(len(q.vars) == 1 and not q.lets and len(g[3]) == 1 and g[4] is None)
            (j, source), = g[3]
            reserved = {'any', 'ln', 'pi', 'i', 'e', 'inf', 'true', 'false'}
            require(type(j) is str and len({j, x, name}) == 3 and reserved.isdisjoint({j, x, name}))
            require(shared is None or {j, 'any', 'ln'}.isdisjoint(set(shared.defs) | set(shared.lets)))
            require(source[0] == 'range')
            lo, hi = map(rational, source[1:])
            require(lo.denominator == hi.denominator == 1 and lo <= hi)
            test = g[2]
            require(test[0] == 'cmp' and test[1] in (['>'], ['>=']))
            arg = ('bin', '-', ('name', x), ('name', j))
            require(test[2][0] == ('call', 'ln', [arg]) and rational(test[2][1]) == 0)
            guards.append([test[1][0], [token(-lo-1), 1]])
            continue
        require(g[0] == 'cmp' and len(g[1]) == 1 and len(g[2]) == 2)
        op = g[1][0]
        require(op in ('<', '>', '<=', '>=', '=', '==', '!='))
        op = '=' if op == '==' else op
        left, right = (objective if e == alias else e for e in g[2])
        if right[0] == 'call':
            left, right = right, left
            op = {'<': '>', '>': '<', '<=': '>=', '>=': '<=', '=': '=', '!=': '!='}[op]
        if left[0] == 'index' and left[1][:2] == ('call', 'sort'):
            require(len(q.vars) == 1 and op == '=' and mode == 'value' and not q.lets)
            require('sort' not in (x, name))
            require(shared is None or ('sort' not in shared.defs and 'sort' not in shared.lets))
            args, k = left[1][2], rational(left[2])
            require(k in (0, 1) and len(args) == 1 and args[0][0] == 'list' and len(args[0][1]) == 2)
            # Both entries must be on the correct side, with at least one equal.
            a, b = [('bin', '-', t, ('num', rational(right))) for t in args[0][1]]
            relation = '<=' if k == 1 else '>='
            guards.extend([[relation, coeffs(a)], [relation, coeffs(b)],
                           ['=', coeffs(('bin', '*', a, b))]])
            continue
        if left[0] != 'call':
            guards.append([op, coeffs(replace(('bin', '-', left, right)))])
            continue
        # Keep definedness as a separate guard, even for a tautological comparison.
        fn, args = left[1:]
        if fn in ('area2', 'integral'):
            from .k1area import height_integral
            from .k1integral import to_variable
            require(op == '=' and mode == 'value')
            translate = height_integral if fn == 'area2' else to_variable
            lhs = translate(q, shared, args)
            guards.append([op, coeffs(('bin', '-', lhs, ('num', rational(right))))])
            continue
        require(fn in ('sqrt', 'abs', 'ln') and len(args) == 1 and fn not in q.lets)
        require(fn not in dict(q.vars) and fn != name)
        require(shared is None or (fn not in shared.lets and fn not in shared.defs))
        u, c = replace(args[0]), rational(right)
        if fn == 'ln':
            require(c == 0)
            guards.append(['>', coeffs(u)])
            guards.append([op, coeffs(('bin', '-', u, ('num', F(1))))])
        else:
            if fn == 'sqrt':
                guards.append(['>=', coeffs(u)])
            else:
                u = ('bin', '^', u, ('num', F(2)))
            # Validate the polynomial even if its magnitude is compared with -1.
            if fn == 'abs' and c < 0:
                coeffs(u)
            # A nonnegative value minus a negative threshold has positive sign.
            guards.append([op, [1] if c < 0 else coeffs(('bin', '-', u, ('num', c*c)))])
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
