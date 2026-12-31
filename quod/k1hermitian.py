"""Lower small Gaussian-rational vectors to existing K1 arithmetic, not numeric answers."""
from fractions import Fraction as F
from math import isqrt
from .k1bind import rational, require, token

CALLS = {'i', 'norm', 'dist', 'proj', 'im', 'det', 'dot'}


def product(a, b, conjugate=False):
    x, y = a
    u, v = b
    return (['+' if conjugate else '-', ['*', x, u], ['*', y, v]],
            ['-' if conjugate else '+', ['*', x, v], ['*', y, u]])


def inner(a, b, conjugate=True):
    require(len(a) == len(b))
    x = y = 0
    for z, w in zip(a, b):
        u, v = product(z, w, conjugate)
        x, y = ['+', x, u], ['+', y, v]
    return x, y


def entry(e, depth=0):
    require(depth <= 4)
    if e == ('name', 'i'):
        return 0, 1
    if e[0] == 'neg':
        x, y = entry(e[1], depth+1)
        return ['-', 0, x], ['-', 0, y]
    if e[0] == 'bin' and e[1] in ('+', '-', '*'):
        a, b = entry(e[2], depth+1), entry(e[3], depth+1)
        if e[1] == '*':
            return product(a, b)
        return tuple([e[1], x, y] for x, y in zip(a, b))
    return token(rational(e)), 0


def square_root(t):
    # Pick a quadratic field. K1 checks every operation and the principal root.
    def value(e):
        if type(e) is not list:
            return F(e)
        op, a, b = e
        x, y = value(a), value(b)
        require(op in ('+', '-', '*'))
        return x*y if op == '*' else x+y if op == '+' else x-y

    x = value(t)
    require(x >= 0)
    d = x.numerator*x.denominator
    if isqrt(d)**2 == d:
        d = 2

    def lift(e):
        return [e[0], lift(e[1]), lift(e[2])] if type(e) is list else ['Q', d, e, 0]

    return ['sqrt', lift(t)]


def query(q, shared, answer):
    require(not (q.vars or q.finds or q.givens or q.defs) and len(q.lets) <= 2)
    blocked = set(shared.lets) | set(shared.defs) if shared is not None else set()
    require(blocked.isdisjoint(CALLS | set(q.lets)) and CALLS.isdisjoint(q.lets))
    used = set()

    def resolve(e):
        if e[0] == 'name' and e[1] in q.lets:
            used.add(e[1])
            return q.lets[e[1]]
        return e

    def vector(e, real=False):
        require(e[0] == 'list' and 1 <= len(e[1]) <= 8)
        return [(token(rational(x)), 0) if real else entry(x) for x in e[1]]

    def norm2(e):
        require(e[:2] == ('call', 'norm') and len(e[2]) == 1)
        v = e[2][0]
        if v[:2] == ('bin', '*'):
            m, u = resolve(v[2]), vector(resolve(v[3]))
            if m[0] == 'list':
                require(1 <= len(m[1]) <= 8)
                a = [inner(vector(row), u, False) for row in m[1]]
            else:
                a = [product(entry(m), z) for z in u]
        else:
            a = vector(resolve(v))
        return inner(a, a)[0]

    def projection(e):
        require(e[:2] == ('call', 'proj') and len(e[2]) == 2)
        b, a = (vector(resolve(v)) for v in e[2])
        return a, inner(a, b), inner(a, a)[0]

    e = q.answer
    kind = 'bound' if ' (+/- ' in answer else 'exact'
    if e[0] == 'cmp':
        require(e[1] in (['='], ['==']) and len(e[2]) == 2)
        kind, t = 'finite', ['cmp', ['='], list(map(norm2, e[2]))]
    elif e[:2] == ('call', 'norm'):
        t = square_root(norm2(e))
    elif e[:2] == ('bin', '^') and rational(e[3]) == 2:
        n = e[2]
        require(n[:2] == ('call', 'norm') and len(n[2]) == 1)
        if n[2][0][:2] == ('call', 'proj'):
            _, h, d = projection(n[2][0])
            t = ['/', product(h, h, True)[0], d]
        else:
            t = norm2(n)
    elif e[:2] == ('call', 'im') and len(e[2]) == 1:
        index = e[2][0]
        require(index[0] == 'index')
        a, h, d = projection(index[1])
        i = rational(index[2])
        require(i.denominator == 1 and 0 <= i < len(a))
        t = ['/', product(a[int(i)], h)[1], d]
    elif e[:2] == ('call', 'det') and len(e[2]) == 1:
        m = resolve(e[2][0])
        require(m[0] == 'list' and len(m[1]) == 2)
        rows = [vector(row, True) for row in m[1]]
        require(all(len(row) == 2 for row in rows))
        (a, b), (c, d) = rows
        t = ['-', ['*', a[0], d[0]], ['*', b[0], c[0]]]
    else:
        require(e[0] == 'call' and e[1] in ('dist', 'dot') and len(e[2]) == 2)
        a, b = [vector(resolve(v), e[1] == 'dot') for v in e[2]]
        require(len(a) == len(b))
        if e[1] == 'dist':
            u = [(['-', x, z], ['-', y, w]) for (x, y), (z, w) in zip(a, b)]
            t = square_root(inner(u, u)[0])
        else:
            t = inner(a, b)[0]
    require(used == set(q.lets))
    return [kind, t]
