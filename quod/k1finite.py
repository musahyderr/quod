"""Translate direct finite questions to K1 terms. No solver rows or enumerated lists."""
from fractions import Fraction as F

from .k1bind import _answer_expr, rational, require, token
from .parse import parse_expr

SOURCES = {'divisors', 'permutations', 'subsets', 'tuples'}
FUNCTIONS = SOURCES | {'adjacent', 'together', 'pos', 'len', 'abs', 'mod', 'C'}
FOLDS = {'count', 'sum', 'prod', 'max', 'min', 'any', 'all'}
RESERVED = {'true', 'false', 'pi', 'inf', 'e'}


def query(q, shared):
    blocked = (set(shared.lets) | set(shared.defs)) if shared is not None else set()
    blocked.update(q.lets)
    used = False
    lists = set()

    def term(e, scope):
        nonlocal used
        tag = e[0]
        if tag == 'num':
            return token(F(e[1]))
        if tag == 'name':
            name = e[1]
            if name in ('true', 'false'):
                require(name not in blocked)
                return [name]
            require(name in scope)
            return ['var', scope.index(name)]
        if tag in ('not', 'neg', 'and', 'or', 'range', 'index'):
            return [tag, *(term(x, scope) for x in e[1:])]
        if tag == 'list':
            return ['list', *(term(x, scope) for x in e[1])]
        if tag == 'cmp':
            ops = ['=' if op == '==' else op for op in e[1]]
            if ops == ['>='] and e[2][0][:2] == ('bin', '+') and e[2][0][3] == ('name', 'pi'):
                # A nonnegative root plus pi is positive wherever defined.
                # Use sqrt(1/u) for 1/sqrt(u) to keep the pole at zero.
                require({'sqrt', 'pi'}.isdisjoint(blocked | set(scope)) and rational(e[2][1]) == 0)
                left = e[2][0][2]
                inverse = left[:2] == ('bin', '/')
                if inverse:
                    require(rational(left[2]) > 0)
                    left = left[3]
                require(left[:2] == ('call', 'sqrt') and len(left[2]) == 1)
                u = term(left[2][0], scope)
                return ['rootcmp', '>=', ['/', 1, u] if inverse else u, 0]
            if len(ops) == 1 and e[2][0][:2] == ('call', 'log'):
                require('log' not in blocked and 'log' not in scope)
                args = e[2][0][2]
                require(len(args) == 2)
                base = token(rational(args[1]))
                cut = rational(e[2][1])
                require(cut.denominator == 1 and abs(cut) <= 8)
                return ['logcmp', ops[0], term(args[0], scope), base, int(cut)]
            if len(ops) == 1 and any(x[:2] == ('call', 'sqrt') for x in e[2]):
                require('sqrt' not in blocked)
                op, (a, b) = ops[0], e[2]
                if b[:2] == ('call', 'sqrt'):
                    a, b = b, a
                    op = {'>': '<', '<': '>', '>=': '<=', '<=': '>=', '=': '=', '!=': '!='}[op]
                require(len(a[2]) == 1)
                return ['rootcmp', op, term(a[2][0], scope), term(b, scope)]
            return ['cmp', ops, [term(x, scope) for x in e[2]]]
        if tag == 'bin':
            require(e[1] in ('+', '-', '*', '/', '^'))
            return [e[1], term(e[2], scope), term(e[3], scope)]
        if tag == 'call':
            name, args = e[1:]
            require(name not in blocked)
            if name in ('floor', 'ceil') and len(args) == 1 and args[0][:2] == ('call', 'sqrt'):
                require('sqrt' not in blocked and len(args[0][2]) == 1)
                return [name + 'sqrt', term(args[0][2][0], scope)]
            if name in ('floor', 'frac') and not scope and len(args) == 1 and q.answer[0] == 'list':
                # Euclidean remainder with a positive denominator, even for negatives.
                x = rational(args[0])
                n, d = x.numerator, x.denominator
                rem = ['mod', n, d]
                used = True
                return ['/', rem if name == 'frac' else ['-', n, rem], d]
            if name == 'variance' and not scope and len(args) == 1:
                source = args[0]
                require(source[0] == 'list' and 1 <= len(source[1]) <= 256)
                values = ['list', *(token(rational(v)) for v in source[1])]
                used = True

                def moment(k):
                    total = ['fold', 'sum', [values], ['true'], ['^', ['var', 0], k]]
                    return ['/', total, ['len', values]]

                return ['-', moment(2), ['^', moment(1), 2]]
            if name in ('sum', 'prod') and not scope and len(args) == 1:
                source = args[0]
                if source[0] == 'name':
                    key = source[1]
                    require(key in q.lets and key not in RESERVED | {'i', 'sum', 'prod'})
                    require(shared is None or (key not in shared.defs and key not in shared.lets))
                    lists.add(key)
                    source = q.lets[key]
                require(source[0] == 'list' and 1 <= len(source[1]) <= 256)
                values = ['list', *(token(rational(v)) for v in source[1])]
                used = True
                return ['fold', name, [values], ['true'], ['var', 0]]
            if name == 'det':
                require(len(args) == 1 and args[0][0] == 'list')
                rows = args[0][1]
                require(len(rows) == 2 and all(t[0] == 'list' and len(t[1]) == 2 for t in rows))
                (a, b), (c, d) = [[term(v, scope) for v in t[1]] for t in rows]
                return ['-', ['*', a, d], ['*', b, c]]
            require(name in FUNCTIONS)
            if name in SOURCES or name in ('adjacent', 'together', 'pos'):
                used = True
            return [name, *(term(x, scope) for x in args)]
        require(tag == 'comp' and e[1] in FOLDS)
        return fold(e[1], e[3], [e[4]] if e[4] is not None else [], e[2], scope)

    def fold(kind, generators, tests, body, scope):
        nonlocal used
        used = True
        sources = []
        for name, expr in generators:
            require(isinstance(name, str) and name not in scope and name not in blocked | RESERVED)
            sources.append(term(expr, scope))
            scope = scope + [name]
        guard = ['true']
        for test in tests:
            guard = ['and', guard, term(test, scope)]
        return ['fold', kind, sources, guard, term(body, scope)]

    if q.finds:
        require(len(q.finds) == 1 and q.vars and not q.lets)
        name, kind, body = q.finds[0]
        require(q.answer == ('name', name) and name not in blocked and body is not None)
        require(kind in ('count', 'solutions', 'value', 'min', 'max', 'forall', 'exists'))
        generators = [(v, parse_expr(spec)) for v, spec in q.vars]
        require(all(expr[0] == 'range' and name != v for v, expr in generators))
        if kind == 'count':
            require(body[0] == 'name' and body[1] in dict(q.vars))
        result = fold('find_' + kind, generators, q.givens, body, [])
    else:
        require(not (q.vars or q.givens))
        if q.lets and q.answer != ('name', next(iter(q.lets))):
            require(len(q.lets) == 1)
            result = term(q.answer, [])
            require(lists == set(q.lets))
        else:
            result = term(_answer_expr(q), [])
    require(used)
    return ['finite', result]


def expected(answer):
    if answer in ('true', 'false'):
        return answer.upper()
    if answer.startswith('[') and answer.endswith(']'):
        return [token(F(x)) for x in answer[1:-1].split(', ')] if answer != '[]' else []
    return token(F(answer))
