"""Exact cyclotomic factors.

p = sign * z^k * cofactor * prod Phi_n^m_n, where the cofactor has no cyclotomic factor and
cofactor(0) != 0.  Completeness: Phi_n is (anti-)self-reciprocal, so Phi_n | r implies
Phi_n | gcd(r, r*) (r* = reversal); hence only n with phi(n) <= deg gcd(r, r*) can occur, and
phi(n) >= sqrt(n/2) bounds n <= 2 d^2.  The certificate carries the remainder chain of
(cofactor, cofactor*), so a checker knows d and can retest every candidate n itself.
"""
from .core import Refusal, Result, check_int_poly, deg, mul, primitive, refusing, trim
from .real import chain_cert

_PHI = {1: [-1, 1]}


def totients(N):
    """phi(0..N) by a sieve."""
    ph = list(range(N + 1))
    for i in range(2, N + 1):
        if ph[i] == i:
            for j in range(i, N + 1, i):
                ph[j] -= ph[j] // i
    return ph


def monic_divmod(a, b):
    """Quotient and remainder of a by a monic integer polynomial b."""
    a, db = trim(a), deg(b)
    if b[-1] != 1:
        raise Refusal('internal: divisor not monic')
    if deg(a) < db:
        return [], a
    r, q = a[:], [0] * (deg(a) - db + 1)
    for k in range(len(q) - 1, -1, -1):
        c = r[db + k]
        q[k] = c
        if c:
            for j in range(db + 1):
                r[k + j] -= c * b[j]
    return q, trim(r)


def phi_poly(n):
    """Phi_n = (z^n - 1) / prod_{d | n, d < n} Phi_d, exactly."""
    if n not in _PHI:
        den = [1]
        for d in range(1, n):
            if n % d == 0:
                den = mul(den, phi_poly(d))
        q, r = monic_divmod([-1] + [0] * (n - 1) + [1], den)
        if r:
            raise Refusal('internal: cyclotomic division')
        _PHI[n] = q
    return _PHI[n]


def candidates(d):
    """All n with phi(n) <= d (n <= 2 d^2 since phi(n) >= sqrt(n/2))."""
    if d < 1:
        return []
    ph = totients(2 * d * d)
    return [n for n in range(1, 2 * d * d + 1) if ph[n] <= d]


def _rev(r):
    return r[::-1]


def gcd_with_reversal(r):
    """(chain certificate or None, degree of gcd(r, r*))."""
    if deg(r) < 1:
        return None, 0
    ch = chain_cert(r, _rev(r))
    return ch, deg(trim(ch['S'][-1]))


def split(p):
    """(k, factors, cofactor, chain) with p = z^k * cofactor * prod Phi_n^m."""
    k = 0
    while p[k] == 0:
        k += 1
    r = p[k:]
    ch0, d = gcd_with_reversal(r)
    G = primitive(trim(ch0['S'][-1])) if d else [1]
    factors = []
    for n in candidates(d):
        f = phi_poly(n)
        if deg(f) > deg(G) or monic_divmod(G, f)[1]:
            continue
        m = 0
        while True:
            q, rem = monic_divmod(r, f)
            if rem:
                break
            r, m = q, m + 1
        if m == 0:
            raise Refusal('internal: Phi_%d divides gcd(r, r*) but not r' % n)
        factors.append((n, m))
    ch, d2 = gcd_with_reversal(r)
    for n in candidates(d2):                                  # completeness, as the checker sees it
        if deg(phi_poly(n)) <= deg(r) and not monic_divmod(r, phi_poly(n))[1]:
            raise Refusal('internal: cyclotomic factor left in cofactor')
    return k, factors, r, ch


def cyclotomic_cert(p):
    k, factors, r, ch = split(p)
    cert = {'kind': 'cyclotomic_part', 'p': p, 'monomial': k, 'factors': factors, 'cofactor': r,
            'gcd_chain': ch}
    return {'factors': factors, 'monomial': k, 'cofactor': r}, cert


@refusing
def cyclotomic_part(p):
    """EXACT {'factors': [(n, m)], 'monomial': k, 'cofactor': r} with
    p = z^k * r * prod Phi_n^m, n increasing, m >= 1, r(0) != 0 and r free of cyclotomic factors."""
    p = check_int_poly(p)
    value, cert = cyclotomic_cert(p)
    return Result('EXACT', value, cert)
