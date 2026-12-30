"""Rigorous infinite sums: sum_{k >= k0} f(k) as a certified interval (see SOUNDNESS.md).

f is a string in k built from integers, + - * / ^, factorial, exp, log (and the constant e).
It is split into monomials c s^k e^(al k) P(k)/Q(k) prod (a k + b)!^e log(k)^L; each one is
summed by a method whose tail bound is proved (methods.py).  Anything else is refused: a
divergent series never gets a value.
"""
from fractions import Fraction

from ..core import Refusal, Result, refusing
from .expr import parse_term_guarded, pval, ptrim
from ..real import isolate_real_roots, refine_real_root
from .methods import to_int
from .interval import Iv, rnd_down, rnd_up
from .methods import alternating_method, log_method, ratio_method, rational_method


def _method(m):
    if m.f or m.al != 0 or abs(m.s) != 1:
        return ratio_method
    if m.L:
        if m.s != 1:
            raise Refusal('alternating terms with log(k) are not supported')
        return log_method
    return rational_method if m.s == 1 else alternating_method


def _integer_roots_from(P, k0):
    """Integer roots >= k0 of the nonzero rational polynomial P (exact isolation, then width < 1)."""
    ip = to_int(P)
    if len(ip) <= 1:
        return []
    r = isolate_real_roots(ip)
    if r.status != 'EXACT':
        raise Refusal('could not isolate the roots of a denominator')
    out = []
    for lo, hi in r.value:
        if hi < k0:
            continue
        if hi - lo >= 1:
            rr = refine_real_root(ip, lo, hi, Fraction(1, 2))
            if rr.status not in ('EXACT', 'BOUNDED'):
                raise Refusal('could not refine a root of a denominator')
            lo, hi = rr.value
        for k in range(max(k0, -(-lo.numerator // lo.denominator)), (hi.numerator // hi.denominator) + 1):
            if pval(P, k) == 0:
                out.append(k)
    return out


def _guard(kind, P, k0):
    P = ptrim(P)
    if kind == 'nz':
        bad = [0] if not P else _integer_roots_from(P, k0)
        if bad:
            raise Refusal('term undefined at k = %d (division by zero)' % bad[0])
    elif kind == 'ge':                     # affine a k + b with a >= 0: smallest at k0
        if pval(P, k0) < 0:
            raise Refusal('term undefined at k = %d (factorial of a negative integer)' % k0)
    elif kind == 'pos':
        if pval(P, k0) <= 0:
            raise Refusal('term undefined at k = %d (log of a non-positive number)' % k0)


@refusing
def series_sum(term, k0=0, tol=Fraction(1, 10 ** 20)):
    """BOUNDED [lo, hi] containing sum_{k >= k0} term(k), hi - lo <= tol."""
    if not isinstance(k0, int) or isinstance(k0, bool) or not 0 <= k0 <= 10 ** 6:
        raise Refusal('k0 must be an integer in 0..10^6')
    tol = Fraction(tol)
    if tol <= 0:
        raise Refusal('tol must be positive')
    monos, guards = parse_term_guarded(term)
    for kind, P in guards:
        _guard(kind, P, k0)
    total, groups = Iv(0), []
    share = tol / (4 * max(len(monos), 1))
    for m in monos:
        val, g = _method(m)(m, k0, share)
        total = total + val
        groups.append(g)
    prec = tol.denominator.bit_length() + 48
    margin = tol / 64                                      # room for the checker's own rounding
    lo, hi = rnd_down(total.lo - margin, prec), rnd_up(total.hi + margin, prec)
    if hi - lo > tol:
        raise Refusal('tolerance not reached; best proved interval [%s, %s]' % (float(lo), float(hi)))
    cert = {'kind': 'series', 'term': term, 'k0': k0, 'groups': groups, 'interval': (lo, hi)}
    return Result('BOUNDED', (lo, hi), cert)


__all__ = ['series_sum']
