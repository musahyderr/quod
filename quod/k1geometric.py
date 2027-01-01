"""Source compiler for rational polynomial times nonzero rational powers.
Keep different infinite sums separate even when their outer signs differ.
"""
from fractions import Fraction as F
from .k1bind import Unsupported, _answer_expr, polynomial, rational, require, token


def query(q, shared):
    require(not (q.finds or q.vars or q.givens or q.defs))
    blocked = set(q.lets)
    if shared is not None:
        blocked.update(shared.defs)
        blocked.update(shared.lets)
    require(blocked.isdisjoint({'suminf', 'series'}))
    expr = _answer_expr(q)

    def terms(e, k):
        if e == k:
            return [(1, 1, 1)]
        if e[0] == 'neg':
            return [(r, j, -a) for r, j, a in terms(e[1], k)]
        if e[:2] == ('bin', '^'):
            if e[3] == k:
                r = rational(e[2])
                require(r != 0)
                return [(r, 0, 1)]
            if e[2] == k:
                n = rational(e[3])
                require(n.denominator == 1 and 1 <= n <= 16)
                return [(1, int(n), 1)]
        if e[0] != 'bin' or e[1] == '^':
            return [(1, 0, rational(e))]
        left, right = terms(e[2], k), terms(e[3], k)
        op = e[1]
        require(len(left)+len(right) <= 64)
        if op in ('+', '-'):
            return left + [(r, j, c if op == '+' else -c) for r, j, c in right]
        if op == '/':
            require(len(right) == 1)
            r, j, c = right[0]
            require(j == 0 and c and r)
            right = [(F(1, r), 0, F(1, c))]
        require(op in ('*', '/') and len(left)*len(right) <= 64)
        return [(r*s, i+j, a*b) for r, i, a in left for s, j, b in right]

    def blocks(e, scale):
        if e[0] == 'bin' and e[1] in ('+', '-'):
            return blocks(e[2], scale) + blocks(e[3], scale if e[1] == '+' else -scale)
        if e[:2] == ('bin', '/'):
            d = rational(e[3])
            require(d)
            return blocks(e[2], scale/d)
        require(e[0] == 'call' and e[1] in ('suminf', 'series') and len(e[2]) == 3)
        body, k, start = e[2]
        require(k[0] == 'name' and k[1] not in blocked | {'i', 'e', 'pi', 'inf', 'true', 'false'})
        m = rational(start)
        require(m.denominator == 1 and 0 <= m <= 1024)
        if body[:2] == ('bin', '/') and body[2][:2] == ('bin', '/'):
            # Cancel L(k)/L(k) only if its one possible zero misses every
            # integer in the infinite tail, including the starting term.
            _, _, a, b = body[2]
            if a == b and body[3][:2] == ('bin', '^') and body[3][3] == k:
                try:
                    p = polynomial(a, [k[1]])
                except Unsupported:
                    p = {}  # Keep the original translator for exponential factors.
                if set(p) <= {(1,), (0,)} and p.get((1,)):
                    root = -p.get((0,), F(0))/p[(1,)]
                    require(root < m or root.denominator != 1)
                    body = ('bin', '/', ('num', F(1)), body[3])
        return [[int(m), token(scale), [[token(r), j, token(c)] for r, j, c in terms(body, k)]]]

    return ['geometric', blocks(expr, F(1))]
