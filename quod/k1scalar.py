"""Source-side translation for K1's point, field and series language."""
from fractions import Fraction as F
from math import isqrt
import re

from .k1bind import rational, require, token


def printed(s):
    """The exact interval displayed to the reader, without widening it."""
    m = re.fullmatch(r'([^ ]+) \(\+/- ([^ ]+)\)', s)
    if not m:
        return F(s), F(s)
    centre, radius = map(F, m.groups())
    require(radius >= 0)
    return centre-radius, centre+radius


def cube(expr, shadowed):
    """Direct rational arguments only. No implicit chain factor."""
    require('cbrt' not in shadowed)
    if expr[:2] == ('call', 'cbrt'):
        require(len(expr[2]) == 1)
        return ['cube', 'value', token(rational(expr[2][0]))]
    require(expr[:2] == ('call', 'deriv') and 'deriv' not in shadowed and len(expr[2]) == 3)
    body, var, point = expr[2]
    blocked = {'i', 'pi', 'e', 'inf', 'true', 'false', 'deriv', 'cbrt'}
    require(var[0] == 'name' and var[1] not in shadowed | blocked)
    require(body == ('call', 'cbrt', [var]) and rational(point))
    return ['cube', 'deriv', token(rational(point))]


def query(expr, answer):
    kind = 'bound' if ' (+/- ' in answer else 'exact'
    if expr[:2] == ('call', 'floor'):
        require(len(expr[2]) == 1)
        kind, expr = 'floor', expr[2][0]
    fields = set()
    has_series = False
    budget = 400

    def translate(e):
        nonlocal has_series, budget
        budget -= 1
        require(budget >= 0)
        if e[0] == 'num':
            return token(F(e[1]))
        if e[0] == 'neg':
            return ['-', 0, translate(e[1])]
        if e[0] == 'bin':
            if e[1] == '^':
                n = rational(e[3])
                require(n.denominator == 1 and 1 <= n <= 32)
                term = translate(e[2])
                for _ in range(1, int(n)):
                    term = ['*', term, translate(e[2])]
                return term
            require(e[1] in ('+', '-', '*', '/'))
            return [e[1], translate(e[2]), translate(e[3])]
        if e == ('name', 'pi'):
            has_series = True
            return ['pi']
        require(e[0] == 'call' and len(e[2]) == 1)
        name, x = e[1], rational(e[2][0])
        if name == 'sqrt':
            require(x >= 0)
            d = x.numerator*x.denominator
            fields.add(d if isqrt(d)**2 != d else None)
        else:
            require(name in ('sin', 'cos', 'ln', 'atan', 'exp'))
            has_series = True
        return [name, token(x)]

    term = translate(expr)
    if fields:
        require(not has_series)
        fields.discard(None)
        require(len(fields) <= 1)
        d = next(iter(fields), 2)

        def lift(t):
            if not isinstance(t, list):
                return ['Q', d, t, 0]
            return [t[0], *map(lift, t[1:])]

        term = lift(term)
    return [kind, term]


def expected(kind, answer):
    if kind == 'bound':
        return list(map(token, printed(answer)))
    v = F(answer)
    require(kind == 'exact' or (kind == 'floor' and v.denominator == 1))
    return token(v)
