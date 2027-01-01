"""Translate the image of one rational interval under floor into integer cells."""
from .k1bind import rational, require, token
from .parse import parse_expr


def query(q, shared):
    require(len(q.vars) == len(q.finds) == 1 and not (q.lets or q.defs))
    (var, domain), = q.vars
    (target, mode, body), = q.finds
    names = {var, target}
    require(len(names) == 2 and names.isdisjoint({'pi', 'i', 'e', 'inf', 'true', 'false', 'floor'}))
    require(shared is None or (names | {'floor'}).isdisjoint(set(shared.lets) | set(shared.defs)))
    require(q.answer == ('name', target))
    x = ('name', var)
    require(domain[0] in '[(' and domain[-1] in '])' and domain.count(',') == 1)
    lo, hi = [rational(parse_expr(t.strip())) for t in domain[1:-1].split(',')]
    if mode == 'sup':
        require(not q.givens and lo < hi and 'frac' not in names)
        require(shared is None or ('frac' not in shared.lets and 'frac' not in shared.defs))
        require(body in (('call', 'frac', [x]), ('bin', '-', x, ('call', 'floor', [x]))))
        # On the first cell x-floor(lo) increases toward one. If that cell
        # ends inside the domain, every later cell has the same upper bound.
        cell = lo//1
        guards = [['>=' if domain[0] == '[' else '>', [token(-lo), 1]],
                  ['<=' if domain[-1] == ']' else '<', [token(-hi), 1]],
                  ['<', [-cell-1, 1]]]
        return ['extremum', 'sup', [-cell, 1], [1], guards]
    require(mode in ('min', 'max') and body == ('call', 'floor', [x]))
    upper = '<' if domain[-1] == ')' else '<='
    for g in q.givens:
        require(g[0] == 'cmp' and g[1] in (['<'], ['<=']) and len(g[2]) == 2 and g[2][0] == x)
        h = rational(g[2][1])
        if h < hi or (h == hi and g[1] == ['<']):
            hi, upper = h, g[1][0]
    require(lo < hi and hi-lo <= 10000)
    # [j,j+1) meets a nondegenerate interval iff j+1 > lo and j meets
    # the upper bound. The left endpoint may be open or closed.
    j = ['var', 0]
    guard = ['and', ['cmp', ['>'], [['+', j, 1], token(lo)]],
             ['cmp', [upper], [j, token(hi)]]]
    cells = ['range', lo//1, hi//1]
    return ['finite', ['fold', 'find_' + mode, [cells], guard, j]]
