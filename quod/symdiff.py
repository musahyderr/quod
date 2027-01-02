"""Symbolic differentiation on Quod ASTs (after inlining user definitions)."""
from fractions import Fraction

ZERO, ONE = ('num', Fraction(0)), ('num', Fraction(1))
NONSMOOTH = {'abs', 'floor', 'ceil', 'frac', 'sgn', 'min', 'max', 'cases', 'mod'}


class NotDifferentiable(Exception):
    pass


class InvalidOrder(NotDifferentiable):
    pass


def N(v):
    return ('num', Fraction(v))


def _isnum(a):
    return a[0] == 'num'


def add(a, b):
    if _isnum(a) and _isnum(b):
        return ('num', a[1] + b[1])
    if a == ZERO:
        return b
    if b == ZERO:
        return a
    return ('bin', '+', a, b)


def sub(a, b):
    if _isnum(a) and _isnum(b):
        return ('num', a[1] - b[1])
    if b == ZERO:
        return a
    if a == ZERO:
        return ('neg', b)
    return ('bin', '-', a, b)


def mul(a, b):
    if a == ZERO or b == ZERO:
        return ZERO
    if _isnum(a) and _isnum(b):
        return ('num', a[1] * b[1])
    if a == ONE:
        return b
    if b == ONE:
        return a
    return ('bin', '*', a, b)


def div(a, b):
    if a == ZERO:
        return ZERO
    if b == ONE:
        return a
    return ('bin', '/', a, b)


def pw(a, n):
    if n == ONE:
        return a
    if n == ZERO:
        return ONE
    return ('bin', '^', a, n)


def call(f, *a):
    return ('call', f, list(a))


def prime_call(e):
    """Expand a primed call with a fresh variable that cannot capture a user name."""
    base = e[1].rstrip("'")
    n = len(e[1]) - len(base)
    v = _local()
    return ('call', 'deriv', [('call', base, [v]), v, e[2][0], ('num', Fraction(n))])


def free_in(e, x):
    if e[0] == 'name':
        return e[1] == x
    if e[0] in ('num', 'str'):
        return False
    if e[0] == 'comp':
        return True  # conservative
    for part in e[1:]:
        if isinstance(part, tuple) and free_in(part, x):
            return True
        if isinstance(part, list):
            for q in part:
                if isinstance(q, tuple) and free_in(q, x):
                    return True
    return False


def _linsolve_expand(a, b, closed_value):
    """A constant non-singular rational matrix: each unknown is an explicit combination of the right-hand sides."""
    if a[0] != 'list' or b[0] != 'list' or not all(r[0] == 'list' and len(r[1]) == len(a[1]) for r in a[1]):
        return None
    n = len(a[1])
    if not 1 <= n <= 8 or len(b[1]) != n:
        return None
    m = []
    for i, row in enumerate(a[1]):
        vals = [closed_value(x) for x in row[1]]
        if not all(v is not None and isinstance(v[1], (int, Fraction)) and not isinstance(v[1], bool) for v in vals):
            return None
        m.append([Fraction(v[1]) for v in vals] + [Fraction(i == j) for j in range(n)])
    for c in range(n):  # Gauss-Jordan in exact arithmetic
        piv = next((r for r in range(c, n) if m[r][c]), None)
        if piv is None:
            return None  # singular: the call stays and is refused where it is evaluated
        m[c], m[piv] = m[piv], m[c]
        m[c] = [x / m[c][c] for x in m[c]]
        for r in range(n):
            if r != c and m[r][c]:
                m[r] = [x - m[r][c] * y for x, y in zip(m[r], m[c])]
    out = []
    for row in m:
        total = None
        for coefficient, rhs in zip(row[n:], b[1]):
            if coefficient:
                term = ('bin', '*', ('num', coefficient), rhs)
                total = term if total is None else ('bin', '+', total, term)
        out.append(total if total is not None else ('num', Fraction(0)))
    return ('list', out)


def inline(e, defs, lets, depth=0):
    """Replace calls to user functions and let-names by their bodies."""
    if depth > 60:
        raise NotDifferentiable('definition nesting too deep')
    t = e[0]
    if t == 'name':
        if e[1] in lets:
            return inline(lets[e[1]], defs, lets, depth + 1)
        return e
    if t in ('num', 'str'):
        return e
    if t == 'bin':
        return ('bin', e[1], inline(e[2], defs, lets, depth), inline(e[3], defs, lets, depth))
    if t == 'neg':
        return ('neg', inline(e[1], defs, lets, depth))
    if t == 'call' and e[1].endswith("'") and e[1].rstrip("'") in defs and len(e[2]) == 1:
        return inline(prime_call(e), defs, lets, depth + 1)
    if t == 'call':
        args = [inline(a, defs, lets, depth) for a in e[2]]
        if e[1] in defs:
            params, body = defs[e[1]]
            if len(params) != len(args):
                raise NotDifferentiable('wrong arity for %s' % e[1])
            return inline(subst(body, dict(zip(params, args)), defs), defs, lets, depth + 1)
        return ('call', e[1], args)
    if t == 'list':
        return ('list', [inline(a, defs, lets, depth) for a in e[1]])
    if t == 'index':
        return ('index', inline(e[1], defs, lets, depth), inline(e[2], defs, lets, depth))
    if t == 'cmp':
        return ('cmp', e[1], [inline(a, defs, lets, depth) for a in e[2]])
    if t in ('and', 'or'):
        return (t, inline(e[1], defs, lets, depth), inline(e[2], defs, lets, depth))
    if t == 'not':
        return ('not', inline(e[1], defs, lets, depth))
    return e  # comprehensions, ranges: left as is


BINDERS = {'integral': [1], 'deriv': [1], 'slope__': [1], 'limit': [1], 'suminf': [1], 'limseq': [1],
           'area2': [1, 4], 'coeffs': [1], 'roots': [1], 'countroots': [1], 'countroots_mult': [1], 'unitcircle': [1], 'boxroots': [1],
           'realroots': [1], 'maxrealroot': [1], 'complexroots': [1],
           'mahler': [1], 'cyclotomic': [1], 'tracepoly': [1], 'classify': [1], 'powersums': [1], 'series': [1], 'antiderivative': [2], 'telescope': [2]}
BODIES = {'antiderivative': (0, 1), 'telescope': (0, 1)}  # the arguments in which the variable is bound (else only the first)
_fresh = [0]


def two_sides(args):
    """identity(lhs, rhs, x [, lo, hi]), as far as its form shows, and not identity(cond, x1, ..., xk)"""
    return len(args) in (3, 5) and args[2][0] == 'name' and (
        any(a[0] != 'name' for a in args[1:]) or len({a[1] for a in args[1:]}) < len(args) - 1 or args[0][0] in ('num', 'name', 'neg', 'bin'))


def _binder_positions(e, defs=()):
    # A user helper takes ordinary arguments even when a built-in binds here.
    if e[1] in defs:
        return []
    if e[1] == 'identity':
        if two_sides(e[2]):
            return [2]
        return list(range(1, len(e[2])))
    return [k for k in BINDERS.get(e[1], []) if k < len(e[2]) and e[2][k][0] == 'name']


def _local():
    # @ cannot occur in a source identifier.
    _fresh[0] += 1
    return ('name', '@bound_%d' % _fresh[0])


def local_params(params, body, globals_, defs=()):
    rename = {n: _local() for n in params if n in globals_}
    if not rename:
        return params, body
    return [rename[n][1] if n in rename else n for n in params], subst(body, rename, defs)


def subst_comp(e, m, avoid=(), defs=()):
    # A generator binds in later iterables, the filter and the body, never
    # in its own iterable. Inserted expressions keep their free variables.
    gens, scope = [], dict(m)
    for v, it in e[3]:
        source = subst(it, scope, defs)
        names = v if isinstance(v, list) else [v]
        for name in names:
            scope.pop(name, None)
        bound = []
        for name in names:
            if name in avoid or any(free_in(arg, name) for arg in scope.values()):
                scope[name] = _local()
                name = scope[name][1]
            bound.append(name)
        gens.append((bound if isinstance(v, list) else bound[0], source))
    return ('comp', e[1], subst(e[2], scope, defs), gens, subst(e[4], scope, defs) if e[4] else None)


def subst(e, m, defs=()):
    t = e[0]
    if t == 'name':
        return m.get(e[1], e)
    if t == 'call' and (e[1] in BINDERS or e[1] == 'identity'):
        pos = _binder_positions(e, defs)
        if pos:
            args = list(e[2])
            names = [args[k][1] for k in pos]
            m2 = {k: v for k, v in m.items() if k not in names}
            # rename a bound name that would capture a free name of a substituted value
            ren = {}
            for nme in names:
                if any(free_in(v, nme) for v in m2.values()):
                    ren[nme] = _local()
            bodies = (0, 1) if e[1] == 'identity' and pos == [2] else BODIES.get(e[1], (0,))
            if ren:
                args = [subst(a, ren, defs) if k in bodies else a for k, a in enumerate(args)]
                for k in pos:
                    if args[k][1] in ren:
                        args[k] = ren[args[k][1]]
            out = []
            for k, a in enumerate(args):
                if k in pos:
                    out.append(a)
                elif k in bodies:
                    out.append(subst(a, m2, defs))
                else:
                    out.append(subst(a, m, defs))  # limits, points: outer scope
            return ('call', e[1], out)
    if t in ('num', 'str'):
        return e
    if t == 'comp':
        return subst_comp(e, m, defs=defs)
    out = [t]
    for part in e[1:]:
        if isinstance(part, tuple):
            out.append(subst(part, m, defs))
        elif isinstance(part, list):
            out.append([subst(q, m, defs) if isinstance(q, tuple) else q for q in part])
        else:
            out.append(part)
    return tuple(out)


def has_nonsmooth(e):
    if e[0] == 'call' and e[1] in NONSMOOTH:
        return True
    if e[0] in ('cmp', 'and', 'or', 'not', 'comp'):
        return True
    for part in e[1:]:
        if isinstance(part, tuple) and has_nonsmooth(part):
            return True
        if isinstance(part, list):
            for q in part:
                if isinstance(q, tuple) and has_nonsmooth(q):
                    return True
    return False


SLOPES = {}  # solutions of differential equations: name -> (argument -> slope there); set by Ev.integrate


HALF = N(Fraction(1, 2))


def before_with(conditions, value):
    return [q for c in conditions for q in (c, value)]


def _plain(c):
    """A condition made of comparisons only: it can change only where two sides are equal."""
    return c[0] == 'cmp' and all(o in ('<', '<=', '>', '>=', '=', '!=') for o in c[1]) or c[0] in ('and', 'or', 'not') and all(_plain(p) for p in c[1:])


def breaks(e, x, jumps=False):
    """Where the rules of d may fail for e: ([u], [v], [w], [p], [q]) such that e is smooth in x
    wherever u > 0, v != 0, w is not an integer, p != 0 and q > 0. Where p = 0 or q = 0, e has no
    value at all. With jumps: where e is continuous."""
    inside, nonzero, steps, poles, logs = [], [], [], [], []

    def go(e, jumps):
        if not isinstance(e, tuple) or not free_in(e, x):
            return
        if e[0] == 'bin' and e[1] == '/':
            poles.append(e[3])
        elif e[0] == 'bin' and e[1] == '^':
            p = fold(e[3])
            if p[0] == 'num' and p[1] < 0:
                poles.append(e[2])
            elif p[0] != 'num' or p[1] != int(p[1]) and not jumps:
                (inside if p[0] == 'num' and p[1].denominator % 2 == 0 else nonzero).append(e[2])
        elif e[0] == 'cmp':
            terms = e[2]
            nonzero.extend(sub(a, b) for a, b in zip(terms, terms[1:]))
        elif e[0] == 'call' and e[1] == 'cases':
            # a part counts only where its condition holds and no earlier one does
            a, before = e[2], []
            for k in range(0, len(a), 2):
                last = k == len(a) - 1
                if not last:
                    i, n, s, p, l = breaks(a[k], x) if _plain(a[k]) else ([], [ZERO], [], [], [])
                    for out, us, other in (inside, i + l, ONE), (nonzero, n + p, ONE), (steps, s, HALF):
                        out.extend(call('cases', *before_with(before, other), u) if before else u for u in us)
                for out, us, other in zip((inside, nonzero, steps, poles, logs), breaks(a[k] if last else a[k + 1], x, jumps), (ONE, ONE, HALF, ONE, ONE)):
                    out.extend(call('cases', *before_with(before, other), *([u] if last else [a[k], u, other])) for u in us)
                if not last:
                    before.append(a[k])
            return
        elif e[0] == 'call' and e[2]:
            f, u = e[1], e[2][0]
            if f == 'integral' and len(e[2]) == 4 and e[2][1][0] == 'name':
                for end in e[2][2:]:
                    go(end, jumps)
                    go(subst(u, {e[2][1][1]: end}), not DEEP[0])
                return
            if f in ('log', 'ln'):
                logs.extend(e[2])
                if len(e[2]) == 2:
                    poles.append(call('log', e[2][1]))
            elif f == 'sqrt' and not jumps:
                inside.append(u)
            elif f in ('asin', 'acos') and not jumps:
                inside.append(sub(ONE, pw(u, N(2))))
            elif f == 'sgn' or f in ('abs', 'cbrt', 'norm') and not jumps:
                nonzero.append(e if f == 'norm' else u)
            elif f in ('floor', 'ceil', 'frac'):
                steps.append(u)
            elif f == 'mod':
                steps.append(('bin', '/', u, e[2][1]))
        for p in e[1:]:
            for q in p if isinstance(p, list) else [p]:
                go(q, jumps)
    go(e, jumps)
    return inside, nonzero, steps, poles, logs


DEEP = [False]  # does the derivative asked for have an order above 1?


def _regular_integral(args, x):
    """A continuous or finitely piecewise continuous integrand on a finite path.
    Avoid numerical quadrature at each candidate in an extrema search.
    """
    if len(args) != 4 or args[1][0] != 'name':
        return False

    def regular(t, var):
        if t[0] == 'num' or t == ('name', var):
            return True
        if t[0] == 'neg':
            return regular(t[1], var)
        if t[0] == 'bin':
            op, a, b = t[1:]
            if op == '^':
                return b[0] == 'num' and b[1] > 0 and b[1].denominator == 1 and regular(a, var)
            if op in ('+', '-', '*') or op == '/' and b[:2] == ('call', 'exp'):
                return regular(a, var) and regular(b, var)
        if t[0] == 'call' and t[1] in ('abs', 'sin', 'cos', 'exp') and len(t[2]) == 1:
            return regular(t[2][0], var)
        if t[:2] == ('call', 'cases') and len(t[2]) % 2:
            for test in t[2][:-1:2]:
                if not (test[0] == 'cmp' and len(test[1]) == 1 and test[1][0] in ('<', '<=', '>', '>=', '=', '!=')
                        and test[2][0] == ('name', var) and test[2][1][0] == 'num'):
                    return False
            return all(regular(v, var) for v in t[2][1::2] + t[2][-1:])
        return False

    return regular(args[0], args[1][1]) and all(regular(end, x) for end in args[2:])


def _needs_value(e, x):
    # The derivative drops constants and replaces integrals by endpoint terms.
    # Check the original expression, so cases still select only one branch.
    if not isinstance(e, tuple):
        return False
    if e[:2] == ('call', 'integral'):
        return not _regular_integral(e[2], x)
    if (e[0] == 'call' or e[0] == 'bin' and e[1] in ('/', '^')) and not free_in(e, x):
        return True
    return any(_needs_value(q, x) for p in e[1:] for q in (p if isinstance(p, list) else [p]))


def derivative(e, x, n=1):
    """The n-th derivative of inlined e, guarded: no value where e may not be differentiable."""
    DEEP[0] = n > 1
    where = breaks(e, x)
    if n and _needs_value(e, x):
        where += ([e],)
    for _ in range(n):
        e = d(e, x)
    return call('smooth', e, *[('list', w) for w in where]) if n and any(where) else e


def d(e, x):
    """Derivative of inlined AST e with respect to name x."""
    if not free_in(e, x):
        return ZERO
    t = e[0]
    if t == 'name':
        return ONE
    if t == 'neg':
        return ('neg', d(e[1], x))
    if t == 'list':
        return ('list', [d(a, x) for a in e[1]])
    if t == 'index':
        if free_in(e[2], x):
            raise NotDifferentiable('index depends on the variable')
        return ('index', d(e[1], x), e[2])
    if t == 'bin':
        op, a, b = e[1], e[2], e[3]
        if op == '+':
            return add(d(a, x), d(b, x))
        if op == '-':
            return sub(d(a, x), d(b, x))
        if op == '*':
            return add(mul(d(a, x), b), mul(a, d(b, x)))
        if op == '/':
            return div(sub(mul(d(a, x), b), mul(a, d(b, x))), pw(b, N(2)))
        if op == '^':
            if not free_in(b, x):
                return mul(mul(b, pw(a, sub(b, ONE))), d(a, x))
            # a^b = exp(b log a)
            return mul(e, add(mul(d(b, x), call('log', a)), div(mul(b, d(a, x)), a)))
    if t == 'call' and e[1] == 'smooth':
        return call('smooth', d(e[2][0], x), *e[2][1:])
    if t == 'call' and e[1] == 'integral' and len(e[2]) == 4 and e[2][1][0] == 'name':
        # fundamental theorem of calculus (integrand must not depend on x)
        body, tv, a, b = e[2][0], e[2][1][1], e[2][2], e[2][3]
        if tv != x and free_in(body, x):
            raise NotDifferentiable('integrand depends on the variable')
        if tv == x:
            raise NotDifferentiable('integration variable clashes')
        da, db = d(a, x), d(b, x)
        hi = ZERO if db == ZERO else mul(subst(body, {tv: b}), db)
        lo = ZERO if da == ZERO else mul(subst(body, {tv: a}), da)
        return sub(hi, lo)
    if t == 'call':
        f, args = e[1], e[2]
        if len(args) == 1:
            u = args[0]
            du = d(u, x)
            table = {
                'sin': lambda: call('cos', u),
                'cos': lambda: ('neg', call('sin', u)),
                'tan': lambda: pw(call('sec', u), N(2)),
                'cot': lambda: ('neg', pw(call('csc', u), N(2))),
                'sec': lambda: mul(call('sec', u), call('tan', u)),
                'csc': lambda: ('neg', mul(call('csc', u), call('cot', u))),
                'exp': lambda: e,
                'log': lambda: div(ONE, u),
                'ln': lambda: div(ONE, u),
                'sqrt': lambda: div(ONE, mul(N(2), e)),
                'cbrt': lambda: div(ONE, mul(N(3), pw(e, N(2)))),
                'asin': lambda: div(ONE, call('sqrt', sub(ONE, pw(u, N(2))))),
                'acos': lambda: ('neg', div(ONE, call('sqrt', sub(ONE, pw(u, N(2)))))),
                'atan': lambda: div(ONE, add(ONE, pw(u, N(2)))),
                'acot': lambda: ('neg', div(ONE, add(ONE, pw(u, N(2))))),
                'abs': lambda: call('sgn', u),
                'sinh': lambda: call('cosh', u),
                'cosh': lambda: call('sinh', u),
            }
            if f in table:
                return mul(table[f](), du)
        if f in ('dot', 'cross') and len(args) == 2:
            u, v = args
            du, dv = d(u, x), d(v, x)
            t1 = ZERO if du == ZERO else call(f, du, v)
            t2 = ZERO if dv == ZERO else call(f, u, dv)
            return add(t1, t2)
        if f == 'norm' and len(args) == 1:
            u = args[0]
            du = d(u, x)
            return ZERO if du == ZERO else div(call('dot', u, du), e)
        # between their joints (see breaks) these are one smooth piece
        if f == 'cases' and len(args) % 2:
            r = [a if k % 2 == 0 and k < len(args) - 1 else d(a, x) for k, a in enumerate(args)]
            return ZERO if all(a == ZERO for a in r[1::2] + r[-1:]) else call('cases', *r)
        if f in ('floor', 'ceil', 'sgn') and len(args) == 1:
            return ZERO
        if f == 'frac' and len(args) == 1 or f == 'mod' and len(args) == 2 and not free_in(args[1], x):
            return d(args[0], x)
        if f == 'log' and len(args) == 2:
            return d(div(call('log', args[0]), call('log', args[1])), x)
        if f in SLOPES and len(args) == 1:
            return mul(SLOPES[f](args[0]), d(args[0], x))
        raise NotDifferentiable('cannot differentiate %s(...)' % f)
    raise NotDifferentiable('cannot differentiate %s node' % t)


_ZERO_AT = {'sin': 0, 'tan': 0, 'asin': 0, 'atan': 0, 'sinh': 0, 'tanh': 0, 'sqrt': 0, 'cbrt': 0}
_ONE_TO_ZERO = {'log', 'ln'}


def fold(e):
    """Exact constant folding: numbers combine; sin(0) = 0, log(1) = 0, exp(0) = 1, x*0 = 0."""
    if not isinstance(e, tuple):
        return e
    t = e[0]
    if t == 'num':
        return ('num', Fraction(e[1]))
    if t == 'neg':
        a = fold(e[1])
        return ('num', -a[1]) if _isnum(a) else ('neg', a)
    if t == 'bin':
        a, b = fold(e[2]), fold(e[3])
        op = e[1]
        if op == '+':
            return add(a, b)
        if op == '-':
            return sub(a, b)
        if op == '*':
            return mul(a, b)
        if op == '/':
            if _isnum(a) and _isnum(b) and b[1] != 0:
                return ('num', a[1] / b[1])
            return div(a, b)
        if op == '^' and _isnum(a) and _isnum(b) and b[1].denominator == 1 and not (a[1] == 0 and b[1] <= 0):
            return ('num', a[1] ** int(b[1]))
        return ('bin', op, a, b)
    if t == 'call' and isinstance(e[2], list):
        args = [fold(q) for q in e[2]]
        if len(args) == 1 and _isnum(args[0]):
            v = args[0][1]
            if v == 0 and e[1] in _ZERO_AT:
                return ZERO
            if v == 0 and e[1] in ('cos', 'cosh', 'exp'):
                return ONE
            if v == 1 and e[1] in _ONE_TO_ZERO:
                return ZERO
        return ('call', e[1], args)
    return e


def _as_fraction(e):
    if e[0] == 'bin' and e[1] == '/':
        n1, d1 = _as_fraction(e[2])
        n2, d2 = _as_fraction(e[3])
        return mul(n1, d2), mul(d1, n2)
    if e[0] == 'bin' and e[1] == '*':
        n1, d1 = _as_fraction(e[2])
        n2, d2 = _as_fraction(e[3])
        return mul(n1, n2), mul(d1, d2)
    return e, ONE


def lhopital(body, x, a, rounds=3):
    """Limit of body as x -> a (a exact number) by L'Hopital's rule, or None.
    Applied only when numerator and denominator both fold to exactly 0 at a, and stops at the first
    derivative whose denominator folds to a nonzero constant; the result is then N'(a)/D'(a)."""
    num, den = _as_fraction(body)
    if den == ONE or has_nonsmooth(body):  # the two sides may differ
        return None
    for k in range(rounds):
        n0 = fold(subst(num, {x: a}))
        d0 = fold(subst(den, {x: a}))
        if _isnum(d0) and d0[1] != 0:
            # k = 0: no indeterminate form, leave it to the numerical limit
            return div(n0, d0) if k > 0 else None
        if not (n0 == ZERO and d0 == ZERO):
            return None
        try:
            num, den = d(num, x), d(den, x)
        except MemoryError:
            raise
        except Exception:
            return None
    return None


def expand_deriv(e):
    """Replace deriv(expr, t, at [, n]) by the symbolic derivative evaluated at `at`;
    replace a 0/0 limit at a finite exact point by its L'Hopital value."""
    if not isinstance(e, tuple):
        return e
    if (e[0] == 'call' and e[1] == 'limit' and len(e[2]) in (3, 4) and e[2][1][0] == 'name'
            and fold(e[2][2])[0] == 'num'):
        r = lhopital(expand_deriv(e[2][0]), e[2][1][1], fold(e[2][2]))
        if r is not None:
            return fold(r)
    if e[0] == 'call' and e[1] in ('deriv', 'slope__') and len(e[2]) in (3, 4) and e[2][1][0] == 'name':
        body, t, at = expand_deriv(e[2][0]), e[2][1][1], expand_deriv(e[2][2])
        n = 1
        if len(e[2]) == 4:
            if e[2][3][0] != 'num':
                raise NotDifferentiable('derivative order must be a number')
            order = e[2][3][1]
            if order < 0 or order.denominator != 1:
                raise InvalidOrder('derivative order must be a nonnegative integer')
            n = int(order)
        if e[1] == 'deriv':
            return subst(derivative(body, t, n), {t: at})
        for _ in range(n):
            body = d(body, t)
        return subst(body, {t: at})
    out = [e[0]]
    for part in e[1:]:
        if isinstance(part, tuple):
            out.append(expand_deriv(part))
        elif isinstance(part, list):
            out.append([expand_deriv(q) if isinstance(q, tuple) else q for q in part])
        else:
            out.append(part)
    return tuple(out)


def _det_expand(m):
    n = len(m)
    if n == 1:
        return m[0][0]
    acc = None
    for j in range(n):
        minor = [row[:j] + row[j + 1:] for row in m[1:]]
        term = mul(m[0][j], _det_expand(minor))
        if term == ZERO:
            continue
        if acc is None:
            acc = term if j % 2 == 0 else ('neg', term)
        else:
            acc = add(acc, term) if j % 2 == 0 else sub(acc, term)
    return acc if acc is not None else ZERO


def scalar_literal(value):
    """Preserve truth values across substitution, even when 'true' is shadowed."""
    if type(value) is bool:
        return ('const', value)
    if type(value) in (int, Fraction):
        return N(value)
    return None


def _case_number(e):
    """Check definedness and size before an exact cases probe. Never cancel a domain error."""
    if e[0] == 'num' and type(e[1]) in (int, Fraction):
        q = Fraction(e[1])
    elif e[0] == 'neg':
        v = _case_number(e[1])
        return None if v is None else -v
    elif e[0] == 'bin':
        a, b = _case_number(e[2]), _case_number(e[3])
        if a is None or b is None:
            return None
        if e[1] == '+':
            q = a + b
        elif e[1] == '-':
            q = a - b
        elif e[1] == '*':
            q = a * b
        elif e[1] == '/' and b:
            q = a / b
        elif e[1] == '^' and b.denominator == 1 and abs(b) <= 256:
            size = max(abs(a.numerator), a.denominator)
            # Limit each part of the base to 32 digits. Bound both powers
            # before computing either one (2**850 < 10**256).
            if (not a and b <= 0) or size >= 10**32 or size.bit_length() * abs(b.numerator) > 850:
                return None
            q = a ** b.numerator
        else:
            return None
    else:
        return None
    return q if max(abs(q.numerator), q.denominator) < 10**256 else None


def rational_condition(e):
    """Only the evaluator chooses the arm. Both sides of and/or must be eligible."""
    if e[0] == 'not':
        return rational_condition(e[1])
    if e[0] in ('and', 'or'):
        return rational_condition(e[1]) and rational_condition(e[2])
    return (e[0] == 'cmp' and 'in' not in e[1]
            and all(_case_number(a) is not None for a in e[2]))


def peval(e, closed_value, limit=400, defs=()):
    """Partial evaluation: unroll sum/list/prod comprehensions over closed finite ranges,
    resolve cases(...) whose conditions are closed, and index list literals by closed indices.
    closed_value(expr) returns ('ok', value) for a closed expression, else None."""
    if not isinstance(e, tuple):
        return e
    t = e[0]
    if t == 'comp':
        agg, body, gens, cond = e[1], e[2], e[3], e[4]
        # any can use one defined witness. Unrolling it to strict or
        # would discard that witness if a different item were undefined.
        if agg in ('sum', 'list', 'prod', 'all') and len(gens) == 1 and not isinstance(gens[0][0], list):
            v, it = gens[0]
            items = closed_value(peval(it, closed_value, limit, defs))
            if items is not None and isinstance(items[1], list) and len(items[1]) <= limit:
                literals = [scalar_literal(val) for val in items[1]]
                if None in literals:
                    return e
                terms = []
                for literal in literals:
                    m = {v: literal}
                    if cond is not None:
                        c = closed_value(peval(subst(cond, m, defs), closed_value, limit, defs))
                        if c is None or not isinstance(c[1], bool):
                            terms = None
                            break
                        if not c[1]:
                            continue
                    terms.append(peval(subst(body, m, defs), closed_value, limit, defs))
                if terms is not None:
                    if agg == 'list':
                        return ('list', terms)
                    if not terms:
                        return {'sum': ZERO, 'prod': ONE, 'all': ('const', True)}[agg]
                    acc = terms[0]
                    if len(terms) == 1:
                        # Keep the operation with its identity, so that a single term keeps the type check
                        # that direct evaluation makes: sum over [true] is an error, not true.
                        acc = ('and', ('const', True), acc) if agg == 'all' else ('bin', '+' if agg == 'sum' else '*', ZERO if agg == 'sum' else ONE, acc)
                    for q in terms[1:]:
                        if agg == 'all':
                            acc = ('and', acc, q)
                        else:
                            acc = ('bin', '+' if agg == 'sum' else '*', acc, q)
                    return acc
        return e
    if t == 'call' and e[1] == 'cases' and len(e[2]) % 2 == 1:
        args = e[2]  # ordered cases
        for k in range(0, len(args) - 1, 2):
            cond = args[k]
            if not rational_condition(cond):
                return e
            c = closed_value(cond)
            if c is None or type(c[1]) is not bool:
                return e
            if c[1]:
                return peval(args[k + 1], closed_value, limit, defs)
        return peval(args[-1], closed_value, limit, defs)
    if t == 'call' and e[1] == 'det' and len(e[2]) == 1:
        a = peval(e[2][0], closed_value, limit, defs)
        rows = a[1] if a[0] == 'list' else None
        if rows and all(r[0] == 'list' and len(r[1]) == len(rows) for r in rows) and len(rows) <= 4:
            return _det_expand([r[1] for r in rows])  # explicit polynomial: differentiable
        return ('call', 'det', [a])
    if t == 'call' and e[1] == 'linsolve' and len(e[2]) == 2:
        a, b = (peval(x, closed_value, limit, defs) for x in e[2])
        out = _linsolve_expand(a, b, closed_value)
        return out if out is not None else ('call', 'linsolve', [a, b])
    if t == 'call' and e[1] == 'len' and len(e[2]) == 1:
        a = peval(e[2][0], closed_value, limit, defs)
        if a[0] == 'list':
            return ('num', Fraction(len(a[1])))  # the length of a literal list is known
        return ('call', 'len', [a])
    if t == 'index':
        base = peval(e[1], closed_value, limit, defs)
        idx = peval(e[2], closed_value, limit, defs)
        if base[0] == 'list':
            k = closed_value(idx)
            if k is not None and type(k[1]) in (int, Fraction) and Fraction(k[1]).denominator == 1:
                kk = int(k[1])
                if 0 <= kk < len(base[1]):
                    return base[1][kk]
        return ('index', base, idx)
    out = [t]
    for part in e[1:]:
        if isinstance(part, tuple):
            out.append(peval(part, closed_value, limit, defs))
        elif isinstance(part, list):
            out.append([peval(q, closed_value, limit, defs) if isinstance(q, tuple) else q for q in part])
        else:
            out.append(part)
    return tuple(out)
