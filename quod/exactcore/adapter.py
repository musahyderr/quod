"""Thin adapter from the proposed .flk operators (INTEGRATION.md) to the exact core.

The engine turns `e` into exact rational coefficients in x (lowest degree first) and calls
    call(name, coeffs, *args)
which returns a dict in Quod's terms:
    {'level': 'EXACT' | 'BOUNDED' | 'INCONCLUSIVE' | 'ERROR',
     'value': ..., 'reason': str | None, 'certificate': dict | None}
INCONCLUSIVE = the core refused (no answer, never a guess); ERROR = the call itself is malformed.
With verify=True (default) every certificate is replayed before the answer is released;
a failed replay is INCONCLUSIVE.
"""
from fractions import Fraction
from math import lcm

from . import (check_certificate, count_real_roots, count_roots_in_box, count_unit_circle,
               isolate_complex_roots, isolate_real_roots, mahler_measure, refine_real_root)
from .cyclo import cyclotomic_part
from .salem import classify, power_sums, trace_poly

DEFAULT_WIDTH = Fraction(1, 10 ** 15)
DEFAULT_TOL = Fraction(1, 10 ** 12)


class ArgError(Exception):
    pass


def _rat(v, what):
    if isinstance(v, bool) or not isinstance(v, (int, Fraction)):
        raise ArgError('%s must be an exact rational, got %r' % (what, v))
    return Fraction(v)


def _end(v, what):
    if v in ('inf', '-inf', None):
        return None if v is None else v
    return _rat(v, what)


def _poly(coeffs):
    """Integer coefficients with the same roots, and the positive scale L (int poly = L * p)."""
    if not isinstance(coeffs, (list, tuple)) or not coeffs:
        raise ArgError('coefficients must be a non-empty list')
    c = [_rat(x, 'coefficient') for x in coeffs]
    L = lcm(*(x.denominator for x in c))
    return [int(x * L) for x in c], L


def _out(res, verify, value=None):
    if res.status == 'REFUSED':
        return {'level': 'INCONCLUSIVE', 'value': None, 'reason': 'refused: ' + res.reason, 'certificate': None}
    if verify and not check_certificate(res.certificate):
        return {'level': 'INCONCLUSIVE', 'value': None, 'reason': 'certificate failed replay',
                'certificate': res.certificate}
    return {'level': res.status, 'value': res.value if value is None else value, 'reason': None,
            'certificate': res.certificate}


def op_countroots(c, lo='-inf', hi='inf', verify=True, multiplicity=False):
    p, _ = _poly(c)
    a, b = _end(lo, 'lo'), _end(hi, 'hi')
    if a == 'inf' or b == '-inf':
        raise ArgError('lo may be -inf and hi may be inf, not the other way round')
    a = None if a == '-inf' else a
    b = None if b == 'inf' else b
    return _out(count_real_roots(p, a, b, multiplicity=multiplicity), verify)


def op_countroots_mult(c, lo='-inf', hi='inf', verify=True):
    return op_countroots(c, lo, hi, verify, multiplicity=True)


def op_unitcircle(c, verify=True):
    p, _ = _poly(c)
    r = count_unit_circle(p)
    v = None if r.status == 'REFUSED' else [r.value['inside'], r.value['on'], r.value['outside']]
    return _out(r, verify, v)


def op_realroots(c, width=DEFAULT_WIDTH, verify=True):
    """Every distinct real root, ascending, as [lo, hi] of width <= width (lo == hi: exact)."""
    p, _ = _poly(c)
    width = _rat(width, 'width')
    if width <= 0:
        raise ArgError('width must be positive')
    iso = isolate_real_roots(p)
    if iso.status == 'REFUSED' or (verify and not check_certificate(iso.certificate)):
        return _out(iso, verify)
    out, certs, level = [], [iso.certificate], 'EXACT'
    for lo, hi in iso.value:
        if lo == hi or hi - lo <= width:
            out.append((lo, hi))
            level = level if lo == hi else 'BOUNDED'
            continue
        r = refine_real_root(p, lo, hi, width)
        o = _out(r, verify)
        if o['level'] == 'INCONCLUSIVE':
            return o
        out.append(r.value)
        certs.append(r.certificate)
        if r.value[0] != r.value[1]:
            level = 'BOUNDED'
    return {'level': level, 'value': out, 'reason': None, 'certificate': {'kind': 'bundle', 'format': 'quod-exactcore/1', 'parts': certs}}


def op_maxrealroot(c, width=DEFAULT_WIDTH, verify=True):
    o = op_realroots(c, width, verify)
    if o['level'] in ('EXACT', 'BOUNDED'):
        if not o['value']:
            return {'level': 'INCONCLUSIVE', 'value': None, 'reason': 'refused: no real root',
                    'certificate': o['certificate']}
        lo, hi = o['value'][-1]
        o = dict(o, value=(lo, hi), level='EXACT' if lo == hi else 'BOUNDED')
    return o


def op_complexroots(c, radius=None, verify=True):
    p, _ = _poly(c)
    if radius is not None and _rat(radius, 'radius') <= 0:
        raise ArgError('radius must be positive')
    return _out(isolate_complex_roots(p, radius), verify)


def op_boxroots(c, x0, x1, y0, y1, verify=True):
    p, _ = _poly(c)
    box = tuple(_rat(v, 'box corner') for v in (x0, x1, y0, y1))
    if not (box[0] < box[1] and box[2] < box[3]):
        raise ArgError('box needs x0 < x1 and y0 < y1')
    return _out(count_roots_in_box(p, box), verify)


def op_mahler(c, tol=DEFAULT_TOL, verify=True):
    p, L = _poly(c)
    tol = _rat(tol, 'tol')
    if tol <= 0:
        raise ArgError('tol must be positive')
    r = mahler_measure(p, tol * L)                 # M(L p) = L M(p)
    o = _out(r, verify)
    if o['level'] == 'BOUNDED':
        o['value'] = (r.value[0] / L, r.value[1] / L)
        o['scale'] = L
    elif o['level'] == 'EXACT':                   # p = c z^k prod Phi_n^m: M = |c| exactly
        o['value'] = r.value[0] / L
        o['scale'] = L
    return o


def op_cyclotomic(c, verify=True):
    p, L = _poly(c)
    r = cyclotomic_part(p)
    o = _out(r, verify)
    if o['level'] == 'EXACT':
        v = dict(r.value)
        v['cofactor'] = [x if L == 1 else Fraction(x, L) for x in v['cofactor']]
        o['value'] = v
        o['scale'] = L
    return o


def op_tracepoly(c, verify=True):
    p, L = _poly(c)
    r = trace_poly(p)
    o = _out(r, verify)
    if o['level'] == 'EXACT':                     # T is linear in p: T(p / L) = T(p) / L
        o['value'] = [x if L == 1 else Fraction(x, L) for x in r.value]
        o['scale'] = L
    return o


def op_classify(c, width=Fraction(1, 10 ** 30), verify=True):
    p, L = _poly(c)
    width = _rat(width, 'width')
    if width <= 0:
        raise ArgError('width must be positive')
    return _out(classify(p, width), verify)          # L > 1 is never monic: refused (INCONCLUSIVE)


def op_powersums(c, k, verify=True):
    p, L = _poly(c)
    if not isinstance(k, int) or isinstance(k, bool):
        raise ArgError('k must be an integer')
    return _out(power_sums(p, k), verify)            # roots of L p equal the roots of p


def op_series(term, k0=0, tol=None, verify=True):
    """sum_{k >= k0} term(k) as a certified interval; `term` is a string in k."""
    from .series import series_sum
    if not isinstance(term, str):
        raise ArgError('series: the term must be a string in k')
    tol = Fraction(1, 10 ** 20) if tol is None else _rat(tol, 'tol')
    return _out(series_sum(term, k0, tol), verify)


OPERATORS = {
    'countroots': op_countroots, 'countroots_mult': op_countroots_mult, 'unitcircle': op_unitcircle,
    'realroots': op_realroots, 'maxrealroot': op_maxrealroot, 'complexroots': op_complexroots,
    'boxroots': op_boxroots, 'mahler': op_mahler, 'cyclotomic': op_cyclotomic,
    'tracepoly': op_tracepoly, 'classify': op_classify, 'powersums': op_powersums,
    'series': op_series,
}


def call(name, coeffs, *args, verify=True):
    """Run operator `name`; never raises for bad input (returns level ERROR instead)."""
    if name not in OPERATORS:
        return {'level': 'ERROR', 'value': None, 'reason': 'unknown operator %r' % name, 'certificate': None}
    try:
        return OPERATORS[name](coeffs, *args, verify=verify)
    except ArgError as e:
        return {'level': 'ERROR', 'value': None, 'reason': str(e), 'certificate': None}
    except TypeError as e:
        return {'level': 'ERROR', 'value': None, 'reason': 'wrong arguments: %s' % e, 'certificate': None}
