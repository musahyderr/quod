"""The exact least or greatest value of a quadratic over all of R^n.

f(x) = x^T Q x + b.x + c with rational Q, b, c, every unknown real with domain R and no condition left. If Q (for
min) or -Q (for max) is positive definite, which the signs of its leading principal minors decide exactly, then
2 Q x* = -b has one solution and f(x) = f(x*) + (x - x*)^T Q (x - x*) for every x, so f(x*) is reached and no value
is smaller (larger). Everything is exact rational arithmetic. Anything else returns None and is left to the search:
a singular or indefinite Q, a degree other than 2, a bounded domain, a condition or an integer unknown."""
import math
from fractions import Fraction

try:
    import flint
except ImportError:
    flint = None


def _det(m):
    m = [row[:] for row in m]
    n, d = len(m), Fraction(1)
    for k in range(n):
        p = next((r for r in range(k, n) if m[r][k] != 0), None)
        if p is None:
            return Fraction(0)
        if p != k:
            m[k], m[p] = m[p], m[k]
            d = -d
        d *= m[k][k]
        for r in range(k + 1, n):
            f = m[r][k] / m[k][k]
            for j in range(k, n):
                m[r][j] -= f * m[k][j]
    return d


def _solve(A, y):
    n = len(A)
    m = [list(A[r]) + [y[r]] for r in range(n)]
    for k in range(n):
        p = next(r for r in range(k, n) if m[r][k] != 0)
        m[k], m[p] = m[p], m[k]
        for r in range(n):
            if r != k and m[r][k] != 0:
                f = m[r][k] / m[k][k]
                for j in range(k, n + 1):
                    m[r][j] -= f * m[k][j]
    return [m[r][n] / m[r][r] for r in range(n)]


def optimum(variables, givens, target, kind):
    """(exact value, {name: exact point}) or None."""
    if flint is None or givens or kind not in ('max', 'min', 'sup', 'inf'):
        return None
    if not variables or any(v.kind != 'real' or not (math.isinf(v.lo) and v.lo < 0 and math.isinf(v.hi) and v.hi > 0) for v in variables):
        return None
    from .factorsplit import to_poly, NotPoly
    names = [v.name for v in variables]
    ctx = flint.fmpq_mpoly_ctx.get(tuple(names), 'lex')
    try:
        p = to_poly(target, ctx, names)
    except (NotPoly, ZeroDivisionError, OverflowError, ValueError, TypeError):
        return None
    if p.total_degree() != 2:
        return None
    n = len(names)
    Q = [[Fraction(0)] * n for _ in range(n)]
    b, c = [Fraction(0)] * n, Fraction(0)
    for mono, k in p.to_dict().items():
        k = Fraction(int(k.p), int(k.q))
        mono = [int(e) for e in mono]
        idx = [i for i, e in enumerate(mono) for _ in range(e)]
        if not idx:
            c += k
        elif len(idx) == 1:
            b[idx[0]] += k
        elif idx[0] == idx[1]:
            Q[idx[0]][idx[0]] += k
        else:
            Q[idx[0]][idx[1]] += k / 2
            Q[idx[1]][idx[0]] += k / 2
    sgn = 1 if kind in ('min', 'inf') else -1
    M = [[sgn * q for q in row] for row in Q]
    if not all(_det([row[:k] for row in M[:k]]) > 0 for k in range(1, n + 1)):
        return None
    x = _solve([[2 * q for q in row] for row in Q], [-v for v in b])
    value = c + sum(b[i] * x[i] for i in range(n)) + sum(x[i] * Q[i][j] * x[j] for i in range(n) for j in range(n))
    return value, dict(zip(names, x))
