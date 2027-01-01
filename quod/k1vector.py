"""Bind every scalar of a literal, flat answer list in source order."""
from copy import copy

from . import k1roots, k1scalar
from .k1bind import require


def parts(answer, n):
    require(2 <= n <= 8 and answer.startswith('[') and answer.endswith(']'))
    fields = answer[1:-1].split(', ')
    require(len(fields) == n and all(x and '[' not in x and ']' not in x for x in fields))
    return fields


def query(q, shared, shadowed, answer):
    require(q.answer[0] == 'list' and not (q.vars or q.finds or q.givens or q.lets or q.defs))

    def item(e, text):
        if e[:2] == ('call', 'cbrt'):
            return k1scalar.cube(e, shadowed)
        if e[0] == 'call' and e[1] in ('countroots', 'countroots_mult'):
            return k1roots.query(e[1], e[2], shadowed)
        if e[0] == 'call' and e[1] in ('series', 'suminf', 'integral', 'deriv'):
            from . import k1geometric, k1integral, k1jets
            sub = copy(q)
            sub.answer = e
            checker = {'integral': k1integral, 'deriv': k1jets}.get(e[1], k1geometric)
            return checker.query(sub, shared)
        return k1scalar.query(e, text)

    xs = q.answer[1]
    return ['vector', [item(e, s) for e, s in zip(xs, parts(answer, len(xs)), strict=True)]]
