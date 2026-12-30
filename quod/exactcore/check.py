"""Independent certificate checker.

Shares no arithmetic code with the solvers: plain Fraction polynomials, its own evaluation,
division, Cayley / trace / edge transforms (computed by direct expansion) and Pellet bounds.
Remainder chains are not recomputed; each step identity m*S[i-1] = Q*S[i] - kappa*S[i+1]
is verified by multiplication.  check_certificate returns True only if every claim replays.
"""
from fractions import Fraction as Fr
from math import comb, gcd, isqrt


class _Bad(Exception):
    pass


def need(c, msg='check failed'):
    if not c:
        raise _Bad(msg)


def t(p):
    p = list(p)
    while p and p[-1] == 0:
        p.pop()
    return p


def dg(p):
    return len(t(p)) - 1


def pmul(a, b):
    if not a or not b:
        return []
    o = [0] * (len(a) + len(b) - 1)
    for i, x in enumerate(a):
        for j, y in enumerate(b):
            o[i + j] += x * y
    return o


def padd(a, b, ca=1, cb=1):
    n = max(len(a), len(b))
    return t([ca * (a[i] if i < len(a) else 0) + cb * (b[i] if i < len(b) else 0) for i in range(n)])


def pder(p):
    return [i * p[i] for i in range(1, len(p))]


def prop(a, b, positive=False):
    a, b = t(a), t(b)
    need(a and b, 'zero polynomial')
    ok = len(a) == len(b) and all(x * b[-1] == y * a[-1] for x, y in zip(a, b))
    if positive:
        ok = ok and (a[-1] > 0) == (b[-1] > 0)
    return ok


def pdivmod(a, b):
    a, b = [Fr(x) for x in t(a)], [Fr(x) for x in t(b)]
    q = [Fr(0)] * max(len(a) - len(b) + 1, 0)
    for k in range(len(q) - 1, -1, -1):
        c = a[k + len(b) - 1] / b[-1]
        q[k] = c
        for j, y in enumerate(b):
            a[k + j] -= c * y
    return q, t(a)


def val(p, x):
    s = Fr(0)
    for c in reversed(p):
        s = s * x + c
    return s


def sg(p, x):
    p = t(p)
    if not p:
        return 0
    if x == 'inf':
        return (p[-1] > 0) - (p[-1] < 0)
    if x == '-inf':
        return ((p[-1] > 0) - (p[-1] < 0)) * (-1) ** (len(p) - 1)
    v = val(p, Fr(x))
    return (v > 0) - (v < 0)


def var(S, x):
    v, last = 0, 0
    for s in (sg(p, x) for p in S):
        if s:
            v += bool(last and s != last)
            last = s
    return v


def chain_ok(ch, A, B):
    """Verify a remainder chain for (A, B); return its sequence S (S[-1] ~ gcd(A, B))."""
    S, steps = [t(s) for s in ch['S']], ch['steps']
    need(S[0] == t(A) and S[1] == t(B) and len(steps) == len(S) - 1, 'chain head')
    for i, (m, Q, kap) in enumerate(steps, start=1):
        need(m > 0, 'multiplier')
        if i == len(steps):
            need(kap == 0 and padd(pmul([m], S[i - 1]), pmul(Q, S[i]), 1, -1) == [], 'chain tail')
        else:
            need(kap > 0 and dg(S[i + 1]) < dg(S[i]) and S[i + 1], 'chain degree')
            need(padd(pmul([m], S[i - 1]), padd(pmul(Q, S[i]), S[i + 1], 1, -kap), 1, -1) == [], 'chain step')
    return S


def divided(S):
    out = []
    for s in S:
        q, r = pdivmod(s, S[-1])
        need(r == [], 'gcd division')
        out.append(q)
    return out


def check_endpoints(a, b):
    need(a == '-inf' or type(a) in (int, Fr), 'lower endpoint')
    need(b == 'inf' or type(b) in (int, Fr), 'upper endpoint')
    need(a == '-inf' or b == 'inf' or a <= b, 'reversed interval')


def closed_count(T, a, b):
    check_endpoints(a, b)
    n = var(T, a) - var(T, b)
    if a not in ('inf', '-inf') and sg(T[0], a) == 0:
        n += 1
    need(n >= 0, 'negative root count')
    return n


def sturm_T(ch, P):
    return divided(chain_ok(ch, P, pder(t(P))))


def tower_ok(chains, p, full):
    """Verify P0 = p, P_{j+1} ~ gcd(P_j, P_j'); return list of (P_j, T_j)."""
    out = []
    need(chains and prop(chains[0]['A'], p), 'tower link')
    for j, ch in enumerate(chains):
        P = t(ch['A'])
        S = chain_ok(ch, P, pder(P))
        out.append((P, divided(S)))
        if j + 1 < len(chains):
            need(prop(chains[j + 1]['A'], S[-1]), 'tower next')
        elif full:
            need(dg(S[-1]) == 0, 'tower incomplete')
    return out


# ---------- real ----------

def k_squarefree(c):
    p = t(c['p'])
    if 'chain' not in c:
        return dg(p) == 0 and c['q'] == [1]
    T = sturm_T(c['chain'], p)
    return prop(c['q'], T[0])


def k_real_count(c):
    need(type(c['multiplicity']) is bool, 'multiplicity flag')
    need(type(c['count']) is int and c['count'] >= 0, 'total root count')
    need(all(type(v) is int and v >= 0 for v in c['counts']), 'root counts')
    if dg(c['p']) == 0:
        check_endpoints(c['a'], c['b'])
        return (all(type(x) is int for x in c['p']) and c['count'] == 0
                and c['counts'] == [] and c['tower'] == [])
    lv = tower_ok(c['tower'], c['p'], c['multiplicity'])
    if not c['multiplicity']:
        need(len(lv) == 1)
    counts = [closed_count(T, c['a'], c['b']) for _, T in lv]
    return counts == c['counts'] and sum(counts) == c['count']


def k_real_isolation(c):
    p, roots = t(c['p']), c['roots']
    if dg(p) == 0:
        return roots == []
    T = sturm_T(c['chain'], p)
    B = Fr(c['bound'])
    need(B > 0, 'bound must be positive')   # a negative B makes the inequality and the count vacuous
    need(abs(p[-1]) * B ** dg(p) > sum(abs(x) * B ** i for i, x in enumerate(p[:-1])), 'root bound')
    need(var(T, -B) - var(T, B) == len(roots), 'root total')
    prev = None
    for lo, hi in roots:
        need(-B <= lo <= hi <= B and (lo < hi or -B < lo < B), 'range')
        if lo == hi:
            need(sg(T[0], lo) == 0, 'exact root')
        else:
            need(sg(T[0], lo) * sg(T[0], hi) < 0, 'sign change')
        if prev is not None:
            need(prev[1] < lo or (prev[1] == lo and (prev[0] < prev[1] or lo < hi)), 'disjoint')
        prev = (lo, hi)
    return True


def k_real_enclosure(c):
    T = sturm_T(c['chain'], c['p'])
    (g0, g1), (lo, hi) = c['given'], c['enclosure']
    need(closed_count(T, g0, g1) == 1 and g0 <= lo <= hi <= g1, 'given interval')
    if lo == hi:
        return sg(T[0], lo) == 0
    return sg(T[0], lo) * sg(T[0], hi) < 0


# ---------- unit circle ----------

def own_trace(g):
    m = dg(g) // 2
    h = [g[m]]
    for j in range(1, m + 1):              # z^j + z^-j = sum over binomial expansion of x^j
        # D_j(x) via x^j = sum_i C(j,i) z^(j-2i): solve triangularly
        Dj = dickson(j)
        h = padd(h, Dj, 1, g[m + j])
    return t(h)


_DK = {0: [2], 1: [0, 1]}


def dickson(j):
    # independent definition: x^j expanded in powers of (z + 1/z), solved for z^j + z^-j
    if j not in _DK:
        xj = [0] * j + [1]
        rest = []
        for i in range(1, (j + 1) // 2 + 1):
            if j - 2 * i > 0:
                rest = padd(rest, dickson(j - 2 * i), 1, comb(j, i))
            elif j - 2 * i == 0:
                rest = padd(rest, [comb(j, i)])
        _DK[j] = padd(xj, rest, 1, -1)
    return _DK[j]


def own_cayley(r):
    n = dg(r)
    R = []
    for k, c in enumerate(r):
        term = [c]
        for _ in range(k):
            term = pmul(term, [1, 1])
        for _ in range(n - k):
            term = pmul(term, [1, -1])
        R = padd(R, term)
    return R


def k_unit_circle(c):
    p, k = t(c['p']), c['k']
    need(type(k) is int and 0 <= k <= dg(p), 'zero multiplicity')
    need(all(x == 0 for x in p[:k]) and p[k] != 0)
    p1 = p[k:]
    n = dg(p)
    inside, on = k, 0
    if dg(p1) >= 1:
        S = chain_ok(c['gcd_chain'], p1, p1[::-1])
        g, r = t(c['g']), t(c['r'])
        need(prop(g, S[-1]) and prop(pmul(g, r), p1), 'gcd split')
        gp = g
        for z in c['peeled']:
            # The trace step counts the remaining reciprocal pairs. Only ±1 can be peeled.
            need(type(z) is int and z in (-1, 1), 'non-unit peel')
            q, rem = pdivmod(gp, [-z, 1])
            need(rem == [], 'peel')
            gp = q
        need(prop(gp, c['gp']) and t(c['gp']) == t(c['gp'])[::-1] and dg(gp) % 2 == 0, 'palindrome')
        gp = t(c['gp'])
        on += len(c['peeled'])
        if dg(gp) >= 2:
            h = own_trace(gp)
            need(prop(h, c['h']), 'trace map')
            cnt = sum(closed_count(T, -2, 2) for _, T in tower_ok(c['h_tower'], c['h'], True))
            on += 2 * cnt
            inside += dg(gp) // 2 - cnt
        if dg(r) >= 1:
            R = own_cayley(r)
            need(dg(R) == dg(r), 'cayley degree')
            pad = c['cayley']['pad']
            need(pad == dg(R) % 2)
            if pad:
                R = pmul(R, [1, 1])
            A = t([R[j] * (1 if j % 4 == 0 else -1) if j % 2 == 0 else 0 for j in range(len(R))])
            B = t([R[j] * (1 if j % 4 == 1 else -1) if j % 2 else 0 for j in range(len(R))])
            S2 = chain_ok(c['cayley']['chain'], A, B)
            need(dg(S2[-1]) == 0, 'imaginary-axis root')
            ind = var(S2, '-inf') - var(S2, 'inf')
            need((dg(R) - ind) % 2 == 0)
            inside += (dg(R) - ind) // 2 - pad
    out = n - inside - on
    need(all(type(v) is int and v >= 0 for v in c['counts'].values()), 'unit circle counts')
    return c['counts'] == {'inside': inside, 'on': on, 'outside': out}


# ---------- complex ----------

def own_edge(p, zs, d):
    """Coefficients of p(zs + d t) by binomial expansion (Gaussian rationals as pairs)."""
    n = dg(p)
    cr, ci = [Fr(0)] * (n + 1), [Fr(0)] * (n + 1)
    zp = [(Fr(1), Fr(0))]
    dp = [(Fr(1), Fr(0))]
    for _ in range(n):
        a, b = zp[-1]
        zp.append((a * zs[0] - b * zs[1], a * zs[1] + b * zs[0]))
        a, b = dp[-1]
        dp.append((a * d[0] - b * d[1], a * d[1] + b * d[0]))
    for j, c in enumerate(p):
        for k in range(j + 1):
            (a, b), (e, f) = zp[j - k], dp[k]
            w = c * comb(j, k)
            cr[k] += w * (a * e - b * f)
            ci[k] += w * (a * f + b * e)
    return cr, ci


def own_box_index(p, box, rotation, edges):
    x0, x1, y0, y1 = (Fr(v) for v in box)
    need(x0 < x1 and y0 < y1)
    cs = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    total = 0
    for i in range(4):
        zs, ze = cs[i], cs[(i + 1) % 4]
        cr, ci = own_edge(p, zs, (ze[0] - zs[0], ze[1] - zs[1]))
        k = rotation
        U = [a - k * b for a, b in zip(cr, ci)]
        V = [k * a + b for a, b in zip(cr, ci)]
        need(U[0] != 0 and V[0] != 0 and val(U, 1) != 0 and val(V, 1) != 0, 'corner on an axis')
        e = edges[i]
        need(prop(e['U'], U, True), 'edge U')
        if t(V):
            need(prop(e['V'], V, True), 'edge V')
            S = chain_ok(e['chain'], e['U'], e['V'])
            G = S[-1]
            total += var(S, 0) - var(S, 1)
        else:
            need(not t(e['V']))
            G = t(e['U'])
        if dg(G) >= 1:
            need(closed_count(sturm_T(e['gchain'], G), 0, 1) == 0, 'edge root')
    need(total <= 0 and total % 2 == 0)
    return -total // 2


def k_box_count(c):
    return own_box_index(t(c['p']), c['box'], c['rotation'], c['edges']) == c['count']


def own_simple_count(p, box):
    """Box count with this checker's own Fraction Euclid (used for box isolation replays)."""
    for k in range(9):
        edges, okk = [], True
        x0, x1, y0, y1 = (Fr(v) for v in box)
        cs = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
        for i in range(4):
            zs, ze = cs[i], cs[(i + 1) % 4]
            cr, ci = own_edge(p, zs, (ze[0] - zs[0], ze[1] - zs[1]))
            U = [a - k * b for a, b in zip(cr, ci)]
            V = [k * a + b for a, b in zip(cr, ci)]
            if U[0] == 0 or V[0] == 0:
                okk = False
                break
            edges.append((t(U), t(V)))
        if okk:
            break
    need(okk, 'rotation')
    total = 0
    for U, V in edges:
        S = [U, V]
        while t(S[-1]):
            _, r = pdivmod(S[-2], S[-1]) if dg(S[-2]) >= dg(S[-1]) else ([], S[-2])
            S.append([-x for x in r])
        S = [s for s in S if t(s)]
        G = S[-1]
        if dg(G) >= 1:
            T = [G, pder(G)]
            while t(T[-1]):
                _, r = pdivmod(T[-2], T[-1])
                T.append([-x for x in r])
            need(closed_count(divided([s for s in T if t(s)]), 0, 1) == 0, 'edge root')
        total += var(S, 0) - var(S, 1)
    return -total // 2


def k_box_isolation(c):
    x0, x1, y0, y1 = c['box']
    need(all(type(v) in (int, Fr) for v in c['box']) and x0 < x1 and y0 < y1, 'outer box')
    if dg(c['p']) == 0:
        return all(type(x) is int for x in c['p']) and c['boxes'] == []
    T = sturm_T(c['chain'], c['p'])
    q = t(c['q'])
    need(prop(q, T[0]))
    boxes = c['boxes']
    need(own_simple_count(q, c['box']) == len(boxes), 'total')
    X0, X1, Y0, Y1 = c['box']
    for i, b in enumerate(boxes):
        need(X0 <= b[0] < b[1] <= X1 and Y0 <= b[2] < b[3] <= Y1, 'inside outer box')
        need(own_simple_count(q, b) == 1, 'box count')
        for b2 in boxes[i + 1:]:
            need(b[1] <= b2[0] or b2[1] <= b[0] or b[3] <= b2[2] or b2[3] <= b[2], 'overlap')
    return True


def _bits(N):
    """Square-root precision: 128 bits relative to |N|^(1/2)."""
    return 128 + max(0, (N.denominator.bit_length() - N.numerator.bit_length()) // 2 + 1)


def mod_lb(a, b):
    N = Fr(a * a + b * b)
    K = _bits(N)
    return Fr(isqrt((N.numerator << (2 * K)) // N.denominator), 1 << K)


def mod_ub(a, b):
    N = Fr(a * a + b * b)
    rn, rd = isqrt(N.numerator), isqrt(N.denominator)
    if rn * rn == N.numerator and rd * rd == N.denominator:
        return Fr(rn, rd)                                  # exact square root
    K = _bits(N)
    return Fr(isqrt(-((-N.numerator << (2 * K)) // N.denominator)) + 1, 1 << K)


def int_taylor(q, X, Y, D):
    """B_k = D^n * (Taylor coefficient k of q at (X + iY)/D), in Z[i].

    Ruffini (repeated synthetic division by u - Z) on the homogenised polynomial
    H(x) = sum q_j D^(n-j) x^j gives P_k with H(Z + u) = sum P_k u^k; then B_k = D^k P_k."""
    n = dg(q)
    ar = [q[j] * D ** (n - j) for j in range(n + 1)]
    ai = [0] * (n + 1)
    for i in range(n):
        for j in range(n - 1, i - 1, -1):
            r, m = ar[j + 1], ai[j + 1]
            ar[j] += r * X - m * Y
            ai[j] += r * Y + m * X
    return [(ar[k] * D ** k, ai[k] * D ** k) for k in range(n + 1)]


def discs_ok_one(q, X, Y, D, S, T):
    n = dg(q)
    B = int_taylor(q, X, Y, D)
    N = [a * a + b * b for a, b in B]
    lb = [isqrt(x) for x in N]
    ub = [s if s * s == x else s + 1 for s, x in zip(lb, N)]
    TD = T * D
    need(lb[1] * S * TD ** (n - 1) > sum(ub[k] * S ** k * TD ** (n - k) for k in range(n + 1) if k != 1),
         'Pellet')


def discs_ok(q, discs):
    q = t(q)
    n = dg(q)
    need(len(discs) == n, 'disc count')
    cen = []
    for X, Y, D, S, T in discs:
        need(D > 0 and S > 0 and T > 0)
        B = int_taylor(q, X, Y, D)
        N = [a * a + b * b for a, b in B]
        lb = [isqrt(x) for x in N]
        ub = [s if s * s == x else s + 1 for s, x in zip(lb, N)]
        TD = T * D
        lhs = lb[1] * S * TD ** (n - 1)
        rhs = sum(ub[k] * S ** k * TD ** (n - k) for k in range(n + 1) if k != 1)
        need(lhs > rhs, 'Pellet')
        cen.append((Fr(X, D), Fr(Y, D), Fr(S, TD)))
    for i in range(n):
        for j in range(i + 1, n):
            a, b = cen[i], cen[j]
            need((a[2] + b[2]) ** 2 < (a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2, 'discs overlap')
    return cen


def k_complex_isolation(c):
    p = t(c['p'])
    if dg(p) == 0:
        return c['discs'] == []
    T = sturm_T(c['chain'], p)
    need(prop(c['q'], T[0]))
    discs_ok(c['q'], c['discs'])
    return True


def k_mahler(c):
    """Per-root factor bounds are checked by exact squared comparisons (no square roots):
    1 <= f_lo <= max(1, |c| - r) and max(1, |c| + r) <= f_hi for every disc."""
    L, H = c['interval']
    need(type(L) in (int, Fr) and type(H) in (int, Fr) and L <= H, 'Mahler interval')
    g = c['graeffe']
    need(g['kind'] == 'graeffe_mahler' and g['p'] == c['p'], 'Graeffe target')
    p = t(c['p'])
    lv = tower_ok(c['tower'], p, True)
    need(len(lv) == len(c['Q']) == len(c['discs']) == len(c['factors']))
    lo = hi = Fr(abs(p[-1]))
    for j, (P, _) in enumerate(lv):
        nxt = lv[j + 1][0] if j + 1 < len(lv) else [1]
        need(pmul(c['Q'][j], nxt) == t(P), 'factor')
        cen = discs_ok(c['Q'][j], c['discs'][j])
        need(len(cen) == len(c['factors'][j]))
        for (cr, ci, r), (fl, fh) in zip(cen, c['factors'][j]):
            N = cr * cr + ci * ci
            # Negative lower factors can multiply to a false positive bound.
            need(type(fl) in (int, Fr) and type(fh) in (int, Fr) and 1 <= fl <= fh, 'factor range')
            need(fl == 1 or (fl + r) ** 2 <= N, 'lower factor')
            need(fh >= r and (fh - r) ** 2 >= N, 'upper factor')
            lo *= fl
            hi *= fh
    if 'M_is_one' in c:                      # Kronecker: non-constant cyclotomic-free cofactor => M > 1
        need(c['M_is_one'] is False and k_cyclotomic_part(c['cyclotomic']) and c['cyclotomic']['p'] == c['p']
             and dg(c['cyclotomic']['cofactor']) >= 1, 'M > 1 claim')
    need(k_graeffe_mahler(g), 'graeffe')
    gl, gh = g['interval']
    need(gl <= H and L <= gh, 'methods disagree')
    return L <= lo and hi <= H


def k_graeffe_mahler(c):
    """Recompute the Graeffe iterates by schoolbook products; verify the claimed bounds exactly:
    L^(2^k) * C(n, j) <= |a_j| for some j, and H^(2^(k+1)) >= sum a_j^2."""
    p, k = t(c['p']), c['steps']
    need(type(k) is int and 0 <= k <= 20)
    L, H = c['interval']
    need(type(L) in (int, Fr) and type(H) in (int, Fr), 'Graeffe bounds')
    n = dg(p)
    if n == 0:
        return L <= abs(p[0]) <= H
    q = p
    for _ in range(k):
        g = pmul(q, [x * (-1) ** i for i, x in enumerate(q)])
        q = [g[2 * i] * (-1) ** n for i in range(n + 1)]
    need(L > 0 and H >= L)
    Lp = L ** (2 ** k)
    need(any(Lp * comb(n, j) <= abs(a) for j, a in enumerate(q)), 'lower bound')
    need(H ** (2 ** (k + 1)) >= sum(a * a for a in q), 'upper bound')
    return True


def k_complex_refine(c):
    """Given disc: Pellet (exactly one root).  New disc D(c, rho): inside the given one, and the
    Krawczyk inclusion |Y b0| + (|1 - Y b1| + |Y| sum k |b_k| rho^(k-1)) rho < rho, in Fractions."""
    T = sturm_T(c['chain'], c['p'])
    q = t(c['q'])
    need(prop(q, T[0]))
    n = dg(q)
    gr, gi, R = c['given']
    D0 = 1
    for v in (gr, gi, R):
        D0 = D0 * v.denominator // gcd(D0, v.denominator)
    S0 = R * D0
    discs_ok_one(q, int(gr * D0), int(gi * D0), D0, S0.numerator, S0.denominator)
    (X, Y, D), (S, Tq), (a, b, s) = c['center'], c['radius'], c['Y']
    need(D > 0 and S > 0 and Tq > 0)
    cr, ci, rho = Fr(X, D), Fr(Y, D), Fr(S, Tq * D)
    need(rho <= R and (cr - gr) ** 2 + (ci - gi) ** 2 <= (R - rho) ** 2, 'not inside given disc')
    B = int_taylor(q, X, Y, D)                          # B_k = D^n b_k
    bk = [(Fr(x, D ** n), Fr(y, D ** n)) for x, y in B]
    Yr, Yi = Fr(a * D ** (n - 1), 1 << s), Fr(b * D ** (n - 1), 1 << s)     # Y = D^(n-1) (a+ib)/2^s
    yb0 = (Yr * bk[0][0] - Yi * bk[0][1], Yr * bk[0][1] + Yi * bk[0][0])
    yb1 = (Yr * bk[1][0] - Yi * bk[1][1], Yr * bk[1][1] + Yi * bk[1][0])
    tail = sum(k * mod_ub(*bk[k]) * rho ** (k - 1) for k in range(2, n + 1))
    beta = mod_ub(1 - yb1[0], -yb1[1]) + mod_ub(Yr, Yi) * tail
    need(mod_ub(*yb0) + beta * rho < rho, 'Krawczyk')
    return True


# ---------- cyclotomic factors (own Phi_n by the Moebius product, own totient) ----------

def own_totient(n):
    out, m, f = n, n, 2
    while f * f <= m:
        if m % f == 0:
            out -= out // f
            while m % f == 0:
                m //= f
        f += 1
    if m > 1:
        out -= out // m
    return out


def own_mu(n):
    k, f = 0, 2
    while f * f <= n:
        if n % f == 0:
            n //= f
            if n % f == 0:
                return 0
            k += 1
        f += 1
    if n > 1:
        k += 1
    return -1 if k % 2 else 1


def int_divmod_monic(a, b):
    a, b = t(a), t(b)
    need(b and b[-1] == 1, 'monic divisor')
    q = [0] * max(len(a) - len(b) + 1, 0)
    for k in range(len(q) - 1, -1, -1):
        cc = a[k + len(b) - 1]
        q[k] = cc
        for j, y in enumerate(b):
            a[k + j] -= cc * y
    return q, t(a)


_OWN_PHI = {}


def own_phi(n):
    """Phi_n = prod_{d | n} (z^d - 1)^mu(n/d)."""
    if n not in _OWN_PHI:
        num, den = [1], [1]
        for d in range(1, n + 1):
            if n % d == 0:
                mu = own_mu(n // d)
                f = [-1] + [0] * (d - 1) + [1]
                if mu == 1:
                    num = pmul(num, f)
                elif mu == -1:
                    den = pmul(den, f)
        q, r = int_divmod_monic(num, den)
        need(r == [] and dg(q) == own_totient(n), 'own Phi')
        _OWN_PHI[n] = q
    return _OWN_PHI[n]


def k_cyclotomic_part(c):
    """p = z^k * cofactor * prod Phi_n^m exactly; cofactor(0) != 0; no Phi_n divides the cofactor for
    any n with phi(n) <= deg gcd(cof, cof*) (the chain proves that degree); phi(n) >= sqrt(n/2)."""
    p, r, k = t(c['p']), t(c['cofactor']), c['monomial']
    fs = [tuple(x) for x in c['factors']]
    need(isinstance(k, int) and k >= 0 and r and r[0] != 0, 'cofactor/monomial')
    need(all(m >= 1 for _, m in fs) and [n for n, _ in fs] == sorted({n for n, _ in fs}), 'factor list')
    prod = [0] * k + r
    for n, m in fs:
        need(n >= 1, 'index')
        for _ in range(m):
            prod = pmul(prod, own_phi(n))
    need(t(prod) == p, 'identity')
    if dg(r) == 0:
        return c['gcd_chain'] is None
    S = chain_ok(c['gcd_chain'], r, r[::-1])
    d = dg(S[-1])
    for n in range(1, 2 * d * d + 1):
        if own_totient(n) <= d and own_totient(n) <= dg(r):
            need(int_divmod_monic(r, own_phi(n))[1] != [], 'cyclotomic factor left')
    return True


def k_mahler_exact(c):
    """M = |cofactor| when p = cofactor * z^k * prod Phi_n^m with constant cofactor (Kronecker; M(Phi_n) = 1)."""
    cy = c['cyclotomic']
    need(k_cyclotomic_part(cy) and cy['p'] == c['p'] and dg(cy['cofactor']) == 0, 'cyclotomic split')
    return c['value'] == abs(t(cy['cofactor'])[0])


# ---------- Salem toolkit ----------

def k_trace(c):
    """p = z^n T(z + 1/z), expanded as sum_j T_j (z^2 + 1)^j z^(n - j)."""
    p, T = t(c['p']), t(c['T'])
    need(T and dg(p) == 2 * dg(T), 'degrees')
    n, out = dg(T), [0] * (2 * dg(T) + 1)
    for j, cj in enumerate(T):
        for i in range(j + 1):                       # (z^2 + 1)^j = sum C(j, i) z^(2i)
            out[2 * i + n - j] += cj * comb(j, i)
    return t(out) == p


def k_classify(c):
    """Criterion of SOUNDNESS.md: monic p = z^k * C * r; k > 0 -> NEITHER; r = 1 -> CYCLOTOMIC;
    r with exactly one root outside, that root > 1 (one real root in [1, oo)) -> PISOT if no
    root of r on the circle, else SALEM; everything else NEITHER."""
    need(all(type(x) is int for x in c['p']), 'integer polynomial required')
    p, cls = t(c['p']), c['class']
    need(dg(p) >= 1 and p[-1] == 1 and cls in ('CYCLOTOMIC', 'SALEM', 'PISOT', 'NEITHER'), 'input')
    cy = c['cyclotomic']
    need(k_cyclotomic_part(cy) and t(cy['p']) == p, 'cyclotomic split')
    k, r = cy['monomial'], t(cy['cofactor'])
    if k > 0:
        return cls == 'NEITHER' and c['number'] is None
    if dg(r) == 0:
        return cls == 'CYCLOTOMIC' and r == [1] and c['number'] is None
    uc = c['unit_circle']
    need(k_unit_circle(uc) and t(uc['p']) == r, 'unit circle')
    if uc['counts']['outside'] != 1:
        return cls == 'NEITHER' and c['number'] is None
    rc = c['real_count']
    need(k_real_count(rc) and t(rc['p']) == r and rc['a'] == 1 and rc['b'] == 'inf'
         and rc['multiplicity'] is False, 'real count on [1, oo)')
    if rc['count'] == 0:
        return cls == 'NEITHER' and c['number'] is None
    need(rc['count'] == 1, 'one root > 1')
    need(cls == ('PISOT' if uc['counts']['on'] == 0 else 'SALEM'), 'class')
    enc = c['enclosure']
    need(k_real_enclosure(enc) and t(enc['p']) == r and enc['given'][0] >= 1, 'enclosure')
    need(tuple(enc['enclosure']) == tuple(c['number']), 'number')
    if c.get('trace') is not None:                     # optional cross-check data
        need(k_trace(c['trace']) and t(c['trace']['p']) == r, 'trace')
    return True


def k_power_sums(c):
    """Series -z rev'(z) / rev(z) = sum_m S_m z^m, rev(z) = z^n p(1/z) = prod (1 - alpha z) * a_n."""
    p, S = t(c['p']), c['sums']
    n, K = dg(p), len(S)
    need(K >= 1, 'empty')
    rev = [Fr(p[n - i]) for i in range(n + 1)]
    N = [Fr(-i * rev[i]) if i <= n else Fr(0) for i in range(K + 1)]
    Q = [Fr(0)] * (K + 1)
    for m in range(1, K + 1):
        acc = N[m] - sum(rev[i] * Q[m - i] for i in range(1, min(m, n) + 1))
        Q[m] = acc / rev[0]
    return all(Fr(x) == q for x, q in zip(S, Q[1:]))


# ---------- series (own intervals, exp, log, Bernoulli numbers, Laurent series) ----------

_SP = 200


def _rd(x):
    x = Fr(x)
    if x == 0 or x.denominator.bit_length() <= 2 * _SP:
        return x
    sh = _SP - (abs(x.numerator).bit_length() - x.denominator.bit_length())
    return Fr((x * Fr(2) ** sh).__floor__()) / Fr(2) ** sh


def _ru(x):
    return -_rd(-Fr(x))


def iv_mul(a, b):
    c = [x * y for x in a for y in b]
    return (_rd(min(c)), _ru(max(c)))


def iv_add(a, b):
    return (_rd(a[0] + b[0]), _ru(a[1] + b[1]))


def own_exp(x):
    """e^x for rational x: e^x = (e^(x/2^r))^(2^r), Taylor with remainder 2|y|^n/n!."""
    x, r = Fr(x), 0
    while abs(x) > Fr(1, 4):
        x, r = x / 2, r + 1
    s, tm, n = Fr(0), Fr(1), 0
    while abs(tm) > Fr(1, 2 ** (_SP + 10)):
        s, n = s + tm, n + 1
        tm = tm * x / n
    v = (_rd(s - 2 * abs(tm)), _ru(s + 2 * abs(tm)))
    for _ in range(r):
        v = iv_mul(v, v)
    return v


def own_log(x):
    """ln x for rational x > 0: x = 2^e y, ln y = ln((1+u)/(1-u)), u = (y-1)/(y+1); ln 2 the same way."""
    x = Fr(x)
    need(x > 0, 'log domain')
    if x == 1:
        return (Fr(0), Fr(0))

    def lny(y):
        u = (y - 1) / (y + 1)
        s, pw, j = Fr(0), u, 1
        while pw > Fr(1, 2 ** (_SP + 10)):
            s, pw, j = s + pw / j, pw * u * u, j + 2
        return (_rd(2 * s), _ru(2 * s + 2 * pw / (j * (1 - u * u))))
    e = 0
    while x >= 2:
        x, e = x / 2, e + 1
    while x < 1:
        x, e = x * 2, e - 1
    v = lny(x)
    if e:
        l2 = lny(Fr(2))
        v = iv_add(v, iv_mul(l2, (Fr(e), Fr(e))))
    return v


def iv_pow(v, n):
    if n < 0:
        v = (1 / v[1], 1 / v[0])          # positive intervals only (logs > 0 here)
        n = -n
    out = (Fr(1), Fr(1))
    for _ in range(n):
        out = iv_mul(out, v)
    return out


def own_fact(n):
    out = 1
    for i in range(2, n + 1):
        out *= i
    return out


def own_term(m, k, with_c=True):
    q = val(m['Q'], k)
    need(q != 0, 'term undefined')
    v = Fr(m['s']) ** k * val(m['P'], k) / q
    for a, b, e in m['f']:
        need(a * k + b >= 0, 'factorial domain')
        v *= Fr(own_fact(a * k + b)) ** e
    out = iv_mul(tuple(m['c']), (v, v)) if with_c else (v, v)
    if m['al']:
        out = iv_mul(out, own_exp(Fr(m['al']) * k))
    if m['L']:
        need(k >= 1 and not (k == 1 and m['L'] < 0), 'log domain')
        if k == 1:
            return (Fr(0), Fr(0))
        out = iv_mul(out, iv_pow(own_log(k), m['L']))
    return out


def _compose(p, u, v):
    out = []
    for i, c in enumerate(p):
        term = [Fr(c)]
        for _ in range(i):
            term = pmul(term, [Fr(v), Fr(u)])
        out = padd(out, term)
    return out


def _proved_positive(certs, X, N):
    """X > 0 on [N, oo): X(N) > 0 and a replayed real_count certificate with no root in [N, oo)."""
    X = t(X)
    need(X and val(X, N) > 0, 'positivity at the start point')
    if dg(X) == 0:
        return True
    for c in certs:
        if c.get('kind') == 'real_count' and c['a'] == N and c['b'] == 'inf' and c['count'] == 0 \
                and prop(c['p'], X, True) and k_real_count(c):
            return True
    need(False, 'missing root-free certificate')


def _no_roots(certs, X, N):
    X = t(X)
    if dg(X) <= 0:
        return bool(X)
    need(val(X, N) != 0, 'nonzero at the start point')
    for c in certs:                        # a root-free certificate may be for -X: any nonzero multiple
        if c.get('kind') == 'real_count' and c['a'] == N and c['b'] == 'inf' and c['count'] == 0 \
                and prop(c['p'], X) and k_real_count(c):
            return True
    need(False, 'missing root-free certificate')


def own_bernoulli(n):
    """Akiyama-Tanigawa algorithm (B_1 = +1/2 convention; only even indices are used)."""
    A = [Fr(0)] * (n + 1)
    for mm in range(n + 1):
        A[mm] = Fr(1, mm + 1)
        for j in range(mm, 0, -1):
            A[j - 1] = j * (A[j - 1] - A[j])
    return A[0]


_OB = {}


def _bern(n):
    if n not in _OB:
        _OB[n] = own_bernoulli(n)
    return _OB[n]


def own_rational_tail(P, Q, n0, N, J, mm):
    """Replays the 'rational' method: (partial, centre, err)."""
    P, Q = [Fr(x) for x in t(P)], [Fr(x) for x in t(Q)]
    need(N >= n0 >= 0, 'range')
    partial = Fr(0)
    for k in range(n0, N):
        q = val(Q, k)
        need(q != 0, 'term undefined')
        partial += val(P, k) / q
    if not P:
        return partial, Fr(0), Fr(0)
    s0 = dg(Q) - dg(P)
    need(s0 >= 2 and J >= 1 and mm >= 2, 'convergence')
    Pt, Qt = P[::-1], Q[::-1]
    e = []                                       # power series Pt/Qt, own division
    rem = Pt + [Fr(0)] * (J + len(Qt))
    for i in range(J):
        ei = rem[i] / Qt[0]
        e.append(ei)
        for j, qj in enumerate(Qt):
            rem[i + j] -= ei * qj
    H = t(rem[J:])
    y = Fr(1, N)
    Hb = sum(abs(h) * y ** i for i, h in enumerate(H))
    Qb = abs(Qt[0]) - sum(abs(Qt[i]) * y ** i for i in range(1, len(Qt)))
    need(Qb > 0, 'Q may vanish beyond N')

    def hz(j):
        c = Fr(N) ** (1 - j) / (j - 1) + Fr(N) ** (-j) / 2
        for s_ in range(1, mm):
            r = 1
            for i in range(2 * s_ - 1):
                r *= j + i
            c += _bern(2 * s_) / own_fact(2 * s_) * r * Fr(N) ** (-j - 2 * s_ + 1)
        r = 1
        for i in range(2 * mm - 1):
            r *= j + i
        return c, 2 * abs(_bern(2 * mm)) / own_fact(2 * mm) * r * Fr(N) ** (-j - 2 * mm + 1)
    centre = err = Fr(0)
    for i, ei in enumerate(e):
        if ei:
            c, er = hz(s0 + i)
            centre, err = centre + ei * c, err + abs(ei) * er
    if Hb:
        c, er = hz(s0 + J)
        err += Hb / Qb * (c + er)
    return partial, centre, err


def _g_rational(g):
    m = g['mono']
    partial, centre, err = own_rational_tail(m['P'], m['Q'], g['k0'], g['N'], g['J'], g['m'])
    need(partial == g['partial'], 'partial sum')
    return iv_mul(tuple(m['c']), (partial + centre - err, partial + centre + err))


def _g_alternating(g):
    m = g['mono']
    P, Q, k0, M = [Fr(x) for x in m['P']], [Fr(x) for x in m['Q']], g['k0'], g['M']
    need(dg(Q) - dg(P) >= 1 and M >= k0 and M % 2 == 0 and M - k0 <= 1, 'alternating set-up')
    head = Fr(0)
    for k in range(k0, M):
        need(val(Q, k) != 0, 'term undefined')
        head += (-1) ** k * val(P, k) / val(Q, k)
    need(head == g['head'], 'head')
    P2 = padd(pmul(_compose(P, 2, 0), _compose(Q, 2, 1)), pmul(_compose(P, 2, 1), _compose(Q, 2, 0)), 1, -1)
    Q2 = pmul(_compose(Q, 2, 0), _compose(Q, 2, 1))
    need(pmul(P2, g['Q2']) == pmul(g['P2'], Q2) if t(P2) else not t(g['P2']), 'paired terms')
    partial, centre, err = own_rational_tail(g['P2'], g['Q2'], M // 2, g['N'], g['J'], g['m'])
    need(partial == g['partial'], 'partial sum')
    v = head + partial + centre
    return iv_mul(tuple(m['c']), (v - err, v + err))


def _g_ratio(g):
    m, k0, N0, N, q, K = g['mono'], g['k0'], g['N0'], g['N'], Fr(g['q']), Fr(g['K'])
    need(m['L'] == 0 and 0 < q < 1 and N >= N0 >= max(k0, 1), 'ratio set-up')
    kap = own_exp(m['al']) if m['al'] else (Fr(1), Fr(1))
    need(abs(Fr(m['s'])) * kap[1] <= K, 'K bounds |s| e^al')
    U = pmul(_compose(m['P'], 1, 1), m['Q'])
    V = pmul(m['P'], _compose(m['Q'], 1, 1))
    for a, b, e in m['f']:
        need(type(a) is int and type(b) is int and type(e) is int and e != 0, 'factorial parameters')
        need(a >= 1 and a * N0 + b >= 0, 'factorial domain')
        F = [Fr(1)]
        for tt in range(1, a + 1):
            F = pmul(F, [Fr(b + tt), Fr(a)])
        for _ in range(abs(e)):
            U, V = (pmul(U, F), V) if e > 0 else (U, pmul(V, F))
    W = padd(pmul([q * q], pmul(V, V)), pmul([K * K], pmul(U, U)), 1, -1)
    for X in (m['P'], m['Q'], V):
        need(_no_roots(g['certs'], X, N0), 'no roots')
    _proved_positive(g['certs'], W, N0)
    S = (Fr(0), Fr(0))
    for k in range(k0, N):
        S = iv_add(S, own_term(m, k))
    fN = own_term(m, N)
    T = max(abs(fN[0]), abs(fN[1])) / (1 - q)
    return iv_add(S, (-T, T))


def _g_log(g):
    m, k0, N0, N, lam, sgn = g['mono'], g['k0'], g['N0'], g['N'], Fr(g['lam']), g['sgn']
    L, P, Q = m['L'], [sgn * Fr(x) for x in m['P']], [Fr(x) for x in m['Q']]
    s0 = dg(Q) - dg(P)
    need(sgn in (1, -1) and (s0 >= 2 or (s0 == 1 and L <= -2)) and N >= N0 >= max(k0, 2), 'log set-up')
    need(lam <= own_log(N0)[0], 'lambda <= ln N0')
    A = pmul([0, 1], padd(pmul(pder(P), Q), pmul(P, pder(Q)), 1, -1))
    B = pmul([Fr(L)], pmul(P, Q))
    G = padd(B, pmul([lam], A))
    for X in (P, Q, [-c for c in A], [-c for c in G]):
        _proved_positive(g['certs'], X, N0)
    xs = [0] * s0 + [1]
    cl, cu = Fr(g['cl']), Fr(g['cu'])
    _proved_positive(g['certs'], padd(pmul(xs, P), pmul([cl], Q), 1, -1), N)
    _proved_positive(g['certs'], padd(pmul([cu], Q), pmul(xs, P), 1, -1), N)
    need(cl >= 0, 'lower constant')
    S = (Fr(0), Fr(0))
    for k in range(k0, N):
        v = own_term(m, k, False)
        S = iv_add(S, iv_mul(v, (Fr(sgn), Fr(sgn))))
    fN = iv_mul(own_term(m, N, False), (Fr(sgn), Fr(sgn)))
    ln = own_log(N)
    if s0 >= 2 and L >= 0:
        I = (Fr(0), Fr(0))
        for i in range(L + 1):
            cf = Fr(own_fact(L), own_fact(L - i) * (s0 - 1) ** (i + 1))
            I = iv_add(I, iv_mul(iv_pow(ln, L - i), (cf, cf)))
        I = iv_mul(I, (Fr(N) ** (1 - s0), Fr(N) ** (1 - s0)))
    elif s0 >= 2:
        I = (Fr(0), ln[0] ** L * Fr(N) ** (1 - s0) / (s0 - 1))
    else:
        I = (ln[1] ** (L + 1) / (-L - 1), ln[0] ** (L + 1) / (-L - 1))
    tail = (max(fN[0], cl * I[0]), fN[1] + cu * I[1])
    tot = iv_add(S, tail)
    return iv_mul(iv_mul(tot, tuple(m['c'])), (Fr(sgn), Fr(sgn)))


def _check_series_method(method, m):
    """Check the hypotheses of the tail proof before any summation."""
    s, al, f, L = m['s'], m['al'], m['f'], m['L']
    need(type(s) in (int, Fr) and type(al) in (int, Fr) and type(L) is int
         and type(f) is list, 'bad series factors')
    if method == 'ratio':
        return  # _g_ratio checks L == 0 and proves the full ratio bound.
    # The other three tail proofs omit the exponential and factorial factors.
    need(not f and al == 0, 'unexpected exponential or factorial factor')
    need(s == (-1 if method == 'alternating' else 1), 'wrong series multiplier')
    need((L != 0) == (method == 'log_integral'), 'wrong log factor')


def k_series(c):
    """Each group replayed with this checker's own arithmetic; the claimed interval must contain the
    sum of the replayed group enclosures.  (The split of the term string into monomials is not
    re-derived here; see SOUNDNESS.md.)"""
    need(isinstance(c['k0'], int) and c['k0'] >= 0, 'k0')
    tot = (Fr(0), Fr(0))
    for g in c['groups']:
        need(g['k0'] == c['k0'], 'k0')
        f = {'rational': _g_rational, 'alternating': _g_alternating, 'ratio': _g_ratio,
             'log_integral': _g_log}[g['method']]
        _check_series_method(g['method'], g['mono'])
        tot = iv_add(tot, f(g))
    lo, hi = c['interval']
    return lo <= tot[0] and tot[1] <= hi


def k_bundle(c):
    return bool(c['parts']) and all(KINDS[x['kind']](x) is True for x in c['parts'])


KINDS = {'bundle': k_bundle, 'graeffe_mahler': k_graeffe_mahler, 'complex_refine': k_complex_refine, 'squarefree': k_squarefree, 'real_count': k_real_count, 'real_isolation': k_real_isolation,
         'real_enclosure': k_real_enclosure, 'unit_circle': k_unit_circle, 'box_count': k_box_count,
         'box_isolation': k_box_isolation, 'complex_isolation': k_complex_isolation, 'mahler': k_mahler,
         'cyclotomic_part': k_cyclotomic_part, 'mahler_exact': k_mahler_exact,
         'trace': k_trace, 'classify': k_classify, 'power_sums': k_power_sums,
         'series': k_series}


def check_certificate(cert):
    """True iff the certificate replays; False on any failed or malformed claim."""
    try:
        if cert.get('format') != 'quod-exactcore/1':
            return False
        return KINDS[cert['kind']](cert) is True
    except Exception:
        return False
