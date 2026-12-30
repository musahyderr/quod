"""Integer polynomial kernel: results, exact arithmetic, certified remainder chains.

Polynomials are lists of ints, lowest degree first.  Nothing here uses floats.
"""
from fractions import Fraction
from math import gcd

INF, NINF = 'inf', '-inf'
FORMAT = 'quod-exactcore/1'


class Result:
    """status: 'EXACT' | 'BOUNDED' | 'REFUSED'.  A refusal carries a reason and no value."""
    __slots__ = ('status', 'value', 'certificate', 'reason')

    def __init__(self, status, value=None, certificate=None, reason=None):
        self.status, self.value, self.certificate, self.reason = status, value, certificate, reason

    @property
    def refused(self):
        return self.status == 'REFUSED'

    def __repr__(self):
        if self.refused:
            return 'Result(REFUSED: %s)' % self.reason
        return 'Result(%s, %r)' % (self.status, self.value)


class Refusal(Exception):
    """Raised internally; converted to a REFUSED Result at the API boundary."""


def refusing(fn):
    def wrapper(*args, **kw):
        try:
            res = fn(*args, **kw)
            if isinstance(res.certificate, dict):
                res.certificate.setdefault('format', FORMAT)
            return res
        except Refusal as e:
            return Result('REFUSED', reason=str(e))
        except Exception as e:                      # never crash, never guess
            return Result('REFUSED', reason='internal error: %s: %s' % (type(e).__name__, e))
    wrapper.__name__, wrapper.__doc__ = fn.__name__, fn.__doc__
    return wrapper


# ---------- basic polynomial arithmetic over Z ----------

def trim(p):
    p = list(p)
    while p and p[-1] == 0:
        p.pop()
    return p


def check_int_poly(p):
    if not isinstance(p, (list, tuple)) or not all(isinstance(c, int) and not isinstance(c, bool) for c in p):
        raise Refusal('coefficients must be a list of Python ints (lowest degree first)')
    p = trim(p)
    if not p:
        raise Refusal('zero polynomial: every number is a root')
    return p


def deg(p):
    return len(p) - 1


def deriv(p):
    return [i * p[i] for i in range(1, len(p))]


def mul(a, b):
    if not a or not b:
        return []
    out = [0] * (len(a) + len(b) - 1)
    for i, x in enumerate(a):
        if x:
            for j, y in enumerate(b):
                out[i + j] += x * y
    return out


def content(p):
    g = 0
    for c in p:
        g = gcd(g, c)
    return g


def primitive(p):
    """Primitive part with positive leading coefficient."""
    p = trim(p)
    g = content(p)
    if p[-1] < 0:
        g = -g
    return [c // g for c in p]


def pseudo_divmod(a, b):
    """Return (m, Q, R) with m > 0, m*a = Q*b + R, deg R < deg b; m = |lc b|^(deg a - deg b + 1)."""
    a, b = trim(a), trim(b)
    db, lb = deg(b), b[-1]
    e = deg(a) - db + 1
    if e <= 0:
        return 1, [], a
    r, q = a[:], [0] * e
    for k in range(e - 1, -1, -1):
        top = r[db + k] if db + k < len(r) else 0
        q = [lb * x for x in q]
        q[k] += top
        r = [lb * x for x in r]
        if top:
            for j in range(db + 1):
                r[j + k] -= top * b[j]
    if lb < 0 and e % 2 == 1:
        q, r = [-x for x in q], [-x for x in r]
    return abs(lb) ** e, q, trim(r)


def div_exact(a, b):
    """Exact quotient in Z[x]; raises Refusal if b does not divide a over Z."""
    a, b = trim(a), trim(b)
    if deg(a) < deg(b):
        if a:
            raise Refusal('internal: inexact polynomial division')
        return []
    r, q = a[:], [0] * (deg(a) - deg(b) + 1)
    for k in range(len(q) - 1, -1, -1):
        c, rem = divmod(r[deg(b) + k], b[-1])
        if rem:
            raise Refusal('internal: inexact polynomial division')
        q[k] = c
        for j in range(len(b)):
            r[j + k] -= c * b[j]
    if any(r):
        raise Refusal('internal: inexact polynomial division')
    return q


def taylor_shift1(p):
    """p(x + 1)."""
    a = list(p)
    n = len(a) - 1
    for i in range(n):
        for j in range(n - 1, i - 1, -1):
            a[j] += a[j + 1]
    return a


def compose_affine(p, a, w):
    """Integer polynomial proportional (positive factor) to p(a + w*x), a, w rational."""
    a, w = Fraction(a), Fraction(w)
    c = [Fraction(x) for x in p]
    n = len(c) - 1
    for i in range(n):                           # Taylor shift by a
        for j in range(n - 1, i - 1, -1):
            c[j] += a * c[j + 1]
    pw = Fraction(1)
    for k in range(len(c)):
        c[k] *= pw
        pw *= w
    L = 1
    for x in c:
        L = L * x.denominator // gcd(L, x.denominator)
    return [int(x * L) for x in c]


# ---------- exact evaluation ----------

def sign(x):
    return (x > 0) - (x < 0)


def value_at(p, x):
    """p(x) as a Fraction, x rational (int or Fraction)."""
    x = Fraction(x)
    n, d = x.numerator, x.denominator
    s, dp = 0, 1
    for c in reversed(p):            # homogeneous Horner: sum c_i n^i d^(N-i)
        s = s * n + c * dp
        dp *= d
    return Fraction(s, d ** (len(p) - 1)) if p else Fraction(0)


def sign_at(p, x):
    p = trim(p)
    if not p:
        return 0
    if x == INF:
        return sign(p[-1])
    if x == NINF:
        return sign(p[-1]) * (-1) ** deg(p)
    x = Fraction(x)
    n, d = x.numerator, x.denominator
    s, dp = 0, 1
    for c in reversed(p):
        s = s * n + c * dp
        dp *= d
    return sign(s)


def variations(signs):
    v, last = 0, 0
    for s in signs:
        if s:
            s = 1 if s > 0 else -1
            if last and s != last:
                v += 1
            last = s
    return v


# ---------- certified remainder chains ----------

def build_chain(A, B):
    """Signed remainder chain S0=A, S1=B, ... with steps (m, Q, kappa):

        m*S[i-1] = Q*S[i] - kappa*S[i+1],  m > 0, kappa > 0, deg S[i+1] < deg S[i]
        last step: m*S[-2] = Q*S[-1]   (kappa = 0), so S[-1] ~ gcd(A, B).

    kappa is the subresultant divisor (Collins/Brown) when it divides exactly,
    otherwise the content; either way the identity alone carries the proof.
    Since every S[i+1] is a negative multiple of rem(S[i-1], S[i]), this is a
    (generalised) Sturm sequence.
    """
    S = [trim(A), trim(B)]
    if not S[0] or not S[1]:
        raise Refusal('internal: chain of a zero polynomial')
    steps = []
    psi, prev_d, subres = 1, None, True
    while True:
        a, b = S[-2], S[-1]
        if deg(a) < deg(b):                       # first step of a generalised chain
            steps.append((1, [], 1))
            S.append([-c for c in a])
            psi, prev_d = 1, None
            continue
        m, Q, R = pseudo_divmod(a, b)
        if not R:
            steps.append((m, Q, 0))
            return S, steps
        d = deg(a) - deg(b)
        kappa = None
        if subres:
            if prev_d is None:
                beta = 1
                new_psi = 1
            else:
                la = abs(a[-1])
                if prev_d >= 1:
                    num, den = la ** prev_d, psi ** (prev_d - 1)
                    new_psi = num // den if num % den == 0 else None
                else:
                    new_psi = psi
                beta = None if new_psi is None else la * new_psi ** d
            if beta and all(c % beta == 0 for c in R):
                kappa, psi, prev_d = beta, new_psi, d
            else:
                subres = False
        if kappa is None:
            kappa = content(R)
        S.append([-(c // kappa) for c in R])
        steps.append((m, Q, kappa))


def chain_variations(S, x):
    return variations([sign_at(s, x) for s in S])


def divided_chain(S):
    """S[i] / gcd up to one common constant factor: Sturm sequence of the square-free part of S[0]."""
    G = primitive(S[-1])
    if len(G) == 1:
        return [list(s) for s in S]
    return [div_exact(s, G) for s in S]


def root_bound_pow2(p):
    """Smallest 2^m with |a_n| t^n > sum_{i<n} |a_i| t^i for all t >= 2^m: every root has |z| < 2^m."""
    p = trim(p)
    n = deg(p)
    m = 0
    while True:
        t = 1 << m
        if abs(p[-1]) * t ** n > sum(abs(c) * t ** i for i, c in enumerate(p[:-1])):
            return t
        m += 1
