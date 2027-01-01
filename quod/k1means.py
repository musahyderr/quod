"""Recognize a symmetric sum/product problem with no extra constraints."""
from .k1bind import polynomial, rational, require, token
from .parse import parse_expr


def query(q, shared):
    n = len(q.vars)
    require(2 <= n <= 8 and len(q.finds) == len(q.givens) == 1 and not (q.lets or q.defs))
    (target, mode, objective), = q.finds
    require(mode in ('max', 'sup', 'min') and q.answer == ('name', target))
    names = [x for x, _ in q.vars]
    symbols = set(names) | {target}
    require(len(symbols) == n+1 and symbols.isdisjoint({'i', 'e', 'inf', 'pi', 'true', 'false'}))
    require(shared is None or (symbols | {'inf'}).isdisjoint(set(shared.lets) | set(shared.defs)))
    box = []
    for _, domain in q.vars:
        require(domain[0] in '[(' and domain[-1] in '])' and domain.count(',') == 1)
        a, b = [parse_expr(s.strip()) for s in domain[1:-1].split(',')]
        lo = rational(a)
        require(lo >= 0)
        hi = 'inf' if b == ('name', 'inf') and domain[-1] == ')' else token(rational(b))
        box.append([token(lo), hi])

    total = {tuple(int(i == j) for i in range(n)): 1 for j in range(n)}

    g = q.givens[0]
    require(g[0] == 'cmp' and len(g[1]) == 1 and len(g[2]) == 2)
    op = '=' if g[1][0] == '==' else g[1][0]
    c = rational(g[2][1])
    require(c > 0)
    source = polynomial(g[2][0], names)
    goal = polynomial(objective, names)
    product = {(1,)*n: 1}
    if mode == 'min':
        require(n == 2 and op == '=' and source == product and goal == total)
    else:
        require(op in ('=', '<=', '<') and (op != '<' or mode == 'sup'))
        require(source == total and goal == product)
    return ['means', mode, op, token(c), box]
