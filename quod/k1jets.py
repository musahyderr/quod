"""Translate local derivatives. Branch selection and differentiation belong to K1."""
from fractions import Fraction as F
from .k1bind import rational, require, token

CALLS = {'cases', 'floor', 'frac', 'mod', 'sgn', 'abs', 'deriv'}


def query(q, shared):
    require(not (q.vars or q.givens or q.finds) and len(q.defs) <= 1)
    blocked = set(q.lets) | set(q.defs)
    if shared is not None:
        outer = set(shared.lets) | set(shared.defs)
        require(blocked.isdisjoint(outer))
        blocked.update(outer)
    require(blocked.isdisjoint(CALLS))
    expr = q.answer
    if q.lets:
        require(len(q.lets) == 1 and expr == ('name', next(iter(q.lets))))
        expr = q.lets[expr[1]]

    def local(e, x):
        if e == x:
            return ['x']
        if e[0] == 'num':
            return token(e[1])
        if e[0] == 'neg':
            return ['-', 0, local(e[1], x)]
        if e[0] == 'bin':
            if e[1] == '^':
                n = rational(e[3])
                require(n.denominator == 1 and 1 <= n <= 16)
                return ['^', local(e[2], x), int(n)]
            require(e[1] in ('+', '-', '*', '/'))
            return [e[1], local(e[2], x), local(e[3], x)]
        require(e[0] == 'call' and e[1] in CALLS - {'deriv'})
        op, args = e[1:]
        if op == 'cases':
            require(len(args) == 3)
            c, yes, no = args
            require(c[0] == 'cmp' and len(c[1]) == 1 and c[1][0] in ('<', '<=', '>', '>='))
            return ['if', c[1][0], *(local(a, x) for a in (*c[2], yes, no))]
        if op == 'mod':
            require(len(args) == 2)
            d = rational(args[1])
            require(d.denominator == 1 and d > 0)
            return ['*', int(d), ['frac', ['/', local(args[0], x), int(d)]]]
        require(len(args) == 1)
        return [op, local(args[0], x)]

    def parts(e):
        if e[:2] == ('bin', '+'):
            return parts(e[2]) + parts(e[3])
        if e[:2] == ('bin', '-'):
            return parts(e[2]) + [token(-rational(e[3]))]
        require(e[0] == 'call')
        name, args = e[1:]
        if name == 'deriv':
            require(not q.defs and len(args) in (3, 4))
            body, x, point = args[:3]
            n = rational(args[3]) if len(args) == 4 else F(1)
        else:
            require(len(q.defs) == len(args) == 1)
            fn, (params, body) = next(iter(q.defs.items()))
            require(name in (fn+"'", fn+"''") and name not in blocked and len(params) == 1)
            x, point, n = ('name', params[0]), args[0], len(name)-len(fn)
        require(n in (1, 2) and x[0] == 'name' and x[1] not in blocked | CALLS | {'e', 'pi', 'i', 'inf'})
        return [[int(n), token(rational(point)), local(body, x)]]

    return ['jet', parts(expr)]
