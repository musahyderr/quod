"""Complex roots: exact box counts (argument principle via Cauchy indices), box-splitting
isolation, Pellet-certified discs, and certified Mahler measure intervals.

Floats are used only to *guess* root positions (Aberth iteration).  Every claim is
then proved in exact integer arithmetic; a failed proof is a refusal.
"""
import cmath
import math
from fractions import Fraction
from math import isqrt

from .core import (Refusal, Result, chain_variations, check_int_poly, deg, div_exact, primitive,
                   refusing, trim)
from .real import _distinct_closed, chain_cert, sturm_data, tower
from .graeffe import graeffe_bounds
from .cyclo import cyclotomic_cert

GRAEFFE_CROSS_STEPS = 6

ROTATIONS = range(9)
SPLITS = [(Fraction(1, 2), Fraction(1, 2)), (Fraction(5, 11), Fraction(6, 13)),
          (Fraction(7, 12), Fraction(5, 9)), (Fraction(3, 7), Fraction(4, 7))]


# ---------- exact box counting ----------

def edge_poly(p, zs, d):
    """Real and imaginary coefficient lists (Fractions) of t -> p(zs + d t)."""
    n = deg(p)
    cr, ci = [Fraction(c) for c in p], [Fraction(0)] * (n + 1)
    xr, xi = zs
    for i in range(n):
        for j in range(n - 1, i - 1, -1):
            ar, ai = cr[j + 1], ci[j + 1]
            cr[j] += xr * ar - xi * ai
            ci[j] += xr * ai + xi * ar
    pr, pi = Fraction(1), Fraction(0)
    for k in range(n + 1):
        cr[k], ci[k] = cr[k] * pr - ci[k] * pi, cr[k] * pi + ci[k] * pr
        pr, pi = pr * d[0] - pi * d[1], pr * d[1] + pi * d[0]
    return cr, ci


def clear_den(c):
    L = 1
    for x in c:
        L = L * x.denominator // math.gcd(L, x.denominator)
    return trim([int(x * L) for x in c])


def box_corners(box):
    x0, x1, y0, y1 = (Fraction(v) for v in box)
    if not (x0 < x1 and y0 < y1):
        raise Refusal('box must satisfy x0 < x1 and y0 < y1')
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def _box_count(p, box):
    cs = box_corners(box)
    raw = []
    for i in range(4):
        zs, ze = cs[i], cs[(i + 1) % 4]
        raw.append(edge_poly(p, zs, (ze[0] - zs[0], ze[1] - zs[1])))
    vals = [(cr[0], ci[0]) for cr, ci in raw]
    if any(u == 0 and v == 0 for u, v in vals):
        raise Refusal('root at a box corner')
    k = next((k for k in ROTATIONS if all(u - k * v != 0 and k * u + v != 0 for u, v in vals)), None)
    if k is None:
        raise Refusal('internal: no admissible rotation')
    total, edges = 0, []
    for cr, ci in raw:
        U = clear_den([a - k * b for a, b in zip(cr, ci)])
        V = clear_den([k * a + b for a, b in zip(cr, ci)])
        e = {'U': U, 'V': V}
        if V:
            ch = chain_cert(U, V)
            G = ch['S'][-1]
            e['chain'] = ch
            ind = chain_variations(ch['S'], 0) - chain_variations(ch['S'], 1)
        else:
            G, ind = U, 0
        if deg(G) >= 1:
            gch, T = sturm_data(G)
            if _distinct_closed(T, 0, 1):
                raise Refusal('root on a box edge')
            e['gchain'] = gch
        total += ind
        edges.append(e)
    if total % 2 or total > 0:
        raise Refusal('internal: invalid winding number')
    return -total // 2, {'rotation': k, 'edges': edges}


@refusing
def count_roots_in_box(p, box):
    """Roots of p (with multiplicity) in the open box x0 < Re z < x1, y0 < Im z < y1.

    Refuses when a root lies on the boundary (no guess is made about boundary roots)."""
    p = check_int_poly(p)
    n, data = _box_count(p, box)
    cert = {'kind': 'box_count', 'p': p, 'box': tuple(Fraction(v) for v in box), 'count': n}
    cert.update(data)
    return Result('EXACT', n, cert)


@refusing
def isolate_roots_in_box(p, box, max_boxes=2000):
    """Boxes each containing exactly one distinct root of p, covering all roots in `box`,
    by recursive splitting; a split line through a root is moved; refusal if none works."""
    p = check_int_poly(p)
    box = tuple(Fraction(v) for v in box)
    if deg(p) == 0:
        box_corners(box)
        return Result('EXACT', [], dict(kind='box_isolation', p=p, box=box, boxes=[]))
    ch, T = sturm_data(p)
    q = primitive(T[0])
    n, _ = _box_count(q, box)
    work, out, made = [(tuple(Fraction(v) for v in box), n)], [], 0
    while work:
        bx, c = work.pop()
        if c == 0:
            continue
        if c == 1:
            out.append(bx)
            continue
        x0, x1, y0, y1 = bx
        for rx, ry in SPLITS:
            xm, ym = x0 + (x1 - x0) * rx, y0 + (y1 - y0) * ry
            kids = [(x0, xm, y0, ym), (xm, x1, y0, ym), (x0, xm, ym, y1), (xm, x1, ym, y1)]
            try:
                cnt = [_box_count(q, b)[0] for b in kids]
            except Refusal as e:
                if 'edge' in str(e) or 'corner' in str(e):
                    continue
                raise
            break
        else:
            raise Refusal('every candidate split line meets a root')
        if sum(cnt) != c:
            raise Refusal('internal: child counts do not add up')
        made += 4
        if made > max_boxes:
            raise Refusal('roots too close to separate within %d boxes' % max_boxes)
        work.extend((b, m) for b, m in zip(kids, cnt) if m)
    out.sort()
    cert = {'kind': 'box_isolation', 'p': p, 'chain': ch, 'q': q, 'box': tuple(Fraction(v) for v in box),
            'boxes': out}
    return Result('EXACT', out, cert)


# ---------- Pellet-certified discs ----------

def gauss_shift(p, X, Y, D):
    """Gaussian-integer coefficients of P(u) = D^n p((X + iY + u) / D)."""
    n = deg(p)
    hr, hi = [p[n]], [0]
    pw = 1
    for j in range(n - 1, -1, -1):
        pw *= D
        nr, ni = [0] * (len(hr) + 1), [0] * (len(hr) + 1)
        for k in range(len(hr)):
            a, b = hr[k], hi[k]
            nr[k] += a * X - b * Y
            ni[k] += a * Y + b * X
            nr[k + 1] += a
            ni[k + 1] += b
        nr[0] += p[j] * pw
        hr, hi = nr, ni
    return hr, hi


def abs_ub(a, b):
    N = a * a + b * b
    s = isqrt(N)
    return s if s * s == N else s + 1


def abs_lb(a, b):
    return isqrt(a * a + b * b)


def pellet_one(hr, hi, S, T):
    """True iff |P_1| s > sum_{k != 1} |P_k| s^k, s = S/T (proves exactly one root in |u| < s)."""
    n = len(hr) - 1
    lhs = abs_lb(hr[1], hi[1]) * S * T ** (n - 1)
    rhs = sum(abs_ub(hr[k], hi[k]) * S ** k * T ** (n - k) for k in range(n + 1) if k != 1)
    return lhs > rhs


def _try_disc(q, X, Y, D, cap=None):
    hr, hi = gauss_shift(q, X, Y, D)
    lb1 = abs_lb(hr[1], hi[1])
    if lb1 == 0:
        return None, hr, hi
    ub0 = abs_ub(hr[0], hi[0])
    if ub0:
        t0 = ub0.bit_length() - lb1.bit_length() + 1
    else:
        # exact root at the centre: make each |P_k| s^(k-1) <= |P_1| 2^-k
        t0 = min(((lb1.bit_length() - 1 - abs_ub(hr[k], hi[k]).bit_length() - k) // (k - 1)
                  for k in range(2, len(hr))), default=0)
        if cap is not None:                      # exact root at the centre: any smaller s works too
            cd = cap * D
            t_cap = cd.__floor__().bit_length() - 1 if cd >= 1 else -(1 / cd).__ceil__().bit_length()
            t0 = min(t0, t_cap)
    for t in range(t0, t0 + 4):
        S, T = (1 << t, 1) if t >= 0 else (1, 1 << -t)
        if pellet_one(hr, hi, S, T):
            return (X, Y, D, S, T), hr, hi
    return None, hr, hi


def disc_center(d):
    X, Y, D, S, T = d
    return Fraction(X, D), Fraction(Y, D), Fraction(S, T * D)


def discs_disjoint(a, b):
    ar, ai, rr = disc_center(a)
    br, bi, sr = disc_center(b)
    return (rr + sr) ** 2 < (ar - br) ** 2 + (ai - bi) ** 2


def _float_aberth(a, seed, iters=600):
    """Aberth iteration on a float polynomial (lowest first, a[-1] != 0); None if floats break."""
    n = len(a) - 1
    a = [x / a[n] for x in a]
    try:
        R = 2 * max(abs(a[i]) ** (1.0 / (n - i)) for i in range(n)) or 1.0
        z = [R * cmath.exp(1j * (2 * math.pi * k / n + seed)) for k in range(n)]
        for _ in range(iters):
            worst = 0.0
            for i in range(n):
                zi = z[i]
                pz, dp = 0j, 0j
                for cf in reversed(a):
                    dp = dp * zi + pz
                    pz = pz * zi + cf
                if pz == 0:
                    continue
                ratio = pz / dp if dp != 0 else 1e-3
                sm = sum(1 / (zi - z[j]) for j in range(n) if j != i and zi != z[j])
                w = ratio / (1 - ratio * sm)
                z[i] = zi - w
                worst = max(worst, abs(w) / max(1.0, abs(zi)))
            if worst < 1e-15:
                break
    except (OverflowError, ZeroDivisionError, ValueError):
        return None
    if not all(math.isfinite(v.real) and math.isfinite(v.imag) for v in z):
        return None
    return z


def aberth(q, seed, polygon=True):
    """Float root guesses as exact (re, im) Fractions, or None if the floats broke down.

    Roots are guessed segment by segment along the Newton polygon of log2|q_k|: the roots
    of each segment have about the same modulus 2^s, and the segment's sub-polynomial is
    rescaled by z = 2^s w so that floats see moduli near 1.  Guesses carry no authority."""
    n = deg(q)
    pts = [(k, math.log2(abs(c))) for k, c in enumerate(q) if c]
    hull = []
    for pt in pts:                                    # upper convex hull
        while len(hull) >= 2 and (hull[-1][1] - hull[-2][1]) * (pt[0] - hull[-2][0]) \
                <= (pt[1] - hull[-2][1]) * (hull[-1][0] - hull[-2][0]):
            hull.pop()
        hull.append(pt)
    if not polygon and len(hull) > 1:                 # one segment: the mean root modulus
        hull = [hull[0], hull[-1]]
    out = [(Fraction(0), Fraction(0))] * pts[0][0]     # root at 0 (q square-free: at most one)
    for (i, li), (j, lj) in zip(hull, hull[1:]):
        sc = int(round((li - lj) / (j - i)))
        c = [Fraction(q[k]) * Fraction(2) ** (sc * (k - i)) for k in range(i, j + 1)]
        big = max(abs(x) for x in c)
        z = _float_aberth([float(x / big) for x in c], seed)
        if z is None:
            return None
        f2 = Fraction(2) ** sc
        out += [(Fraction(v.real) * f2, Fraction(v.imag) * f2) for v in z]
    return out if len(out) == n else None


def _exact_ratio(q, zr, zi):
    """p(z)/p'(z) as a Python complex, computed from exact Gaussian-rational Horner sums."""
    pr = pi = dr = di = Fraction(0)
    for c in reversed(q):
        dr, di = dr * zr - di * zi + pr, dr * zi + di * zr + pi
        pr, pi = pr * zr - pi * zi + c, pr * zi + pi * zr
    n2 = dr * dr + di * di
    if n2 == 0:
        return None
    return complex(float((pr * dr + pi * di) / n2), float((pi * dr - pr * di) / n2))


def aberth_exact_eval(q, guesses, iters=40):
    """Aberth iteration whose Newton ratios come from exact evaluation (range-proof); guesses only."""
    z = [complex(float(a), float(b)) for a, b in guesses]
    n = len(z)
    for _ in range(iters):
        worst = 0.0
        for i in range(n):
            ratio = _exact_ratio(q, Fraction(z[i].real), Fraction(z[i].imag))
            if ratio is None or ratio == 0:
                continue
            try:
                sm = sum(1 / (z[i] - z[j]) for j in range(n) if j != i and z[i] != z[j])
                w = ratio / (1 - ratio * sm)
            except (OverflowError, ZeroDivisionError):
                return None
            if not (math.isfinite(w.real) and math.isfinite(w.imag)):
                return None
            z[i] -= w
            worst = max(worst, abs(w) / max(1.0, abs(z[i])))
        if worst < 1e-15:
            break
    return [(Fraction(v.real), Fraction(v.imag)) for v in z]


def _start_bits(cr, ci):
    """Grid 2^-e fine enough to resolve a root of size |cr| + |ci| to ~64 bits."""
    m = abs(cr) + abs(ci)
    if m == 0:
        return 64
    lg = m.numerator.bit_length() - m.denominator.bit_length()
    return 64 + max(0, -lg)


def _certify_one(q, cr, ci, e, max_radius, emax, max_steps=30):
    """Pellet disc around a guess (cr, ci).  Newton-polish in exact dyadic arithmetic; the grid
    2^-e is refined only when the Newton step has shrunk to near the grid size."""
    for _ in range(max_steps):
        D = 1 << e
        X, Y = round(cr * D), round(ci * D)
        disc, hr, hi = _try_disc(q, X, Y, D, max_radius)
        if disc and (max_radius is None or disc_center(disc)[2] <= max_radius):
            return disc
        N1 = hr[1] * hr[1] + hi[1] * hi[1]
        if N1 == 0:
            return None
        ur = Fraction(-(hr[0] * hr[1] + hi[0] * hi[1]), N1)     # u* = -P0/P1, in grid units
        ui = Fraction(-(hi[0] * hr[1] - hr[0] * hi[1]), N1)
        cr, ci = (X + ur) / D, (Y + ui) / D
        if abs(ur) + abs(ui) < 1 << 16:                        # step near the grid: refine it
            e *= 2
            if e > emax:
                return None
    return None


def certified_discs(q, max_radius=None, emax=4096):
    """n pairwise disjoint discs, each holding exactly one root of square-free integer q."""
    n = deg(q)
    if n == 0:
        return []
    for attempt in range(4):
        z = aberth(q, 0.4 + 0.7 * attempt, polygon=attempt % 2 == 1)
        if z is not None and attempt >= 2:                # fallback: exact-evaluation polishing
            try:
                z = aberth_exact_eval(q, z)
            except OverflowError:
                z = None
        if z is None:
            continue
        guesses = [(cr, ci, _start_bits(cr, ci), max_radius) for cr, ci in z]
        discs = [None] * n
        for rnd in range(10):
            for i in range(n):
                if discs[i] is None:
                    cr, ci, e, cap = guesses[i]
                    discs[i] = _certify_one(q, cr, ci, e, cap, emax)
                    if discs[i] is None:
                        break
            if None in discs:
                break                                # retry with fresh float guesses
            bad = set()
            for i in range(n):
                for j in range(i + 1, n):
                    if not discs_disjoint(discs[i], discs[j]):
                        bad.update((i, j))
            if not bad:
                return discs
            for i in bad:                            # shrink the overlapping ones (duplicates never separate)
                cr, ci, r = disc_center(discs[i])
                cap = r / 4 if max_radius is None else min(max_radius, r / 4)
                guesses[i] = (cr, ci, discs[i][2].bit_length() - 1, cap)
                discs[i] = None
    raise Refusal('could not certify %d disjoint root discs (clustered roots?)' % n)


@refusing
def isolate_complex_roots(p, max_radius=None):
    """Discs (center_re, center_im, radius), Fractions, pairwise disjoint, each containing exactly
    one distinct root of p, together all of them (Pellet/Rouche test in exact arithmetic)."""
    p = check_int_poly(p)
    if max_radius is not None:
        max_radius = Fraction(max_radius)
    ch, T = sturm_data(p) if deg(p) >= 1 else (None, [p])
    q = primitive(T[0])
    discs = certified_discs(q, max_radius)
    cert = {'kind': 'complex_isolation', 'p': p, 'chain': ch, 'q': q, 'discs': discs}
    return Result('EXACT', [disc_center(d) for d in discs], cert)


# ---------- Mahler measure ----------

def _rd(x, prec):
    return Fraction((x * (1 << prec)).__floor__(), 1 << prec)


def _ru(x, prec):
    return Fraction((x * (1 << prec)).__ceil__(), 1 << prec)


def mahler_bounds(lead, disc_lists, prec):
    """[lo, hi] containing |lead| * prod max(1, |root|) over all discs, outward rounded, and the
    per-disc factor bounds (f_lo <= max(1, |root|) <= f_hi) that the checker verifies exactly."""
    mbits = abs(lead).bit_length() + sum(max(0, max(abs(X), abs(Y)).bit_length() - D.bit_length() + 2)
                                          for ds in disc_lists for X, Y, D, S, T in ds)
    sb = prec + mbits + 8                         # sqrt precision relative to tol / M
    lo = hi = Fraction(abs(lead))
    factors = []
    for discs in disc_lists:
        fl = []
        for X, Y, D, S, T in discs:
            N = (X * X + Y * Y) << (2 * sb)
            s = isqrt(N)
            scale = D << sb
            a_lo, a_hi = Fraction(s, scale), Fraction(s if s * s == N else s + 1, scale)
            r = Fraction(S, T * D)
            f_lo = _rd(max(Fraction(1), a_lo - r), sb)
            f_hi = _ru(max(Fraction(1), a_hi + r), sb)
            fl.append((f_lo, f_hi))
            lo, hi = _rd(lo * f_lo, sb), _ru(hi * f_hi, sb)       # error <= 2^-sb * M
        factors.append(fl)
    return lo, hi, factors


@refusing
def mahler_measure(p, tol=Fraction(1, 10 ** 12)):
    """M(p) = |a_n| prod max(1, |root|).

    EXACT (c, c) when p = c * z^k * prod Phi_n^m (then M = |c|; Kronecker), else BOUNDED [lo, hi]
    with hi - lo <= tol, and then M > 1 is proved too (certificate 'M_is_one': False) when p is primitive
    up to the cyclotomic split, i.e. whenever the cofactor is not constant."""
    p = check_int_poly(p)
    tol = Fraction(tol)
    if tol <= 0:
        raise Refusal('tol must be positive')
    _, cyc = cyclotomic_cert(p)
    r = cyc['cofactor']
    if deg(r) == 0:
        M = Fraction(abs(r[0]))
        return Result('EXACT', (M, M), {'kind': 'mahler_exact', 'p': p, 'value': M, 'cyclotomic': cyc})
    res = _mahler_discs(p, tol)
    res.certificate.update({'M_is_one': False, 'cyclotomic': cyc})
    return res


def _mahler_discs(p, tol):
    """BOUNDED interval from certified root discs, cross-checked by Graeffe."""
    levels, Qs = tower(p), []
    for j, (P, ch, T) in enumerate(levels):
        nxt = levels[j + 1][0] if j + 1 < len(levels) else [1]
        Qs.append(div_exact(P, nxt))
    n = deg(p)
    prec = tol.denominator.bit_length() + 2 * n.bit_length() + 64
    rho = tol / (16 * max(n, 1))
    for _ in range(12):
        dl = [certified_discs(primitive(Q), rho) for Q in Qs]
        lo, hi, factors = mahler_bounds(p[-1], dl, prec)
        if hi - lo <= tol:
            g_lo, g_hi, _ = graeffe_bounds(p, GRAEFFE_CROSS_STEPS)      # independent second method
            if g_hi < lo or hi < g_lo:
                raise Refusal('internal disagreement: root discs vs Graeffe bounds')
            cert = {'kind': 'mahler', 'p': p, 'tower': [ch for _, ch, _ in levels], 'Q': Qs,
                    'discs': dl, 'factors': factors, 'interval': (lo, hi),
                    'graeffe': {'kind': 'graeffe_mahler', 'p': p, 'steps': GRAEFFE_CROSS_STEPS,
                                'interval': (g_lo, g_hi)}}
            return Result('BOUNDED', (lo, hi), cert)
        rho = min(rho * tol / (4 * (hi - lo)), tol / (8 * max(n, 1) * hi))   # width <~ 2 n M rho
    raise Refusal('Mahler interval did not reach the requested width')


@refusing
def mahler_discs(p, tol=Fraction(1, 10 ** 12)):
    """The root-disc method alone (no exact cyclotomic shortcut); for tests and comparison."""
    p = check_int_poly(p)
    tol = Fraction(tol)
    if tol <= 0:
        raise Refusal('tol must be positive')
    return _mahler_discs(p, tol)
