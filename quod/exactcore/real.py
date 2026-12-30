"""Real roots: square-free part, Sturm counts, Descartes/VCA isolation, interval Newton refinement."""
from fractions import Fraction

from .ball import Ball, horner, interval_ball, sign_fast
from .core import (INF, NINF, Refusal, Result, build_chain, chain_variations, check_int_poly,
                   compose_affine, deg, deriv, div_exact, divided_chain, primitive, refusing,
                   root_bound_pow2, sign, sign_at, taylor_shift1, trim, value_at, variations)

MAX_VCA_DEPTH = 3000


def chain_cert(A, B):
    S, steps = build_chain(A, B)
    return {'A': trim(A), 'B': trim(B), 'S': S, 'steps': steps}


def sturm_data(p):
    """Chain of (p, p'); its gcd; Sturm sequence T of the square-free part q = T[0]."""
    ch = chain_cert(p, deriv(p))
    T = divided_chain(ch['S'])
    return ch, T


def tower(p):
    """P0 = p, P_{j+1} = primitive gcd(P_j, P_j'); a root of multiplicity m lies in P_0..P_{m-1}."""
    out, P = [], trim(p)
    while deg(P) >= 1:
        ch, T = sturm_data(P)
        out.append((P, ch, T))
        P = primitive(ch['S'][-1])
    return out


def _pt(x):
    if x is None or x in (INF, NINF):
        return x
    return Fraction(x)


def _distinct_closed(T, a, b):
    """Distinct roots of T[0] in [a, b] (a, b rational or +-inf), T a Sturm sequence of square-free T[0]."""
    n = chain_variations(T, a) - chain_variations(T, b)
    if a not in (INF, NINF) and sign_at(T[0], a) == 0:
        n += 1
    return n


# ---------- Descartes / VCA ----------

def _descartes01(P):
    """Sign variations bounding the roots of P in the open interval (0, 1)."""
    return variations(taylor_shift1(trim(P[::-1])))


def vca(q, a, b):
    """Isolate the roots of square-free integer q in the open interval (a, b); q(a), q(b) != 0.

    Returns sorted list of (lo, hi): lo == hi an exact rational root, else an open interval
    with exactly one root (Descartes count 1)."""
    a, b = Fraction(a), Fraction(b)
    w = b - a
    P0 = compose_affine(q, a, w)
    out, stack = [], [(P0, 0, 0)]
    while stack:
        P, k, c = stack.pop()
        v = _descartes01(P)
        if v == 0:
            continue
        if v == 1:
            out.append((a + w * Fraction(c, 2 ** k), a + w * Fraction(c + 1, 2 ** k)))
            continue
        if k >= MAX_VCA_DEPTH:
            raise Refusal('real roots too close to separate within %d bisections' % MAX_VCA_DEPTH)
        n = len(P) - 1
        PL = [P[i] << (n - i) for i in range(n + 1)]       # 2^n P(x/2)
        PR = taylor_shift1(PL)                              # 2^n P((x+1)/2)
        if PR[0] == 0:
            r = a + w * Fraction(2 * c + 1, 2 ** (k + 1))
            out.append((r, r))
        stack.append((PL, k + 1, 2 * c))
        stack.append((PR, k + 1, 2 * c + 1))
    return sorted(out)


def _strip_rational_root(q, r):
    """Divide out (den*x - num) if r is a root of q."""
    r = Fraction(r)
    if sign_at(q, r) != 0:
        return q, False
    return div_exact(q, [-r.numerator, r.denominator]), True


def _clean_ends(q, lo, hi):
    """Shrink an open interval with exactly one (simple) root so that no endpoint is a root."""
    dq = deriv(q)
    while lo < hi and (sign_at(q, lo) == 0 or sign_at(q, hi) == 0):
        m = (lo + hi) / 2
        s = sign_at(q, m)
        if s == 0:
            return (m, m)
        s_lo = sign_at(q, lo) or sign_at(dq, lo)          # sign just right of lo
        if s != s_lo:
            hi = m
        else:
            lo = m
    return (lo, hi)


# ---------- public API ----------

@refusing
def squarefree_part(p):
    """Square-free part q of p (primitive, positive leading coefficient): same roots, all simple."""
    p = check_int_poly(p)
    if deg(p) == 0:
        return Result('EXACT', [1], {'kind': 'squarefree', 'p': p, 'q': [1]})
    ch, T = sturm_data(p)
    q = primitive(T[0])
    return Result('EXACT', q, {'kind': 'squarefree', 'p': p, 'chain': ch, 'q': q})


@refusing
def count_real_roots(p, a=None, b=None, multiplicity=False):
    """Number of real roots of p in the closed interval [a, b] (None = -inf / +inf).

    Distinct roots by default; with multiplicity=True each root counts with its multiplicity.
    Sturm count, cross-checked against Descartes/VCA isolation; disagreement is a refusal."""
    p = check_int_poly(p)
    a = NINF if a is None else _pt(a)
    b = INF if b is None else _pt(b)
    if a != NINF and b != INF and a > b:
        raise Refusal('empty interval: a > b')
    if a == INF or b == NINF:
        raise Refusal('interval endpoints must be finite rationals or None')
    levels = tower(p) if multiplicity else tower(p)[:1]
    total, counts = 0, []
    for P, ch, T in levels:
        n = _distinct_closed(T, a, b)
        # independent cross-check: Descartes isolation on the same interval
        q = primitive(T[0])
        B = root_bound_pow2(q)
        lo = -B if a == NINF else max(a, Fraction(-B))
        hi = B if b == INF else min(b, Fraction(B))
        m = 0
        if lo <= hi:
            for e in {lo, hi}:
                q, hit = _strip_rational_root(q, e)
                m += hit
            if lo < hi and deg(q) >= 1:
                m += len(vca(q, lo, hi))
        if m != n:
            raise Refusal('internal disagreement: Sturm %d vs Descartes %d' % (n, m))
        counts.append(n)
        total += n
    cert = {'kind': 'real_count', 'p': p, 'a': a, 'b': b, 'multiplicity': bool(multiplicity),
            'tower': [ch for _, ch, _ in levels], 'counts': counts, 'count': total}
    return Result('EXACT', total, cert)


@refusing
def isolate_real_roots(p):
    """Disjoint isolating intervals, sorted: (r, r) for an exact rational root, else an open (lo, hi)
    containing exactly one real root.  Distinct roots of p (multiplicities ignored)."""
    p = check_int_poly(p)
    if deg(p) == 0:
        return Result('EXACT', [], {'kind': 'real_isolation', 'p': p, 'roots': []})
    ch, T = sturm_data(p)
    q = primitive(T[0])
    B = root_bound_pow2(p)  # replay checks dominance for the original polynomial
    roots = [_clean_ends(q, lo, hi) for lo, hi in vca(q, -B, B)]
    n = chain_variations(T, -B) - chain_variations(T, B)
    if n != len(roots):
        raise Refusal('internal disagreement: Sturm %d vs Descartes %d' % (n, len(roots)))
    cert = {'kind': 'real_isolation', 'p': p, 'chain': ch, 'bound': B, 'roots': roots}
    return Result('EXACT', roots, cert)


def _round_down(x, prec):
    return Fraction((x * 2 ** prec).__floor__(), 2 ** prec)


def _round_up(x, prec):
    return Fraction((x * 2 ** prec).__ceil__(), 2 ** prec)


@refusing
def refine_real_root(p, lo, hi, width):
    """Shrink [lo, hi], which must contain exactly one real root of p, to width <= width.

    Interval Newton steps (outward-rounded Fraction intervals) with bisection fallback.
    BOUNDED: the root lies in the returned closed interval [lo', hi']."""
    p = check_int_poly(p)
    lo0, hi0, width = Fraction(lo), Fraction(hi), Fraction(width)
    if width <= 0 or lo0 > hi0:
        raise Refusal('need lo <= hi and width > 0')
    ch, T = sturm_data(p)
    q = primitive(T[0])
    if _distinct_closed(T, lo0, hi0) != 1:
        raise Refusal('[lo, hi] does not contain exactly one real root')
    for e in (lo0, hi0):
        if sign_at(q, e) == 0:
            return Result('BOUNDED', (e, e), {'kind': 'real_enclosure', 'p': p, 'chain': ch,
                                              'given': (lo0, hi0), 'enclosure': (e, e)})
    lo, hi = lo0, hi0
    sgn = lambda x: sign_fast(q, x, sign_at)              # ball sign, exact fallback
    s_lo = sgn(lo)
    dq = deriv(q)
    prec = max(64, width.denominator.bit_length() + 32)
    for _ in range(100000):
        if hi - lo <= width:
            break
        m = (lo + hi) / 2
        sm = sgn(m)
        if sm == 0:
            lo = hi = m
            break
        bp = max(96, (hi - lo).denominator.bit_length() + 64)
        d = horner(dq, interval_ball(lo, hi, bp), bp)       # q'(X) enclosure (ball)
        dl, dh = d.lower(), d.upper()
        done = False
        if dl > 0 or dh < 0:                      # interval Newton N(X) = m - q(m)/q'(X)
            qb = horner(q, Ball.exact(m, bp), bp)   # q(m) enclosure (ball)
            cands = [qv / dv for qv in (qb.lower(), qb.upper()) for dv in (dl, dh)]
            nlo = max(lo, _round_down(m - max(cands), prec))
            nhi = min(hi, _round_up(m - min(cands), prec))
            if nlo < nhi and (nhi - nlo) * 2 <= hi - lo and sgn(nlo) == s_lo and sgn(nhi) == -s_lo:
                lo, hi, done = nlo, nhi, True
        if not done:
            if sm == s_lo:
                lo = m
            else:
                hi = m
    else:
        raise Refusal('refinement did not converge')
    cert = {'kind': 'real_enclosure', 'p': p, 'chain': ch, 'given': (lo0, hi0), 'enclosure': (lo, hi)}
    return Result('BOUNDED', (lo, hi), cert)
