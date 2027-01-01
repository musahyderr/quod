"""Expand real scalar and vector equalities into affine rows, constant first."""
from fractions import Fraction as F
from .k1bind import polynomial, require, token


def query(q, shared):
    require(not (q.lets or q.defs) and len(q.finds) == 1 and 2 <= len(q.vars) <= 8)
    target, mode, expr = q.finds[0]
    require(mode == 'value' and q.answer == ('name', target) and q.givens)
    names = [v for v, _ in q.vars]
    symbols = set(names) | {target}
    require(len(symbols) == len(names)+1 and all(d == 'R' for _, d in q.vars))
    require(symbols.isdisjoint({'pi', 'e', 'i', 'inf', 'true', 'false', 'R'}))
    require(shared is None or symbols.isdisjoint(set(shared.lets) | set(shared.defs)))

    def affine(e):
        row = [F(0)]*(len(names)+1)
        for powers, c in polynomial(e, names).items():
            require(sum(powers) <= 1)
            row[1+powers.index(1) if 1 in powers else 0] = c
        return list(map(token, row))

    def entries(e):
        if e[0] == 'list':
            # A scalar is represented by one row. Do not collapse singleton vectors.
            require(2 <= len(e[1]) <= 32)
            return e[1]
        if e[0] == 'bin' and e[1] == '*' and e[3][0] == 'list':
            return [('bin', '*', e[2], t) for t in entries(e[3])]
        if e[0] == 'bin' and e[1] in ('+', '-'):
            a, b = entries(e[2]), entries(e[3])
            require(len(a) == len(b))
            return [('bin', e[1], x, y) for x, y in zip(a, b)]
        return [e]

    rows = []
    for g in q.givens:
        require(g[0] == 'cmp' and g[1] in (['='], ['==']) and len(g[2]) == 2)
        a, b = map(entries, g[2])
        require(len(a) == len(b) and len(rows)+len(a) <= 32)
        rows.extend(affine(('bin', '-', x, y)) for x, y in zip(a, b))
    return ['linear', affine(expr), rows]
