"""Roots inside / on / outside the unit circle, counted with multiplicity.

p = z^k * g * r with g = gcd(p1, p1*) (p1 = p / z^k, p1* its reversal):
  * g is self-reciprocal; after peeling (z-1), (z+1) it is palindromic of degree 2m and
    g(z) = z^m h(z + 1/z).  Roots of h in [-2, 2] give roots on the circle (2 each);
    every other root of h gives one root inside and one outside.
  * r has no roots on the circle; its inside count comes from the Cayley map
    w = (z-1)/(z+1) and the Cauchy index of B/A, R(iy) = A(y) + iB(y) (generalised Sturm),
    cross-checked by an exact Schur-Cohn recursion when that is regular and small.
"""
from .core import (INF, NINF, Refusal, Result, check_int_poly, chain_variations, content, deg,
                   div_exact, mul, primitive, refusing, taylor_shift1, trim)
from .real import _distinct_closed, chain_cert, tower

SCHUR_BIT_LIMIT = 20000


def peel_reciprocal(g):
    """Return (list of roots peeled from {+1, -1}, palindromic even-degree remainder) or refuse."""
    peeled, g = [], trim(g)
    while True:
        rev = g[::-1]
        if rev == g and deg(g) % 2 == 0:
            return peeled, g
        if rev == g:
            g = div_exact(g, [1, 1]); peeled.append(-1)
        elif rev == [-c for c in g]:
            g = div_exact(g, [-1, 1]); peeled.append(1)
        else:
            raise Refusal('internal: gcd(p, p*) is not self-reciprocal')


def trace_poly(g):
    """h with g(z) = z^m h(z + 1/z), g palindromic of degree 2m (Dickson polynomials)."""
    m = deg(g) // 2
    h = [g[m]]
    D_prev, D = [2], [0, 1]
    for j in range(1, m + 1):
        c = g[m + j]
        h = h + [0] * (len(D) - len(h))
        for i, x in enumerate(D):
            h[i] += c * x
        D_prev, D = D, [-(D_prev[i] if i < len(D_prev) else 0) + (D[i - 1] if i >= 1 else 0)
                        for i in range(len(D) + 1)]
    return trim(h)


def cayley(r):
    """R(w) proportional to (1-w)^n r((1+w)/(1-w)), n = deg r."""
    n = deg(r)
    sh = r[:]                                   # r(u - 1)
    for i in range(n):
        for j in range(n - 1, i - 1, -1):
            sh[j] -= sh[j + 1]
    r1 = [c << k for k, c in enumerate(sh)]     # r(2u - 1)
    c = taylor_shift1(r1[::-1])                 # rev(r1)(1 + y)
    return [x if j % 2 == 0 else -x for j, x in enumerate(c)]   # y = -w


def hurwitz_parts(R):
    A = [0] * len(R)
    B = [0] * len(R)
    for j, x in enumerate(R):
        s = 1 if j % 4 in (0, 1) else -1
        if j % 2 == 0:
            A[j] = s * x
        else:
            B[j] = s * x
    return trim(A), trim(B)


def inside_nonreciprocal(r):
    """Roots of r strictly inside the unit circle; r has no roots on the circle and r(0) != 0."""
    R = cayley(r)
    if deg(R) != deg(r):
        raise Refusal('internal: Cayley transform lost degree (root at -1?)')
    pad = deg(R) % 2
    if pad:
        R = mul(R, [1, 1])
    A, B = hurwitz_parts(R)
    if not B:
        raise Refusal('internal: imaginary part vanishes identically')
    ch = chain_cert(A, B)
    if deg(ch['S'][-1]) > 0:
        raise Refusal('internal: root on the imaginary axis after Cayley map')
    ind = chain_variations(ch['S'], NINF) - chain_variations(ch['S'], INF)
    two_l = deg(R) - ind
    if two_l % 2:
        raise Refusal('internal: odd Cauchy-index count')
    L = two_l // 2 - pad
    if not 0 <= L <= deg(r):
        raise Refusal('internal: Cauchy-index count out of range')
    return L, {'pad': pad, 'chain': ch}


def schur_cohn_inside(r):
    """Exact Schur-Cohn count inside |z| < 1 (r without roots on the circle), or None if singular/too big."""
    sgn, off, cur = 1, 0, trim(r)
    while deg(cur) > 0:
        k = next(i for i, c in enumerate(cur) if c)
        if k:
            off += sgn * k
            cur = cur[k:]
            if deg(cur) == 0:
                break
        a0, an, n = cur[0], cur[-1], deg(cur)
        if abs(a0) == abs(an):
            return None
        rev = cur[::-1]
        T = trim([a0 * x - an * y for x, y in zip(cur, rev)])
        g = content(T)
        T = [x // g for x in T]
        if abs(a0) < abs(an):
            off += sgn * n
            sgn = -sgn
        cur = T
        if max(abs(x) for x in cur).bit_length() > SCHUR_BIT_LIMIT:
            return None
    return off


@refusing
def count_unit_circle(p):
    """{'inside', 'on', 'outside'}: roots of p with multiplicity, |z| < 1, = 1, > 1."""
    p = check_int_poly(p)
    n = deg(p)
    k = next(i for i, c in enumerate(p) if c)
    p1 = p[k:]
    counts = {'inside': k, 'on': 0, 'outside': 0}
    cert = {'kind': 'unit_circle', 'p': p, 'k': k}
    if deg(p1) >= 1:
        gch = chain_cert(p1, p1[::-1])
        g = primitive(gch['S'][-1])
        r = div_exact(p1, g)
        peeled, gp = peel_reciprocal(g)
        counts['on'] += len(peeled)
        cert.update(gcd_chain=gch, g=g, r=r, peeled=peeled, gp=gp)
        if deg(gp) >= 2:
            h = trace_poly(gp)
            tw = tower(h)
            c = sum(_distinct_closed(T, -2, 2) for _, _, T in tw)
            mpairs = deg(gp) // 2
            counts['on'] += 2 * c
            counts['inside'] += mpairs - c
            cert.update(h=h, h_tower=[ch for _, ch, _ in tw])
        if deg(r) >= 1:
            L, cay = inside_nonreciprocal(r)
            sc = schur_cohn_inside(r)
            if sc is not None and sc != L:
                raise Refusal('internal disagreement: Cauchy index %d vs Schur-Cohn %d' % (L, sc))
            counts['inside'] += L
            cert.update(cayley=cay, schur_cohn=sc)
    counts['outside'] = n - counts['inside'] - counts['on']
    if counts['outside'] < 0:
        raise Refusal('internal: negative outside count')
    cert['counts'] = dict(counts)
    return Result('EXACT', counts, cert)
