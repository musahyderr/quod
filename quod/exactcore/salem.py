"""Salem toolkit: trace polynomials, Salem/Pisot classification, power sums.

classify(p), p monic in Z[z]:  p = z^k * C * r with C a product of cyclotomic polynomials and r
cyclotomic-free (cyclotomic_part).  If k = 0 and r has exactly one root outside the unit circle,
then r is irreducible (Kronecker: a monic integer factor with no root outside and nonzero constant
term is cyclotomic), so r is the minimal polynomial of that root alpha, which is real; if alpha > 1
it is a Pisot number (no root of r on the circle) or a Salem number (some root on it).
See SOUNDNESS.md.
"""
from fractions import Fraction

from .circle import count_unit_circle, trace_poly as _dickson_trace
from .core import Refusal, Result, check_int_poly, deg, refusing, trim
from .cplx import certified_discs, disc_center
from .cyclo import cyclotomic_cert
from .real import count_real_roots, refine_real_root, tower
from .core import div_exact, primitive

CLASSES = ('CYCLOTOMIC', 'SALEM', 'PISOT', 'NEITHER')


def _trace(p):
    if deg(p) % 2 or p != p[::-1]:
        raise Refusal('trace_poly needs a reciprocal (palindromic) polynomial of even degree')
    return _dickson_trace(p) if deg(p) else p[:]


@refusing
def trace_poly(p):
    """EXACT T with p(z) = z^n T(z + 1/z), for palindromic p of degree 2n."""
    p = check_int_poly(p)
    T = _trace(p)
    return Result('EXACT', T, {'kind': 'trace', 'p': p, 'T': T})


def _need(res, what):
    if res.status == 'REFUSED':
        raise Refusal('%s refused: %s' % (what, res.reason))
    return res


@refusing
def classify(p, width=Fraction(1, 10 ** 30)):
    """EXACT {'class', 'cyclotomic', 'monomial', 'cofactor', 'counts', 'number', 'degree'}.

    class: CYCLOTOMIC (p is a product of cyclotomic polynomials), SALEM / PISOT (p = cyclotomic
    product * minimal polynomial of a Salem / Pisot number tau; 'number' is a certified interval
    of width <= width around tau), NEITHER otherwise.  p must be monic with integer coefficients."""
    p = check_int_poly(p)
    width = Fraction(width)
    if p[-1] != 1 or deg(p) < 1:
        raise Refusal('classify needs a monic integer polynomial of degree >= 1')
    if width <= 0:
        raise Refusal('width must be positive')
    cv, cyc = cyclotomic_cert(p)
    k, r = cv['monomial'], cv['cofactor']
    value = {'class': 'NEITHER', 'cyclotomic': cv['factors'], 'monomial': k, 'cofactor': r,
             'counts': None, 'number': None, 'degree': deg(r)}
    cert = {'kind': 'classify', 'p': p, 'cyclotomic': cyc, 'unit_circle': None, 'real_count': None,
            'enclosure': None, 'trace': None, 'trace_counts': None}
    if k == 0 and deg(r) == 0:
        value['class'] = 'CYCLOTOMIC'
    elif k == 0:
        uc = _need(count_unit_circle(r), 'unit circle count')
        cert['unit_circle'], value['counts'] = uc.certificate, uc.value
        out, on = uc.value['outside'], uc.value['on']
        if out == 0:
            raise Refusal('internal: cyclotomic-free monic factor with no root outside (Kronecker)')
        if out == 1:
            rc = _need(count_real_roots(r, 1, None), 'real count')
            cert['real_count'] = rc.certificate
            if rc.value == 1:                                   # the root outside is > 1
                value['class'] = 'PISOT' if on == 0 else 'SALEM'
                B = 1 + max(abs(c) for c in r)                  # Cauchy bound: all roots < B
                enc = _need(refine_real_root(r, 1, B, width), 'refinement')
                cert['enclosure'], value['number'] = enc.certificate, enc.value
                if value['class'] == 'SALEM':
                    _salem_cross_check(r, uc.value, cert)
            elif rc.value != 0:
                raise Refusal('internal: more than one real root > 1 with one root outside')
    cert['class'], cert['number'] = value['class'], value['number']
    return Result('EXACT', value, cert)


def _salem_cross_check(r, counts, cert):
    """Independent consequences of the Salem case: r palindromic of even degree 2n >= 4, one root
    inside, 2n - 2 on the circle; its trace polynomial has one root > 2 and n - 1 in (-2, 2)."""
    n2 = deg(r)
    if r != r[::-1] or n2 % 2 or n2 < 4 or counts['inside'] != 1 or counts['on'] != n2 - 2:
        raise Refusal('internal disagreement: Salem cofactor is not reciprocal of the expected shape')
    T = _trace(r)
    big = _need(count_real_roots(T, 2, None), 'trace count')
    mid = _need(count_real_roots(T, -2, 2), 'trace count')
    if big.value != 1 or mid.value != n2 // 2 - 1:
        raise Refusal('internal disagreement: trace polynomial roots')
    cert['trace'] = {'kind': 'trace', 'p': r, 'T': T}
    cert['trace_counts'] = [big.certificate, mid.certificate]


def _newton(p, k):
    n, an = deg(p), p[-1]
    c = [Fraction(p[n - j], an) if j <= n else Fraction(0) for j in range(k + 1)]
    S = [None]
    for m in range(1, k + 1):
        s = -m * c[m] - sum(c[j] * S[m - j] for j in range(1, m))
        S.append(s)
    return [int(s) if s.denominator == 1 else s for s in S[1:]]


CROSS_CHECK_MAX = 30


def _cross_check(p, S):
    """|S_m - sum c^m| <= sum m r (|c| + r)^(m-1) over certified discs (c, r) of every root, with
    multiplicity (tower factors P_j / P_{j+1}); m <= CROSS_CHECK_MAX."""
    levels = tower(p)
    discs = []
    for j, (P, _, _) in enumerate(levels):
        nxt = levels[j + 1][0] if j + 1 < len(levels) else [1]
        Q = primitive(div_exact(P, nxt))
        discs += certified_discs(Q, Fraction(1, 2 ** 64)) if deg(Q) >= 1 else []
    cs = []
    for d in discs:
        cr, ci, rad = disc_center(d)
        cs.append((cr, ci, rad, abs(cr) + abs(ci) + rad))
    pw = [(Fraction(1), Fraction(0))] * len(cs)
    for m in range(1, min(len(S), CROSS_CHECK_MAX) + 1):
        sr = si = err = Fraction(0)
        for i, (cr, ci, rad, A) in enumerate(cs):
            a, b = pw[i]
            a, b = a * cr - b * ci, a * ci + b * cr
            pw[i] = (a, b)
            sr, si, err = sr + a, si + b, err + m * rad * A ** (m - 1)
        if abs(S[m - 1] - sr) > err or abs(si) > err:
            raise Refusal('internal disagreement: Newton power sum %d vs certified roots' % m)


@refusing
def power_sums(p, k):
    """EXACT [S_1, ..., S_k], S_m = sum of alpha^m over the roots with multiplicity (Newton's
    identities); ints for monic p, Fractions otherwise.  Cross-checked against certified root
    discs for m <= 30."""
    p = check_int_poly(p)
    if not isinstance(k, int) or isinstance(k, bool) or not 1 <= k <= 10000:
        raise Refusal('k must be an integer in 1..10000')
    S = _newton(p, k)
    if deg(p) >= 1:
        _cross_check(p, S)
    return Result('EXACT', S, {'kind': 'power_sums', 'p': p, 'sums': S})


