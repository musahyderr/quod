"""Certified linear algebra over exact rationals. python-flint does the work (called, never copied); nothing it
returns is used before it has passed a check written here in plain Fractions / integers:

  det          Bareiss elimination gives the same number
  solve        A x = b exactly, and det A != 0 modulo a prime (else by Bareiss): A is not singular (so x is the only solution)
  rank         Bareiss gives the same number
  nullspace    A v = 0 exactly, and there are (columns - Bareiss rank) independent vectors
  eigenvalues  our own characteristic polynomial equals the product of flint's factors; every root of a factor
               of degree > 1 lies in a disk |z - z0| <= d |p(z0) / p'(z0)| (exact arithmetic), and the d disks of a
               factor are disjoint, so each holds exactly one root

Without python-flint, det / solve / rank / nullspace return None (the evaluator then does what it did before) and
eigenvalues are refused.
"""
import math
import operator
from fractions import Fraction

try:
    import flint
except ImportError:
    flint = None

MAX_DIM = 200  # rows or columns: beyond this even the checks take too long
MAX_EIG = 40


class CheckFailed(Exception):
    """A result of the library did not pass our own check."""


class Refused(Exception):
    pass


def _q(x):
    x = Fraction(x)
    return flint.fmpq(x.numerator, x.denominator)


def _f(x):
    return Fraction(int(x.p), int(x.q))


def _mat(a):
    return flint.fmpq_mat([[_q(x) for x in row] for row in a])


def _rows(m):
    return [[_f(m[i, j]) for j in range(m.ncols())] for i in range(m.nrows())]


def _bareiss(a):
    """(rank, determinant or 0) by fraction-free elimination on integers."""
    scale = 1
    m = []
    for row in a:
        d = math.lcm(*(Fraction(x).denominator for x in row))
        scale *= d
        m.append([int(Fraction(x) * d) for x in row])
    rows, cols = len(m), len(m[0])
    rank, prev, sign = 0, 1, 1
    for c in range(cols):
        piv = next((r for r in range(rank, rows) if m[r][c]), None)
        if piv is None:
            continue
        if piv != rank:
            m[rank], m[piv] = m[piv], m[rank]
            sign = -sign
        top = m[rank]
        p = top[c]
        for r in range(rank + 1, rows):
            row = m[r]
            f = row[c]
            for k in range(c + 1, cols):
                row[k] = (row[k] * p - f * top[k]) // prev
            row[c] = 0
        prev = p
        rank += 1
        if rank == rows:
            break
    det = Fraction(sign * prev, scale) if rows == cols and rank == rows else Fraction(0)
    return rank, det


_PRIME = 2 ** 61 - 1


def _integers(a):
    """Each row times its common denominator."""
    out = []
    for row in a:
        d = math.lcm(*(x.denominator for x in row))
        out.append([x.numerator * (d // x.denominator) for x in row])
    return out


def _nonsingular(a):
    """det A != 0. A non-zero determinant modulo a prime proves it; a zero one decides nothing, then Bareiss."""
    m, p = [[x % _PRIME for x in row] for row in _integers(a)], _PRIME
    for c in range(len(m)):
        piv = next((r for r in range(c, len(m)) if m[r][c]), None)
        if piv is None:
            return _bareiss(a)[0] == len(a)
        m[c], m[piv] = m[piv], m[c]
        top, inverse = m[c][c + 1:], pow(m[c][c], -1, p)
        for row in m[c + 1:]:
            if row[c]:
                f = row[c] * inverse % p
                row[c + 1:] = [(x - f * y) % p for x, y in zip(row[c + 1:], top)]
    return True


def _satisfies(a, x, b):
    """A x = b exactly, in integers over the common denominator of each column of x."""
    rows = _integers([list(r) + list(s) for r, s in zip(a, b)])
    n = len(x)
    for j in range(len(b[0])):
        d = math.lcm(*(x[t][j].denominator for t in range(n)))
        col = [x[t][j].numerator * (d // x[t][j].denominator) for t in range(n)]
        if any(sum(map(operator.mul, row[:n], col)) != row[n + j] * d for row in rows):
            return False
    return True


def _flint_det(a):
    return _f(_mat(a).det())


def _flint_solve(a, b):
    return _rows(_mat(a).solve(_mat(b)))


def _flint_nullspace(a):
    r, rank = _mat(a).rref()
    r = _rows(r)
    cols = len(a[0])
    pivots = [next(j for j in range(cols) if r[i][j]) for i in range(int(rank))]
    basis = []
    for free in (j for j in range(cols) if j not in pivots):
        v = [Fraction(0)] * cols
        v[free] = Fraction(1)
        for i, p in enumerate(pivots):
            v[p] = -r[i][free]
        basis.append(v)
    return basis


def _usable(a):
    return flint is not None and len(a) <= MAX_DIM and len(a[0]) <= MAX_DIM


def det(a):
    if not _usable(a):
        return None
    d = _flint_det(a)
    if _bareiss(a)[1] != d:
        raise CheckFailed('det')
    return d


def solve(a, b):
    """X with A X = B for a square non-singular A and a matrix B. 'singular' if A is singular."""
    if not _usable(a):
        return None
    n = len(a)
    if not _nonsingular(a):
        return 'singular'
    x = _flint_solve(a, b)
    if len(x) != n or not _satisfies(a, x, b):
        raise CheckFailed('solve')
    return x


def rank(a):
    if not _usable(a):
        return None
    r = int(_mat(a).rank()) if hasattr(flint.fmpq_mat, 'rank') else int(_mat(a).rref()[1])
    if _bareiss(a)[0] != r:
        raise CheckFailed('rank')
    return r


def nullspace(a):
    if not _usable(a):
        return None
    basis = _flint_nullspace(a)
    cols = len(a[0])
    ok = len(basis) == cols - _bareiss(a)[0]
    ok = ok and all(sum(x * y for x, y in zip(row, v)) == 0 for v in basis for row in a)
    if not ok or (basis and _bareiss(basis)[0] != len(basis)):
        raise CheckFailed('nullspace')
    return basis


# ---------------------------------------------------------------- eigenvalues
def _charpoly(a):
    """det(t I - A), coefficients from t^0 to t^n (Faddeev-LeVerrier)."""
    n = len(a)
    m = [[Fraction(0)] * n for _ in range(n)]
    c = [Fraction(0)] * n + [Fraction(1)]
    for k in range(1, n + 1):
        for i in range(n):
            m[i][i] += c[n - k + 1]
        m = [[sum(a[i][t] * m[t][j] for t in range(n)) for j in range(n)] for i in range(n)]
        c[n - k] = -sum(m[i][i] for i in range(n)) / k
    return c


def _times(p, q):
    r = [Fraction(0)] * (len(p) + len(q) - 1)
    for i, x in enumerate(p):
        for j, y in enumerate(q):
            r[i + j] += x * y
    return r


def _horner(p, x, y):
    """p(x + iy) as (re, im)."""
    u = v = Fraction(0)
    for c in reversed(p):
        u, v = u * x - v * y + c, u * y + v * x
    return u, v


def _sqrt_up(q):
    """A rational not below sqrt(q), within 2^-60 of it relatively."""
    if not q:
        return Fraction(0)
    s = max(0, 64 + (q.denominator.bit_length() - q.numerator.bit_length()) // 2)
    return Fraction(math.isqrt((q.numerator << 2 * s) // q.denominator) + 1, 1 << s)


def _mid(x):
    man, exp = x.mid().man_exp()
    return Fraction(int(man)) * Fraction(2) ** int(exp)


def _disks(p):
    """For a squarefree p: disjoint disks (x, y, r), each with exactly one root; y = 0 means a real root."""
    d = len(p) - 1
    dp = [k * p[k] for k in range(1, d + 1)]
    save = flint.ctx.prec
    flint.ctx.prec = 200
    try:
        roots = flint.fmpq_poly([_q(c) for c in p]).complex_roots()
        mids = [(_mid(z.real), _mid(z.imag)) for z, _ in roots]
    finally:
        flint.ctx.prec = save

    def radius(x, y):
        u, v = _horner(p, x, y)
        s, t = _horner(dp, x, y)
        if not s * s + t * t:
            raise Refused('eigenvalues: the roots cannot be separated')
        return d * _sqrt_up((u * u + v * v) / (s * s + t * t))

    out = []
    for x, y in mids:
        r = radius(x, y)
        if abs(y) <= r:  # a disk symmetric about the real axis with one root in it: the root is real
            y, r = Fraction(0), radius(x, Fraction(0))
        out.append((x, y, r))
    if len(out) != d or any((x - u) ** 2 + (y - v) ** 2 <= (r + s) ** 2
                            for i, (x, y, r) in enumerate(out) for u, v, s in out[i + 1:]):
        raise Refused('eigenvalues: the enclosures overlap')
    return out


def eigenvalues(a):
    """Every eigenvalue with its multiplicity as (re, im, radius); radius 0 is exact. Sorted by (re, im)."""
    if flint is None:
        raise Refused('eigenvalues need python-flint, which is not installed')
    if len(a) > MAX_EIG:
        raise Refused('eigenvalues: more than %d rows' % MAX_EIG)
    cp = _charpoly(a)
    _, factors = flint.fmpq_poly([_q(c) for c in cp]).factor()
    product, out = [Fraction(1)], []
    for f, mult in factors:
        p = [_f(flint.fmpq(c)) for c in f.coeffs()]
        p = [c / p[-1] for c in p]
        for _ in range(mult):
            product = _times(product, p)
        roots = [(-p[0], Fraction(0), Fraction(0))] if len(p) == 2 else _disks(p)
        # For a nonreal conjugate pair Vieta gives the exact common
        # real part. Recentring there only shrinks the root distance.
        pair = len(p) == 3 and p[1]**2 < 4*p[0]
        for x, y, r in roots:
            if pair:
                x = -p[1] / 2
            out.append(((x, y, r), 0 if pair else r, p, mult))
    if product != cp:
        raise CheckFailed('characteristic polynomial')
    # Midpoints propose an order. Certify every adjacent comparison
    # before expanding multiplicities. Overlap alone never proves a tie.
    out.sort(key=lambda item: item[0][:2])
    for ((x, y, r), dx, p, _), ((u, v, s), du, q, _) in zip(out, out[1:]):
        if x + dx < u - du:
            continue
        # Reflected isolating disks of the same real polynomial contain
        # conjugate roots, even if their common real part is irrational.
        conjugate = p == q and y == -v and r == s
        if x == u and (dx == du == 0 or conjugate) and y + r < v - s:
            continue
        raise Refused('eigenvalues: cannot certify order by real then imaginary part')
    return [root for root, _, _, mult in out for _ in range(mult)]
