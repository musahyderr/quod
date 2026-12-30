"""A proved box around the solutions of a quadratic equation with a positive definite quadratic part.

If a `given` is g(v) = 0 with g = v'Av + b'v + c over some real unknowns v (exact rational coefficients) and A
is positive definite (or negative definite: then -g), every solution satisfies (v - v0)'A(v - v0) = r with
v0 = -A^-1 b/2 and r = v0'Av0 - c, and then |v_i - v0_i| <= sqrt(r (A^-1)_ii), the largest value of e_i'u on that
ellipsoid. The ends are rounded outwards, so the box holds every solution. Nothing changes when r < 0 (no
solution), when the equation is not of this form, or when the declared range is already smaller.
"""
from fractions import Fraction
import math


class Outside(Exception):
    pass


def need(c):
    if not c:
        raise Outside


def add(p, q, sign=1):
    out = dict(p)
    for m, c in q.items():
        out[m] = out.get(m, 0) + sign * c
    return {m: c for m, c in out.items() if c != 0}


def mul(p, q):
    out = {}
    for m1, c1 in p.items():
        for m2, c2 in q.items():
            m = tuple(sorted(m1 + m2))
            need(len(m) <= 2)
            out[m] = out.get(m, 0) + c1 * c2
    return {m: c for m, c in out.items() if c != 0}


def poly(t, names):
    """t as {monomial: coefficient}, a monomial being a sorted tuple of at most two names."""
    k = t[0]
    if k == 'num':
        return {(): Fraction(t[1])} if t[1] else {}
    if k == 'name':
        need(t[1] in names)
        return {(t[1],): Fraction(1)}
    if k == 'neg':
        return {m: -c for m, c in poly(t[1], names).items()}
    need(k == 'bin')
    op, a, b = t[1], t[2], t[3]
    if op in '+-':
        return add(poly(a, names), poly(b, names), 1 if op == '+' else -1)
    if op == '*':
        return mul(poly(a, names), poly(b, names))
    if op == '/':
        d = poly(b, names)
        need(set(d) <= {()} and d.get((), 0) != 0)
        return {m: c / d[()] for m, c in poly(a, names).items()}
    need(op == '^' and b[0] == 'num' and b[1] in (0, 1, 2))
    out = {(): Fraction(1)}
    for _ in range(int(b[1])):
        out = mul(out, poly(a, names))
    return out


def inverse(a):
    n = len(a)
    m = [row[:] + [Fraction(int(i == j)) for j in range(n)] for i, row in enumerate(a)]
    for col in range(n):
        piv = next((r for r in range(col, n) if m[r][col] != 0), None)
        need(piv is not None)
        m[col], m[piv] = m[piv], m[col]
        p = m[col][col]
        m[col] = [x / p for x in m[col]]
        for r in range(n):
            if r != col and m[r][col] != 0:
                f = m[r][col]
                m[r] = [x - f * y for x, y in zip(m[r], m[col])]
    return [row[n:] for row in m]


def definite(a):
    """Sylvester: every leading principal minor positive."""
    n = len(a)
    for k in range(1, n + 1):
        sub = [row[:k] for row in a[:k]]
        # determinant by elimination
        m = [row[:] for row in sub]
        det = Fraction(1)
        for col in range(k):
            piv = next((r for r in range(col, k) if m[r][col] != 0), None)
            if piv is None:
                return False
            if piv != col:
                m[col], m[piv] = m[piv], m[col]
                det = -det
            det *= m[col][col]
            for r in range(col + 1, k):
                f = m[r][col] / m[col][col]
                m[r] = [x - f * y for x, y in zip(m[r], m[col])]
        if det <= 0:
            return False
    return True


def upper_sqrt(s):
    """A rational number >= sqrt(s) for s >= 0."""
    scale = 10 ** 9
    n = -((-s.numerator * scale * scale) // s.denominator)  # ceil(s * scale^2)
    r = math.isqrt(n)
    if r * r < n:
        r += 1
    return Fraction(r, scale)


def box(givens, names):
    """{name: (lo, hi)} with exact rational ends that holds every solution of one of the givens."""
    out = {}
    for g in givens:
        if not (g[0] == 'cmp' and g[1] == ['='] and len(g[2]) == 2):
            continue
        try:
            p = add(poly(g[2][0], names), poly(g[2][1], names), -1)
            used = sorted({v for m in p for v in m})
            need(used and all(len(m) <= 2 for m in p))
            n = len(used)
            a = [[Fraction(0)] * n for _ in range(n)]
            b = [Fraction(0)] * n
            for m, c in p.items():
                if len(m) == 2:
                    i, j = used.index(m[0]), used.index(m[1])
                    if i == j:
                        a[i][i] += c
                    else:
                        a[i][j] += c / 2
                        a[j][i] += c / 2
                elif len(m) == 1:
                    b[used.index(m[0])] += c
            c0 = p.get((), Fraction(0))
            if not definite(a):
                a, b, c0 = [[-x for x in row] for row in a], [-x for x in b], -c0
                need(definite(a))
            ai = inverse(a)
            v0 = [-sum(ai[i][j] * b[j] for j in range(n)) / 2 for i in range(n)]
            r = sum(v0[i] * a[i][j] * v0[j] for i in range(n) for j in range(n)) - c0
            if r < 0:
                continue  # no solution: the search shows it
            for i, v in enumerate(used):
                w = upper_sqrt(r * ai[i][i])
                lo, hi = v0[i] - w, v0[i] + w
                if v in out:
                    lo, hi = max(lo, out[v][0]), min(hi, out[v][1])
                out[v] = (lo, hi)
        except (Outside, ZeroDivisionError):
            continue
    return out
