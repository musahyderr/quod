"""Limits of sequences given by a first-order recursion

    u(n) := cases(n = n0, s, (a u(n - 1) + b)/(c u(n - 1) + d))

with exact rational a, b, c, d, s (c = 0 is an affine recursion). The vector (p_k, q_k) = M^k (s, 1) with
M = [[a, b], [c, d]] gives u(n0 + k) = p_k/q_k as long as no q_j is 0, and q_{k+1} = c u_k + d, so the
recursion is defined at every step exactly when no q_k is 0. With distinct positive rational eigenvalues
l1, l2 of M, p_k and q_k are D1 l1^k + D2 l2^k and C1 l1^k + C2 l2^k (Cayley-Hamilton); q_k = 0 is decided
exactly for every k. The closed form then replaces u(n + j) in limseq, whose limit for real n is the limit
of the sequence when it exists. Anything else that calls a recursive definition is refused.
"""
from fractions import Fraction
import math


class Outside(Exception):
    pass


def need(c):
    if not c:
        raise Outside


def mentions(t, names):
    if isinstance(t, tuple):
        if t[0] == 'name' and t[1] in names:
            return True
        if t[0] == 'call' and t[1] in names:
            return True
        return any(mentions(x, names) for x in t[1:])
    if isinstance(t, list):
        return any(mentions(x, names) for x in t)
    return False


def recursive(ev, f):
    """Does the definition of f call f?"""
    return f in ev.defs and mentions(ev.defs[f][1], {f})


def constant(ev, t):
    from .polys import exactly
    from .evaluate import FlkError, Inconclusive, Inexact
    try:
        v = exactly(ev, t, {}, 'a coefficient of the recursion')
    except (FlkError, Inconclusive, Inexact, ArithmeticError):
        raise Outside  # not an exact rational: outside the method, refused rather than an error
    need(isinstance(v, (int, Fraction)) and not isinstance(v, bool))
    return Fraction(v)


def trim(p):
    while len(p) > 1 and p[-1] == 0:
        p = p[:-1]
    return p


def plus(p, q, sign=1):
    n = max(len(p), len(q))
    return trim([(p[i] if i < len(p) else 0) + sign * (q[i] if i < len(q) else 0) for i in range(n)])


def times(p, q):
    out = [Fraction(0)] * (len(p) + len(q) - 1)
    for i, x in enumerate(p):
        for j, y in enumerate(q):
            out[i + j] += x * y
    return trim(out)


def poly(ev, t, f, n):
    """t as a polynomial in y = f(n - 1); division only by a nonzero constant."""
    if t[0] == 'call' and t[1] == f:
        need(t[2] == [('bin', '-', ('name', n), ('num', Fraction(1)))])
        return [Fraction(0), Fraction(1)]
    if not mentions(t, {f, n}):
        return [constant(ev, t)]
    if t[0] == 'neg':
        return [-x for x in poly(ev, t[1], f, n)]
    need(t[0] == 'bin')
    op, a, b = t[1], t[2], t[3]
    if op in '+-':
        return plus(poly(ev, a, f, n), poly(ev, b, f, n), 1 if op == '+' else -1)
    if op == '*':
        return times(poly(ev, a, f, n), poly(ev, b, f, n))
    if op == '/':
        need(not mentions(b, {f, n}))
        d = constant(ev, b)
        need(d != 0)
        return [x / d for x in poly(ev, a, f, n)]
    need(op == '^' and not mentions(b, {f, n}))
    k = constant(ev, b)
    need(k.denominator == 1 and 0 <= k <= 8)
    out = [Fraction(1)]
    base = poly(ev, a, f, n)  # a zero exponent still requires a defined base
    for _ in range(int(k)):
        out = times(out, base)
    return out


def rational_sqrt(x):
    if x < 0:
        return None
    a, b = math.isqrt(x.numerator), math.isqrt(x.denominator)
    return Fraction(a, b) if a * a == x.numerator and b * b == x.denominator else None


def closed(ev, f):
    """(n0, l1, l2, D1, D2, C1, C2) for u(n0 + k) = (D1 l1^k + D2 l2^k)/(C1 l1^k + C2 l2^k), every step proved defined."""
    params, body = ev.defs[f]
    need(len(params) == 1)
    n = params[0]
    need(body[:2] == ('call', 'cases') and len(body[2]) == 3)
    cond, start, step = body[2]
    need(cond[0] == 'cmp' and cond[1] == ['='] and cond[2][0] == ('name', n) and not mentions(cond[2][1], {f, n}))
    n0 = constant(ev, cond[2][1])
    need(n0.denominator == 1)
    need(not mentions(start, {f, n}))
    s = constant(ev, start)
    if step[0] == 'bin' and step[1] == '/' and mentions(step[3], {f, n}):
        top, bottom = poly(ev, step[2], f, n), poly(ev, step[3], f, n)
    else:
        top, bottom = poly(ev, step, f, n), [Fraction(1)]
    need(len(top) <= 2 and len(bottom) <= 2)
    b, a = (top + [Fraction(0)])[:2]
    d, c = (bottom + [Fraction(0)])[:2]
    det = a * d - b * c
    need(det != 0)
    trace = a + d
    root = rational_sqrt(trace * trace - 4 * det)
    need(root is not None and root > 0)
    l1, l2 = (trace + root) / 2, (trace - root) / 2
    need(l1 > 0 and l2 > 0)
    q0, q1, p0, p1 = Fraction(1), c * s + d, s, a * s + b
    C1 = (q1 - l2 * q0) / (l1 - l2)
    C2 = q0 - C1
    D1 = (p1 - l2 * p0) / (l1 - l2)
    D2 = p0 - D1
    # q_k = C1 l1^k + C2 l2^k is never 0: decided exactly
    if C1 != 0 and C2 != 0:
        rho, r = -C2 / C1, l1 / l2
        if rho > 0:
            k, power = 0, Fraction(1)
            while (power <= rho) if r > 1 else (power >= rho):
                need(power != rho)  # a step divides by zero
                k, power = k + 1, power * r
                need(k <= 100000)
    return n0, l1, l2, D1, D2, C1, C2


def substitute(ev, e, var):
    """e with every recursive call replaced by its closed form; None if e calls no recursive definition."""
    used = [f for f in ev.defs if mentions(e, {f}) and recursive(ev, f)]
    if not used:
        return None
    forms = {}
    for f in used:
        try:
            forms[f] = closed(ev, f)
        except Outside:
            from .evaluate import Inconclusive
            raise Inconclusive('limseq: %s is not a recursion u(n) = (a u(n - 1) + b)/(c u(n - 1) + d) with distinct positive '
                               'rational eigenvalues and every step defined' % f)

    def walk(t):
        if isinstance(t, list):
            return [walk(x) for x in t]
        if not isinstance(t, tuple):
            return t
        if t[0] == 'call' and t[1] in forms:
            arg = t[2][0] if len(t[2]) == 1 else None
            shift = None
            if arg == ('name', var):
                shift = Fraction(0)
            elif arg and arg[0] == 'bin' and arg[1] in '+-' and arg[2] == ('name', var) and arg[3][0] == 'num' \
                    and arg[3][1].denominator == 1:
                shift = arg[3][1] if arg[1] == '+' else -arg[3][1]
            if shift is None:
                from .evaluate import Inconclusive
                raise Inconclusive('limseq: %s must be called at %s plus a whole number' % (t[1], var))
            n0, l1, l2, D1, D2, C1, C2 = forms[t[1]]
            k = ('bin', '-', ('name', var), ('num', n0 - shift))

            def comb(x, y):
                return ('bin', '+', ('bin', '*', ('num', x), ('bin', '^', ('num', l1), k)),
                        ('bin', '*', ('num', y), ('bin', '^', ('num', l2), k)))
            return ('bin', '/', comb(D1, D2), comb(C1, C2))
        return tuple(walk(x) for x in t)
    return walk(e)
