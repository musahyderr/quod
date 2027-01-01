"""Trusted translation of a narrow subset of parsed questions into K1 queries.

The exporter, solver bounds, proposed query and proof are NOT inputs to this
translation. Unsupported syntax cannot authorize a mark on a subexpression.
"""
from fractions import Fraction as F
from .parse import parse_expr


class Unsupported(Exception):
    pass


def require(ok):
    if not ok:
        raise Unsupported()


def _answer_expr(q):
    """Accept a direct answer or the single binding named by the answer."""
    expr = q.answer
    if q.lets:
        require(len(q.lets) == 1 and expr == ('name', next(iter(q.lets))))
        expr = q.lets[expr[1]]
    return expr


def token(x):
    return x.numerator if x.denominator == 1 else str(x)


def polynomial(expr, names):
    """Expand a rational polynomial by exponent tuple, independently of k1export."""
    budget = 16000
    zero = (0,) * len(names)

    def combine(p, q, op):
        nonlocal budget
        if op == '/':
            require(set(q) == {zero} and q[zero])
            return {e: c/q[zero] for e, c in p.items()}
        out = {}
        if op == '*':
            budget -= len(p) * len(q)
            require(budget >= 0)
            for u, a in p.items():
                for v, b in q.items():
                    e = tuple(i+j for i, j in zip(u, v))
                    out[e] = out.get(e, 0) + a*b
        else:
            require(op in ('+', '-'))
            out.update(p)
            for e, c in q.items():
                out[e] = out.get(e, 0) + (c if op == '+' else -c)
        require(len(out) <= 2000 and all(max(c.numerator.bit_length(), c.denominator.bit_length()) <= 4096
                                         for c in out.values()))
        return {e: c for e, c in out.items() if c}

    def read(e):
        nonlocal budget
        budget -= 1
        require(budget >= 0)
        if e[0] == 'num':
            return {zero: F(e[1])}
        if e[0] == 'name' and e[1] in names:
            return {tuple(int(n == e[1]) for n in names): F(1)}
        if e[0] == 'neg':
            return {k: -v for k, v in read(e[1]).items()}
        require(e[0] == 'bin')
        p = read(e[2])
        if e[1] != '^':
            return combine(p, read(e[3]), e[1])
        require(e[3][0] == 'num')
        n = F(e[3][1])
        require(n.denominator == 1 and 1 <= n <= 64)
        result = {zero: F(1)}
        for _ in range(int(n)):
            result = combine(result, p, '*')
        return result

    return read(expr)


def rational(expr):
    return polynomial(expr, ()).get((), F(0))


def claim(q):
    require(len(q.finds) == 1 and 0 < len(q.vars) <= 12)
    target, kind, cond = q.finds[0]
    require(kind in ('forall', 'exists') and q.answer == ('name', target))
    names = [name for name, _ in q.vars]
    require(len(set(names)) == len(names))
    box = []
    for _, spec in q.vars:
        require(spec.startswith('[') and spec.endswith(']') and spec.count(',') == 1)
        lo, hi = [rational(parse_expr(s.strip())) for s in spec[1:-1].split(',')]
        require(lo <= hi)
        box.append([token(lo), token(hi)])

    def atom(test):
        require(test[0] == 'cmp' and len(test[1]) == 1 and len(test[2]) == 2)
        op = test[1][0]
        require(op in ('<', '<=', '>', '>=', '=', '==', '!='))
        p = polynomial(('bin', '-', *test[2]), names)
        terms = [[token(c), list(k)] for k, c in sorted(p.items()) if c]
        return [terms or [[0, [0]*len(names)]], '=' if op == '==' else op]

    mode = 'all' if kind == 'forall' else 'some'
    if q.givens:
        return ['claim_given', mode, box, [atom(g) for g in q.givens], *atom(cond)]
    return ['claim', mode, box, *atom(cond)]


def approved(q, shared, answer):
    # A strategy or plan can replace the parsed answer on a copy of q.
    # Only the literal source question can authorize its own result.
    from .program import Question, question_line
    from .k1status import source_ok
    require(q.lines and not (q.readings or q.options is not None or q.pick is not None
            or q.expects or q.checks or q.derived or q.odes or q.defects))
    require(source_ok(q, shared))
    # Preamble definitions can be unrelated, but never ignore constraints
    # or assumptions parsed into the shared block outside the question.
    if shared is not None:
        require(not (shared.vars or shared.givens or shared.finds or shared.odes or shared.derived
                or shared.integer or shared.expects or shared.checks or shared.answer is not None
                or shared.options is not None or shared.pick is not None or shared.defects))
    original = Question(q.qid, q.line)
    for label, line in q.lines:
        require(label is None)
        question_line(original, line)
    for attr in ('answer', 'finds', 'vars', 'givens', 'integer', 'options', 'pick', 'expects', 'checks',
                 'defs', 'lets', 'odes', 'derived', 'defects', 'windows'):
        require(getattr(original, attr) == getattr(q, attr))
    if q.integer:
        # Prove the exact integer without relying on the rounding promise.
        require(q.finds or (q.answer and q.answer[:2] == ('comp', 'sum') and q.answer[4] is not None))
        from . import k1extrema, k1finite
        require(not (q.defs or q.lets))
        require(shared is None or (set(shared.lets) | set(shared.defs)).isdisjoint(dict(q.vars)))
        if q.finds and any('..' not in spec for _, spec in q.vars):
            require(all('..' not in spec for _, spec in q.vars))
            sub = k1extrema.query(q, shared)
        else:
            sub = k1finite.query(q, shared)
        return ['integer', sub]
    if not q.finds and any('integral' in line for _, line in q.lines):
        from . import k1integral
        try:
            return k1integral.query(q, shared)
        except Unsupported:
            if q.answer and q.answer[:2] == ('call', 'integral'):
                return k1integral.sine(q, shared)
            if q.answer and q.answer[:2] == ('call', 'deriv'):
                from . import k1ftc
                try:
                    return k1ftc.query(q, shared)
                except Unsupported:
                    pass
    if q.defs:
        from . import k1jets
        return k1jets.query(q, shared)
    if not q.finds and any('deriv' in line for _, line in q.lines):
        from . import k1jets
        try:
            return k1jets.query(q, shared)
        except Unsupported:
            pass
    if not q.finds and any('suminf' in line or 'series' in line for _, line in q.lines):
        from . import k1geometric
        try:
            return k1geometric.query(q, shared)
        except Unsupported:
            if q.answer and q.answer[0] == 'call' and q.answer[1] in ('suminf', 'series'):
                from . import k1analytic
                return k1analytic.direct(q, shared)
    if not q.finds and q.answer and (q.answer[0] == 'cmp' or q.answer[:2] == ('bin', '^')
            or (q.answer[0] == 'call' and q.answer[1] in ('norm', 'dist', 'dot', 'det', 'im'))):
        from . import k1hermitian
        try:
            return k1hermitian.query(q, shared, answer)
        except Unsupported:
            pass
    if not q.finds and q.answer and q.answer[0] == 'call' and q.answer[1] in ('identity', 'cases'):
        from . import k1identity
        return k1identity.query(q, shared)
    from . import k1finite
    if (q.lets and not q.finds) or (q.finds and q.vars and all('..' in spec for _, spec in q.vars)):
        return k1finite.query(q, shared)
    if q.finds:
        if shared is not None:
            require(not (set(shared.lets) | set(shared.defs)) & {n for n, _ in q.vars})
        if len(q.finds) == 1 and q.finds[0][1] in ('max', 'min', 'inf', 'sup', 'value'):
            if q.answer and q.answer[0] in ('cmp', 'list'):
                from . import k1comparison
                return k1comparison.query(q, shared)
            if len(q.vars) == 2 and any('..' in spec for _, spec in q.vars):
                from . import k1split
                return k1split.mixed(q, shared)
            body = q.finds[0][2]
            if (body[:2] == ('call', 'cases') or
                    (body[:2] == ('bin', '-') and body[2][:2] == ('call', 'sgn'))):
                from . import k1split
                return k1split.query(q, shared)
            if (body[:2] in (('call', 'floor'), ('call', 'frac')) or
                    (body[:2] == ('bin', '-') and body[3][:2] == ('call', 'floor'))):
                from . import k1floor
                return k1floor.query(q, shared)
            from . import k1extrema
            try:
                return k1extrema.query(q, shared)
            except Unsupported:
                if q.finds[0][1] != 'value':
                    from . import k1disk, k1ranges
                    try:
                        return k1ranges.query(q, shared)
                    except Unsupported:
                        pass
                    try:
                        return k1disk.query(q, shared)
                    except Unsupported:
                        if len(q.vars) >= 2:
                            from . import k1means
                            return k1means.query(q, shared)
                        from . import k1abs
                        try:
                            return k1abs.query(q, shared)
                        except Unsupported:
                            from . import k1contact
                            return k1contact.query(q, shared)
                if len(q.vars) == 1 and any('suminf' in s or 'series' in s for _, s in q.lines):
                    from . import k1analytic
                    return k1analytic.equation(q, shared)
                from . import k1linear
                return k1linear.query(q, shared)
        require(not q.lets)
        return claim(q)
    require(not (q.vars or q.givens) and q.answer is not None)
    from . import k1roots, k1scalar
    shadowed = (set(shared.lets) | set(shared.defs)) if shared is not None else set()
    require(shadowed.isdisjoint(k1roots.CALLS | {'pi', 'sqrt', 'floor', 'sin', 'cos', 'exp', 'ln', 'atan'}))
    if q.answer[0] == 'call' and q.answer[1] in ('cbrt', 'deriv'):
        return k1scalar.cube(q.answer, shadowed)
    if q.answer[:2] == ('comp', 'sum') and q.answer[2][:2] == ('call', 'exp'):
        from . import k1analytic
        return k1analytic.finite_exp(q, shared)
    if q.answer[0] in ('comp', 'cmp') or q.answer[:2] == ('call', 'maxrealroot'):
        from . import k1rootorder
        try:
            return k1rootorder.query(q.answer, shadowed)
        except Unsupported:
            pass
    if q.answer[0] == 'call' and q.answer[1] in k1roots.CALLS:
        return k1roots.query(q.answer[1], q.answer[2], shadowed)
    try:
        return k1scalar.query(q.answer, answer)
    except Unsupported:
        try:
            return k1finite.query(q, shared)
        except Unsupported:
            from . import k1vector
            return k1vector.query(q, shared, shadowed, answer)


def expected(query, answer):
    if query[0] == 'integer':
        return token(F(answer))
    if query[0] == 'compare_ext':
        from . import k1comparison
        return k1comparison.expected(query, answer)
    if query[0] == 'root_order':
        from . import k1rootorder
        return k1rootorder.expected(query, answer)
    if query[0] == 'vector':
        from .k1vector import parts
        xs = query[1]
        # Mixed bounded lists may display an exact count as 2.0.
        return [expected(q, str(F(s)) if q[0] in ('sturm', 'sturm_mult') else s)
                for q, s in zip(xs, parts(answer, len(xs)), strict=True)]
    if query[0] in ('extremum', 'geometric', 'jet', 'polyint', 'linear', 'disk', 'peak', 'abs_ext',
                     'ftc', 'contact', 'means', 'harmonic', 'unbounded_range', 'split_ext', 'cube'):
        from .k1scalar import printed
        return list(map(token, printed(answer)))
    if query[0] == 'finite':
        from . import k1finite
        return k1finite.expected(answer)
    if query[0] in ('claim', 'claim_given'):
        require(answer in ('true', 'false'))
        return answer.upper()
    from . import k1roots, k1scalar
    if query[0] in ('exact', 'bound', 'floor'):
        return k1scalar.expected(query[0], answer)
    return k1roots.expected(query, answer)
