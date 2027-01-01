"""A polynomial of degree at most d vanishing at d+1 distinct points is zero."""
from fractions import Fraction as F
from .k1bind import polynomial, rational, require, token


MAX_DEGREE = 32


def query(q, shared):
    require(not (q.vars or q.givens or q.lets or q.defs or q.finds))
    e = q.answer
    indicator = e[:2] == ('call', 'cases')
    if indicator:
        require(len(e[2]) == 3 and e[2][1:] == [('num', F(1)), ('num', F(0))])
        e = e[2][0]
    require(e[:2] == ('call', 'identity'))
    args = e[2]
    if len(args) == 2:
        cmp, x = args
        require(cmp[0] == 'cmp' and cmp[1] in (['='], ['==']) and len(cmp[2]) == 2)
        left, right = cmp[2]
    else:
        require(len(args) in (3, 5))
        left, right, x = args[:3]
    require(x[0] == 'name' and x[1] not in ('e', 'i', 'pi', 'inf', 'true', 'false', 'identity', 'cases'))
    require(shared is None or {x[1], 'identity', 'cases'}.isdisjoint(set(shared.lets) | set(shared.defs)))

    lo, hi = F(0), F(1)
    if len(args) == 5:
        lo, hi = map(rational, args[3:])
        require(lo < hi)
    step = token((hi-lo)/(MAX_DEGREE+2))
    point = ['+', token(lo), ['*', step, ['var', 1 if indicator else 0]]]

    def term(t):
        if t == x:
            return point, 1
        if t[0] == 'num':
            return token(t[1]), 0
        if t[0] == 'neg':
            a, d = term(t[1])
            return ['neg', a], d
        require(t[0] == 'bin')
        op = t[1]
        a, d = term(t[2])
        if op == '^':
            n = rational(t[3])
            require(n.denominator == 1 and 1 <= n <= MAX_DEGREE)
            return ['^', a, int(n)], d*int(n)
        if op == '/':
            c = rational(t[3])
            require(c)
            return ['/', a, token(c)], d
        require(op in ('+', '-', '*'))
        b, k = term(t[3])
        return [op, a, b], d+k if op == '*' else max(d, k)

    if left[:2] == ('call', 'abs'):
        require(len(args) != 5 and x[1] != 'abs')
        require(shared is None or ('abs' not in shared.defs and 'abs' not in shared.lets))
        point = ['var', 1 if indicator else 0]
        knots = set()

        def affine(t):
            absolute = t[:2] == ('call', 'abs')
            if absolute:
                require(len(t[2]) == 1)
                t = t[2][0]
            p = polynomial(t, [x[1]])
            require(set(p) <= {(0,), (1,)})
            if absolute and p.get((1,)):
                knots.add(-p.get((0,), F(0))/p[(1,)])
            expr, _ = term(t)
            return ['abs', expr] if absolute else expr

        a, b = affine(left), affine(right)
        # Two points determine each affine piece. Adjacent pieces
        # share their endpoint by continuity, including both rays.
        cuts = sorted(knots or {F(0)})
        points = ['list', *map(token, [cuts[0]-1, *cuts, cuts[-1]+1])]
    else:
        a, m = term(left)
        b, n = term(right)
        d = max(m, n)
        require(d <= MAX_DEGREE)
        points = ['range', 1, d+1]
    test = ['fold', 'all', [points], ['true'], ['cmp', ['='], [a, b]]]
    if indicator:
        # Count the truth value exactly once. The outer dummy occupies slot zero.
        test = ['fold', 'count', [['list', 0]], ['true'], test]
    return ['finite', test]
