"""Source-bound polynomial integrals. No sampled values or engine splits."""
from fractions import Fraction as F
from .k1bind import _answer_expr, polynomial, rational, require, token


def instantiate(definition, args, blocked):
    """Substitute closed rationals only, with no nested binders or helper calls."""
    params, call = definition
    require(len(params) == len(set(params)) == len(args) and 1 <= len(args) <= 8)
    require(call[:2] == ('call', 'integral') and len(call[2]) == 4)
    body, x, a, b = call[2]
    require(x[0] == 'name' and set(params).isdisjoint(blocked | {x[1]}))
    values = {p: ('num', rational(arg)) for p, arg in zip(params, args)}

    def subst(e):
        if e[0] == 'name':
            return values.get(e[1], e)
        if e[0] == 'neg':
            return ('neg', subst(e[1]))
        if e[0] == 'bin':
            u, v = subst(e[2]), subst(e[3])
            if e[1] == '^':
                v = ('num', rational(v))
            return ('bin', e[1], u, v)
        require(e[0] == 'num')
        return e

    return ('call', 'integral', [subst(body), x, subst(a), subst(b)])


def to_variable(q, shared, args):
    """Polynomial integral from a fixed rational to the declared unknown."""
    require(len(q.vars) == 1 and not (q.defs or q.lets) and len(args) == 4)
    body, t, a, b = args
    x = q.vars[0][0]
    require(t[0] == 'name' and b == ('name', x))
    names = {t[1], x, q.finds[0][0]}
    require(len(names) == 3 and names.isdisjoint({'integral', 'i', 'e', 'pi', 'inf', 'true', 'false'}))
    require(shared is None or (names | {'integral'}).isdisjoint(set(shared.defs) | set(shared.lets)))
    lo = rational(a)
    result = ('num', F(0))
    for (j,), c in polynomial(body, [t[1]]).items():
        require(j < 16)
        term = ('bin', '^', b, ('num', F(j+1)))
        diff = ('bin', '-', term, ('num', lo**(j+1)))
        result = ('bin', '+', result, ('bin', '*', ('num', c/(j+1)), diff))
    return result


def sine(q, shared):
    """Integrate sin(kx) only when both endpoint phases are integer multiples of pi."""
    require(not (q.vars or q.givens or q.finds or q.lets or q.defs) and len(q.answer[2]) == 4)
    body, x, a, b = q.answer[2]
    reserved = {'integral', 'sin', 'pi', 'i', 'e', 'inf', 'true', 'false'}
    require(x[0] == 'name' and x[1] not in reserved)
    require(shared is None or (reserved | {x[1]}).isdisjoint(set(shared.lets) | set(shared.defs)))
    require(body[:2] == ('call', 'sin') and len(body[2]) == 1)
    p = polynomial(body[2][0], [x[1]])
    require(set(p) == {(1,)} and p[(1,)])
    k = p[(1,)]

    def cosine(endpoint):
        coeff = polynomial(endpoint, ['pi'])
        require(all(j == (1,) or not v for j, v in coeff.items()))
        n = k*coeff.get((1,), F(0))
        require(n.denominator == 1 and abs(n) <= 32)
        term = 1
        for _ in range(abs(int(n))):
            term = ['*', term, -1]
        return term

    return ['bound', ['/', ['-', cosine(a), cosine(b)], token(k)]]


def query(q, shared):
    require(not (q.vars or q.finds or q.givens) and len(q.defs) <= 1)
    blocked = set(q.lets)
    if shared is not None:
        blocked.update(shared.lets)
        blocked.update(shared.defs)
    require('integral' not in blocked)
    blocks = []
    blocked.update({'i', 'e', 'pi', 'inf', 'true', 'false', 'integral'})
    require(blocked.isdisjoint(q.defs) and not (q.defs and q.lets))
    blocked.update(q.defs)
    used = False

    def read(e, sign):
        nonlocal used
        if e[0] == 'call' and e[1] in q.defs:
            e = instantiate(q.defs[e[1]], e[2], blocked)
            used = True
        if e[0] == 'bin' and e[1] in ('+', '-'):
            return read(e[2], sign) + read(e[3], sign if e[1] == '+' else -sign)
        if e[:2] != ('call', 'integral'):
            return sign*rational(e)
        require(len(e[2]) == 4 and len(blocks) < 8)
        body, x, a, b = e[2]
        require(x[0] == 'name' and x[1] not in blocked)
        def append(expr, lo, hi):
            p = polynomial(expr, [x[1]])
            degree = max((i for i, in p), default=0)
            require(degree <= 64 and len(blocks) < 8)
            cs = [token(sign*p.get((i,), F(0))) for i in range(degree+1)]
            blocks.append([token(lo), token(hi), cs])

        lo, hi = rational(a), rational(b)
        if body[:2] == ('call', 'deriv'):
            require(len(body[2]) == 3 and not (q.defs or q.lets))
            f, t, point = body[2]
            require(point == x and t[0] == 'name' and t != x and t[1] not in blocked)
            require({'deriv', 'abs'}.isdisjoint(blocked | {t[1], x[1]}))
            require(f[:2] == ('call', 'abs') and len(f[2]) == 1)
            p = polynomial(f[2][0], [t[1]])
            require(set(p) <= {(1,), (0,)} and p.get((1,)))
            slope, base = p[(1,)], p.get((0,), F(0))
            # Strict equal signs at both ends exclude every possible corner.
            start = slope*lo + base
            require(start*(slope*hi + base) > 0)
            body = ('num', slope if start > 0 else -slope)
        if body[:2] == ('call', 'cases'):
            # Both polynomials are total. The value at the single cut has zero area.
            require('cases' not in blocked and x[1] != 'cases' and len(body[2]) == 3)
            cond, left, right = body[2]
            require(cond[0] == 'cmp' and cond[1] in (['<'], ['<=']) and cond[2][0] == x)
            cut = rational(cond[2][1])
            require(min(lo, hi) < cut < max(lo, hi))
            if lo > hi:
                left, right = right, left
            append(left, lo, cut)
            append(right, cut, hi)
        else:
            append(body, lo, hi)
        return F(0)

    offset = read(_answer_expr(q), 1)
    require(blocks and (used or not q.defs))
    return ['polyint', token(offset), blocks]
