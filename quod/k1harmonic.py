"""Bind sine terms at two commensurate frequencies on the entire line."""
from fractions import Fraction as F
from .k1bind import polynomial, rational, require, token


def query(q, shared):
    require(len(q.vars) == len(q.finds) == 1 and not (q.givens or q.lets or q.defs))
    (x, domain), = q.vars
    (target, mode, body), = q.finds
    require(domain == 'R' and mode in ('max', 'min') and q.answer == ('name', target))
    names = {'sin', 'e', 'i', 'inf', 'pi', 'true', 'false', 'R'}
    require(x != target and names.isdisjoint({x, target}))
    require(shared is None or (names | {x, target}).isdisjoint(set(shared.lets) | set(shared.defs)))
    waves = {}

    def read(t, c):
        if t[0] == 'bin' and t[1] in ('+', '-'):
            read(t[2], c)
            read(t[3], c if t[1] == '+' else -c)
        elif t[:2] == ('bin', '*') and t[3][:2] == ('call', 'sin'):
            read(t[3], c*rational(t[2]))
        elif t[:2] == ('call', 'sin'):
            require(len(t[2]) == 1)
            p = polynomial(t[2][0], [x])
            require(set(p) == {(1,)} and p[(1,)] > 0)
            k = p[(1,)]
            waves[k] = waves.get(k, F(0)) + c
        else:
            require(not any(polynomial(t, [x]).values()))

    read(body, F(1))
    require(len(waves) == 2)
    a, b = sorted(waves)
    require(2*a == b and waves[a] and waves[b])
    return ['harmonic', mode, token(waves[a]), token(waves[b])]
