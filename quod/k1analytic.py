"""Direct geometric identities. Establish convergence before translating."""
from copy import copy
from fractions import Fraction as F

from . import k1extrema
from .k1bind import polynomial, rational, require, token
from .parse import parse_expr


def series(call, shared, names):
    require(call[0] == 'call' and call[1] in ('suminf', 'series') and len(call[2]) == 3)
    term, k, start = call[2]
    reserved = {'e', 'i', 'true', 'false', 'pi', 'inf', 'exp', 'ln', 'suminf', 'series'}
    require(k[0] == 'name' and k[1] not in names and rational(start) == 0)
    names = names | {k[1]}
    require(names.isdisjoint(reserved))
    require(shared is None or (reserved | names).isdisjoint(set(shared.defs) | set(shared.lets)))
    return term, k


def finite_exp(q, shared):
    """Expand at most two small literal rational lists, in lexical scope."""
    require(not (q.vars or q.lets or q.defs or q.givens or q.finds))
    _, _, body, generators, guard = q.answer
    require(body[:2] == ('call', 'exp') and len(body[2]) == 1 and 1 <= len(generators) <= 2)
    outer = set(shared.lets) | set(shared.defs) if shared is not None else set()
    require(outer.isdisjoint({'exp', 'sum'}))
    blocked = outer | {'e', 'pi', 'i', 'inf', 'true', 'false', 'exp', 'sum'}
    terms = []

    def value(t, env):
        def substitute(e):
            if e[0] == 'name':
                require(e[1] in env)
                return ('num', env[e[1]])
            if e[0] == 'neg':
                return ('neg', substitute(e[1]))
            if e[0] == 'bin':
                return ('bin', e[1], substitute(e[2]), substitute(e[3]))
            require(e[0] == 'num')
            return e
        return rational(substitute(t))

    def expand(i, env):
        if i < len(generators):
            name, source = generators[i]
            require(type(name) is str and name not in blocked and name not in env)
            require(source[0] == 'list' and 1 <= len(source[1]) <= 6)
            for expr in source[1]:
                expand(i+1, {**env, name: value(expr, env)})
            return
        if guard is not None:
            require(guard[0] == 'cmp' and guard[1] in (['<'], ['<=']))
            a, b = [value(arg, env) for arg in guard[2]]
            if a > b or (a == b and guard[1] == ['<']):
                return
        terms.append(['exp', token(value(body[2][0], env))])

    expand(0, {})
    require(terms)
    result = terms[0]
    for term in terms[1:]:
        result = ['+', result, term]
    return ['bound', result]


def telescope(q, shared):
    """For d positive, the 1/(j+d) tail cancels after shifting by d."""
    require(len(q.lets) == 1 and len(q.answer[2]) == 3)
    name, value = next(iter(q.lets.items()))
    term, j, start = q.answer[2]
    require(start == ('name', name) and j[0] == 'name' and j != start)
    names = {name, j[1]}
    reserved = {'i', 'pi', 'e', 'inf', 'true', 'false', 'series', 'suminf'}
    require(names.isdisjoint(reserved))
    require(shared is None or (reserved | names).isdisjoint(set(shared.defs) | set(shared.lets)))
    d = rational(value)
    require(d.denominator == 1 and 1 <= d <= 16)
    require(term[:2] == ('bin', '/') and term[3] == ('bin', '*', j, ('bin', '+', j, start)))
    # All denominators are positive. The d trailing reciprocals tend to zero.
    total = 0
    for k in range(int(d), 2*int(d)):
        total = ['+', total, ['/', 1, k]]
    return ['bound', ['*', token(rational(term[2])/d), total]]


def direct(q, shared):
    require(not (q.finds or q.defs or q.vars or q.givens))
    if q.lets:
        return telescope(q, shared)
    term, k = series(q.answer, shared, set())
    if term[:2] == ('call', 'exp'):
        require(len(term[2]) == 1)
        p = polynomial(term[2][0], [k[1]])
        require(set(p) == {(1,)} and -8 <= p[1,] < 0)
        first, ratio = 1, ['exp', token(p[1,])]
    else:
        require(term[:2] == ('bin', '/'))
        a, b = term[2:]
        if b == ('call', 'fact', [k]):
            require(k[1] != 'fact' and (shared is None or
                    ('fact' not in shared.lets and 'fact' not in shared.defs)))
            # Direct Maclaurin expansion. Exclude 0^0 at the first term.
            if a[:2] == ('bin', '^') and a[3] == k:
                x = rational(a[2])
                require(x and abs(x) <= 8)
                return ['bound', ['exp', token(x)]]
            return ['bound', ['*', token(rational(a)), ['exp', 1]]]
        require(a[:2] == ('call', 'ln') and len(a[2]) == 1 and b[:2] == ('bin', '^') and b[3] == k)
        x, base = rational(a[2][0]), rational(b[2])
        require(x > 0 and abs(base) > 1)
        first, ratio = ['ln', token(x)], token(1/base)
    return ['bound', ['/', first, ['-', 1, ratio]]]


def equation(q, shared):
    require(len(q.givens) == len(q.vars) == len(q.finds) == 1 and not (q.lets or q.defs))
    (x, domain), = q.vars
    (target, mode, obj), = q.finds
    require(mode == 'value' and obj == ('name', x) and x != target)
    require(domain[0] in '[(' and domain[-1] in '])' and domain.count(',') == 1)
    lo, hi = [rational(parse_expr(t.strip())) for t in domain[1:-1].split(',')]
    require(0 <= lo < hi <= 1 and (lo or domain[0] == '(') and (hi < 1 or domain[-1] == ')'))
    g = q.givens[0]
    require(g[0] == 'cmp' and g[1] in (['='], ['==']) and len(g[2]) == 2)
    body, k = series(g[2][0], shared, {x, target})
    require(body == ('bin', '^', obj, k))
    inverse = ('bin', '-', ('num', F(1)), obj)
    rhs = ('bin', '*', ('num', rational(g[2][1])), inverse)
    sub = copy(q)
    sub.givens = [('cmp', ['='], [('num', F(1)), rhs])]
    return k1extrema.query(sub, shared)
