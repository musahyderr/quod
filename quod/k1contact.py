"""Prove only an attained reference height by preserving the sign of f-height."""
from copy import copy
from fractions import Fraction as F

from . import k1extrema
from .k1bind import polynomial, rational, require, token
from .parse import parse_expr


def query(q, shared):
    require(len(q.vars) == len(q.finds) == 1 and not (q.lets or q.defs))
    (x, domain), = q.vars
    (target, mode, e), = q.finds
    require(mode in ('min', 'max') and q.answer == ('name', target))
    names = {'exp', 'ln', 'abs', 'sqrt', 'true', 'false', 'pi', 'e', 'inf', 'i'}
    require(names.isdisjoint({x, target}))
    require(shared is None or names.isdisjoint(set(shared.lets) | set(shared.defs)))
    height = F(0)
    if e[:2] == ('bin', '-'):
        require(e[3][:2] == ('bin', '*'))
        height, e = rational(e[2]), ('neg', e[3])
    used = False

    def surrogate(t):
        nonlocal used
        if t[0] == 'neg':
            return ('neg', surrogate(t[1]))
        if t[:2] == ('bin', '*'):
            return ('bin', '*', surrogate(t[2]), surrogate(t[3]))
        if t[0] != 'call':
            polynomial(t, [x])
            return t
        require(len(t[2]) == 1)
        arg = t[2][0]
        polynomial(arg, [x])
        used = True
        if t[1] == 'exp':  # always positive, including at zeros of the other factors
            return ('num', F(1))
        if t[1] == 'abs':
            return ('bin', '^', arg, ('num', F(2)))
        require(t[1] in ('sqrt', 'ln') and arg == ('name', x))
        require(domain[0] in '[(' and domain.count(',') == 1)
        lo = rational(parse_expr(domain[1:].split(',')[0].strip()))
        require(lo > 0 or lo == 0 and (t[1] == 'sqrt' or domain[0] == '('))
        return arg if t[1] == 'sqrt' else ('bin', '-', arg, ('num', F(1)))

    sub = copy(q)
    sub.finds = [(target, mode, surrogate(e))]
    require(used)
    return ['contact', token(height), k1extrema.query(sub, shared)]
