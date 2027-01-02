"""Comparisons of an extreme value with the number that it is equal to.

The search knows an extreme value m as an enclosure, and no enclosure shows that m = 1/e or m >= 3 when the two sides are
equal. Here the equality itself is proved (Solver.equals): the bound minus the function is never negative, and it is 0 at an
exact point that the conditions allow. Without that proof the comparison stays undecided."""
from . import symdiff

TRUE_IF_EQUAL = {'=': True, '<=': True, '>=': True, '<': False, '>': False, '!=': False}


def closed(e):
    """A number written without unknowns?"""
    if isinstance(e, list):
        return all(map(closed, e))
    if not isinstance(e, tuple):
        return True
    if e[0] == 'name':
        return e[1] in ('pi', 'e')
    return e[0] in ('num', 'neg', 'bin', 'call') and all(closed(q) for q in e[1:])


FLIP = {'<': '>', '>': '<', '<=': '>=', '>=': '<=', '=': '=', '!=': '!='}
# m <op> c once an exact feasible point proves max >= c (sign 1) or min <= c (sign -1); other cases stay open
BY_WITNESS = {1: {'<': False, '>=': True}, -1: {'>': False, '<=': True}}


def settled(e, equals, defs, lets, reaches=None):
    """e with its comparisons `m <op> c` replaced by true or false where m = c is proved. equals: {m: c -> bool}.
    reaches: {m: (sign, c -> bool)}, where the test proves max >= c (sign 1) or min <= c (sign -1) by a point."""
    reaches = reaches or {}

    def go(e, hidden=frozenset()):
        if isinstance(e, list):
            return [go(q, hidden) for q in e]
        if not isinstance(e, tuple) or e[0] == 'comp':  # a comprehension may use the name for something else
            return e
        if e[0] == 'call' and isinstance(e[1], str) and isinstance(e[2], list):
            # integral(..., m, ...) and the like bind their own m: the outer m says nothing about it.
            hidden = hidden | {e[2][k][1] for k in symdiff._binder_positions(e, defs)}
        if e[0] == 'cmp' and len(e[1]) == 1 and e[1][0] in TRUE_IF_EQUAL:
            for m, c in (e[2], e[2][::-1]):
                if m[0] == 'name' and m[1] in equals and m[1] not in lets and m[1] not in hidden and closed(c) and equals[m[1]](c):
                    return ('const', TRUE_IF_EQUAL[e[1][0]])
            for flip, (m, c) in ((False, e[2]), (True, e[2][::-1])):
                op = FLIP[e[1][0]] if flip else e[1][0]
                if m[0] == 'name' and m[1] in reaches and m[1] not in lets and m[1] not in hidden and closed(c):
                    sign, test = reaches[m[1]]
                    if op in BY_WITNESS[sign] and test(c):
                        return ('const', BY_WITNESS[sign][op])
        return tuple(go(q, hidden) for q in e)
    try:
        return go(symdiff.inline(e, defs, lets))
    except symdiff.NotDifferentiable:
        return e
