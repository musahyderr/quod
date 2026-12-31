"""Translate direct finite questions to K1 terms. No solver rows or enumerated lists."""
from fractions import Fraction as F

from .k1bind import require, token
from .parse import parse_expr

SOURCES = {'divisors', 'permutations', 'subsets', 'tuples'}
FUNCTIONS = SOURCES | {'adjacent', 'together', 'pos', 'len', 'abs', 'mod', 'C'}
FOLDS = {'count', 'sum', 'prod', 'max', 'min', 'any', 'all'}
RESERVED = {'true', 'false', 'pi', 'inf', 'e'}


def query(q, shared):
    blocked = (set(shared.lets) | set(shared.defs)) if shared is not None else set()
    blocked.update(q.lets)
    used = False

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
        expr = q.answer
        if q.lets:
            require(len(q.lets) == 1 and expr == ('name', next(iter(q.lets))))
            expr = q.lets[expr[1]]
        result = term(expr, [])
    require(used)
    return ['finite', result]


def expected(answer):
    if answer in ('true', 'false'):
        return answer.upper()
    if answer.startswith('[') and answer.endswith(']'):
        return [token(F(x)) for x in answer[1:-1].split(', ')] if answer != '[]' else []
    return token(F(answer))
