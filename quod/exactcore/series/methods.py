"""Proved tail bounds.  Every method returns (Iv value, certificate group) or raises Refusal.

ratio        |f(k+1)/f(k)| <= q < 1 for all k >= N0, proved by Sturm counts on q^2 V^2 - K^2 U^2;
             tail after N is at most |f(N)| / (1 - q)                      (d'Alembert / Knopp)
rational     f = P/Q with deg Q - deg P >= 2: Laurent expansion at infinity with an explicit
             remainder, each k^-j tail by Euler-Maclaurin with the remainder bound
             |R_m| <= 2 |B_2m| / (2m)! * |f^(2m-1)(N)|                       (DLMF 2.10.1)
alternating  (-1)^k P/Q with deg Q - deg P >= 1: pair terms, R(2j) - R(2j+1), then 'rational'
log_integral f = R(k) log(k)^L, positive and decreasing on [N0, oo) (proved), integral test
             int_N^oo f <= sum_{k>=N} f(k) <= f(N) + int_N^oo f, with c x^-s log^L x <= f <= C ...
"""
from fractions import Fraction
from math import comb

from ..core import Refusal
from ..real import count_real_roots
from .expr import padd, pcompose_affine, pmul, ptrim, pval, reduce_rat
from .interval import Iv, exp_iv, log_q

MAX_TERMS = 20000
MAX_LOG_TERMS = 16384


def to_int(p):
    p = ptrim(p)
    d = 1
    for c in p:
        d = d * Fraction(c).denominator // __import__('math').gcd(d, Fraction(c).denominator)
    return [int(c * d) for c in p]


def no_roots_from(p, N):
    """(True, certificate) if p has no real root in [N, oo)."""
    ip = to_int(p)
    if len(ip) <= 1:
        return bool(ip), None
    r = count_real_roots(ip, N, None)
    if r.status != 'EXACT':
        return False, None
    return r.value == 0, r.certificate


def positive_from(p, N, certs):
    ok, c = no_roots_from(p, N)
    if ok and pval(p, N) > 0:
        if c is not None:
            certs.append(c)
        return True
    return False


def fact(n):
    out = 1
    for i in range(2, n + 1):
        out *= i
    return out


def term(m, k, with_c=True):
    """Interval value of the monomial at the integer k; Refusal if undefined there."""
    q = pval(m.Q, k)
    if q == 0:
        raise Refusal('term undefined at k = %d (division by zero)' % k)
    v = Fraction(m.s) ** k * pval(m.P, k) / q
    for a, b, e in m.f:
        if a * k + b < 0:
            raise Refusal('term undefined at k = %d (factorial of a negative integer)' % k)
        v *= Fraction(fact(a * k + b)) ** e
    out = m.c * v if with_c else Iv(v)
    if m.al:
        out = out * exp_iv(m.al * k)
    if m.L:
        if k < 1 or (k == 1 and m.L < 0):
            raise Refusal('term undefined at k = %d (log)' % k)
        if k == 1:
            return Iv(0)
        out = out * log_q(k) ** m.L
    return out


# ---------- ratio test ----------

def ratio_polys(m):
    U = pmul(pcompose_affine(m.P, 1, 1), m.Q)
    V = pmul(m.P, pcompose_affine(m.Q, 1, 1))
    for a, b, e in m.f:
        F = [Fraction(1)]
        for t in range(1, a + 1):
            F = pmul(F, [Fraction(b + t), Fraction(a)])
        for _ in range(abs(e)):
            if e > 0:
                U = pmul(U, F)
            else:
                V = pmul(V, F)
    return U, V


def ratio_method(m, k0, share):
    if m.L:
        raise Refusal('log(k) factors together with factorials/exponentials are not supported')
    kap = Iv(m.s) * (exp_iv(m.al) if m.al else Iv(1))
    K = kap.mag()
    U, V = ratio_polys(m)
    du, dv = len(U) - 1, len(V) - 1
    if du > dv:
        raise Refusal('ratio test: |f(k+1)/f(k)| -> oo, the series diverges')
    lim = K * abs(U[-1] / V[-1]) if du == dv else Fraction(0)
    if lim >= 1:
        raise Refusal('ratio test inconclusive or divergent (limit ratio bound %s >= 1)' % float(lim))
    q = (lim + 1) / 2 if du == dv else Fraction(1, 2)
    W = padd(pmul([q * q], pmul(V, V)), pmul([K * K], pmul(U, U)), -1)
    N0 = max(k0, 1)
    for _ in range(30):
        certs = []
        ok = all(a * N0 + b >= 0 for a, b, _ in m.f)
        for X in (m.P, m.Q, V):
            good, c = no_roots_from(X, N0) if ok else (False, None)
            ok = ok and good
            if c is not None:
                certs.append(c)
        if ok and positive_from(W, N0, certs):
            break
        N0 = 2 * N0 + 1
    else:
        raise Refusal('could not prove the ratio bound')
    S, N = Iv(0), k0
    while N < N0:
        S, N = S + term(m, N), N + 1
    fN = term(m, N)
    while fN.mag() / (1 - q) > share:
        if N - k0 > MAX_TERMS:
            raise Refusal('ratio test: tail still too large after %d terms' % MAX_TERMS)
        S, N = S + fN, N + 1
        fN = term(m, N)
    T = fN.mag() / (1 - q)
    val = S + Iv(-T, T)
    return val, {'method': 'ratio', 'mono': m.to_dict(), 'k0': k0, 'N0': N0, 'N': N, 'q': q, 'K': K,
                 'certs': certs, 'partial': (S.lo, S.hi), 'T': T}


# ---------- Euler-Maclaurin for sum_{k>=N} k^-j ----------

_B = [Fraction(1)]


def bernoulli(n):
    while len(_B) <= n:
        m = len(_B)
        _B.append(-sum(comb(m + 1, j) * _B[j] for j in range(m)) / Fraction(m + 1))
    return _B[n]


def rising(j, n):
    out = 1
    for i in range(n):
        out *= j + i
    return out


def hurwitz_tail(j, N, m):
    """(centre, error) with |sum_{k>=N} k^-j - centre| <= error, j >= 2."""
    N = Fraction(N)
    c = N ** (1 - j) / (j - 1) + N ** (-j) / 2
    for s in range(1, m):
        c += bernoulli(2 * s) / fact(2 * s) * rising(j, 2 * s - 1) * N ** (-j - 2 * s + 1)
    err = 2 * abs(bernoulli(2 * m)) / fact(2 * m) * rising(j, 2 * m - 1) * N ** (-j - 2 * m + 1)
    return c, err


def laurent(P, Q, J):
    """e_0..e_{J-1}, H with P(x)/Q(x) = sum_i e_i x^-(s0+i) + x^-(s0+J) H(1/x)/Qt(1/x)."""
    Pt, Qt = list(reversed(P)), list(reversed(Q))
    e = []
    for i in range(J):
        acc = (Pt[i] if i < len(Pt) else 0) - sum(Qt[j] * e[i - j] for j in range(1, min(i, len(Qt) - 1) + 1))
        e.append(Fraction(acc) / Qt[0])
    diff = padd([Fraction(x) for x in Pt], pmul(Qt, e), -1)
    if any(diff[:J]):
        raise Refusal('internal: Laurent remainder')
    return e, diff[J:], Qt


def rational_tail(P, Q, n0, share):
    """Sum_{k >= n0} P(k)/Q(k) (deg Q - deg P >= 2): (partial, centre, err, data)."""
    P, Q = reduce_rat(P, Q)
    if not P:
        return Fraction(0), Fraction(0), Fraction(0), {'N': n0, 'J': 0, 'm': 0}
    s0 = len(Q) - len(P)
    if s0 < 2:
        raise Refusal('cannot prove convergence: terms decay only like 1/k^%d' % s0)
    Bq = 1 + max(abs(c / Q[-1]) for c in Q[:-1]) if len(Q) > 1 else Fraction(1)
    N, J, mm = max(n0, int(2 * Bq) + 2, 16), 24, 12
    for _ in range(8):
        e, H, Qt = laurent(P, Q, J)
        y = Fraction(1, N)
        Hb = sum(abs(h) * y ** i for i, h in enumerate(H))
        Qb = abs(Qt[0]) - sum(abs(Qt[i]) * y ** i for i in range(1, len(Qt)))
        if Qb > 0:
            centre, err = Fraction(0), Fraction(0)
            for i, ei in enumerate(e):
                if ei:
                    c, er = hurwitz_tail(s0 + i, N, mm)
                    centre, err = centre + ei * c, err + abs(ei) * er
            if Hb:
                c, er = hurwitz_tail(s0 + J, N, mm)
                err += Hb / Qb * (c + er)
            if 2 * err <= share:
                break
        N, J, mm = 2 * N, J + 16, mm + 8
    else:
        raise Refusal('Euler-Maclaurin tail did not reach the tolerance')
    partial = Fraction(0)
    for k in range(n0, N):
        q = pval(Q, k)
        if q == 0:
            raise Refusal('term undefined at k = %d (division by zero)' % k)
        partial += pval(P, k) / q
    return partial, centre, err, {'N': N, 'J': J, 'm': mm}


def rational_method(m, k0, share):
    sc = share / max(m.c.mag(), Fraction(1))
    partial, centre, err, d = rational_tail(m.P, m.Q, k0, sc)
    val = m.c * Iv(partial + centre - err, partial + centre + err)
    return val, {'method': 'rational', 'mono': m.to_dict(), 'k0': k0, 'partial': partial,
                 'centre': centre, 'err': err, **d}


def alternating_method(m, k0, share):
    P, Q = m.P, m.Q
    if len(Q) - len(P) < 1:
        raise Refusal('alternating terms do not tend to 0: the series diverges')
    M = k0 if k0 % 2 == 0 else k0 + 1
    head = Fraction(0)
    for k in range(k0, M):
        q = pval(Q, k)
        if q == 0:
            raise Refusal('term undefined at k = %d (division by zero)' % k)
        head += (-1) ** k * pval(P, k) / q
    P2 = padd(pmul(pcompose_affine(P, 2, 0), pcompose_affine(Q, 2, 1)),
              pmul(pcompose_affine(P, 2, 1), pcompose_affine(Q, 2, 0)), -1)
    Q2 = pmul(pcompose_affine(Q, 2, 0), pcompose_affine(Q, 2, 1))
    P2, Q2 = reduce_rat(P2, Q2)
    if P2 and len(Q2) - len(P2) < 2:
        raise Refusal('internal: paired terms do not decay like 1/j^2')
    sc = share / max(m.c.mag(), Fraction(1))
    partial, centre, err, d = rational_tail(P2, Q2, M // 2, sc)
    val = m.c * Iv(head + partial + centre - err, head + partial + centre + err)
    return val, {'method': 'alternating', 'mono': m.to_dict(), 'k0': k0, 'M': M, 'head': head,
                 'P2': P2, 'Q2': Q2, 'partial': partial, 'centre': centre, 'err': err, **d}


# ---------- integral test with log factors ----------

def pder(p):
    return ptrim([i * p[i] for i in range(1, len(p))])


def log_integral_bounds(s0, L, N):
    """(lo, hi) with lo <= int_N^oo x^-s0 log(x)^L dx <= hi."""
    ln = log_q(N)
    Nf = Fraction(N)
    if s0 >= 2 and L >= 0:
        I = Iv(0)
        for i in range(L + 1):
            I = I + ln ** (L - i) * Fraction(fact(L), fact(L - i) * (s0 - 1) ** (i + 1))
        I = I * Nf ** (1 - s0)
        return I.lo, I.hi
    if s0 >= 2:                                   # L < 0: log^L decreasing
        return Fraction(0), ln.lo ** L * Nf ** (1 - s0) / (s0 - 1)
    if s0 == 1 and L <= -2:                       # exact antiderivative -log^(L+1)/(L+1)
        return ln.hi ** (L + 1) / (-L - 1), ln.lo ** (L + 1) / (-L - 1)
    raise Refusal('internal: log integral case')


def log_method(m, k0, share):
    L, P, Q = m.L, list(m.P), list(m.Q)
    s0 = len(Q) - len(P)
    if not (s0 >= 2 or (s0 == 1 and L <= -2)):
        raise Refusal('cannot prove convergence of R(k) log(k)^%d with R ~ k^-%d' % (L, s0))
    sgn = 1 if P[-1] / Q[-1] > 0 else -1
    P = [sgn * c for c in P]
    xs = [Fraction(0)] * s0 + [Fraction(1)]
    A = pmul([Fraction(0), Fraction(1)], padd(pmul(pder(P), Q), pmul(P, pder(Q)), -1))
    B = pmul([Fraction(L)], pmul(P, Q))
    N0 = max(k0, 2)
    for _ in range(14):
        certs, lam = [], log_q(N0).lo
        G = padd(B, pmul([lam], A))
        if positive_from(P, N0, certs) and positive_from(Q, N0, certs) and \
                positive_from([-c for c in A], N0, certs) and positive_from([-c for c in G], N0, certs):
            break
        N0 *= 2
    else:
        raise Refusal('could not prove that the terms are positive and decreasing')
    S, N = Iv(0), k0
    while N < N0:
        S, N = S + term(m, N, False) * sgn, N + 1
    best = None
    while True:
        fN = term(m, N, False) * sgn
        ell = P[-1] / Q[-1]
        bnd = None
        for t in range(1, 48):
            eps = Fraction(1, 1 << t)
            cl, cu = ell * (1 - eps), ell * (1 + eps)
            cc = []
            if positive_from(padd(pmul(xs, P), pmul([cl], Q), -1), N, cc) and \
                    positive_from(padd(pmul([cu], Q), pmul(xs, P), -1), N, cc):
                bnd = (cl, cu, cc)
            else:
                break
        if bnd is not None:
            cl, cu, cc = bnd
            ilo, ihi = log_integral_bounds(s0, L, N)
            tail = Iv(max(fN.lo, cl * ilo), fN.hi + cu * ihi)
            val = (S + tail) * m.c * sgn
            best = val
            if val.width() <= share:
                g = {'method': 'log_integral', 'mono': m.to_dict(), 'k0': k0, 'sgn': sgn, 'N0': N0,
                     'lam': lam, 'N': N, 'cl': cl, 'cu': cu, 'certs': certs + cc,
                     'partial': (S.lo, S.hi), 'tail': (tail.lo, tail.hi)}
                return val, g
        if N >= MAX_LOG_TERMS:
            msg = 'log terms: tolerance not reached after %d terms' % N
            if best is not None:
                msg += '; best proved interval [%s, %s]' % (float(best.lo), float(best.hi))
            raise Refusal(msg)
        target = 2 * N                                       # double N, adding the terms
        while N < target:
            S, N = S + term(m, N, False) * sgn, N + 1
