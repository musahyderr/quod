"""Rigorous enclosures of closed real expressions at a chosen precision, for comparisons that ordinary enclosures leave undecided.

Numbers are exact rationals. After every step the ends are rounded outwards to `bits` significant bits (dyadic rationals). Roots use
integer nth roots; exp and ln use Taylor and atanh series with bounded remainders; pi uses Machin's formula in fixed point with a
counted error. No floating point is involved, so every enclosure is a proof. Supported: numbers, + - * / ^, sqrt, cbrt, root, exp,
ln, log (one or two arguments), log2, log10, abs, pi, e, and lets built from these. Anything else raises Unsupported.

decide() can prove < <= > >= and !=, and prove = false. It never proves = (or <= between equal values): equal values give
enclosures that always overlap, so such a comparison stays undecided, whatever the precision."""
import time
from fractions import Fraction as F


class Unsupported(Exception):
    pass


class _Late(Exception):
    pass


_DEADLINE = [float('inf')]


def _tick():
    if time.time() > _DEADLINE[0]:
        raise _Late()


START, CAP = 128, 1 << 15  # bits: doubled each round from START while it is at most CAP


def _down(q, p):
    """The largest rational with p significant bits that is <= q."""
    q = F(q)
    if q == 0:
        return q
    s = p - (abs(q.numerator).bit_length() - q.denominator.bit_length())
    if s >= 0:
        return F((q.numerator << s) // q.denominator, 1 << s)
    return F((q.numerator // (q.denominator << -s)) << -s)


def _up(q, p):
    return -_down(-F(q), p)


def _iroot(n, k):
    """floor(n^(1/k)) for an integer n >= 0"""
    if n < 2:
        return n
    x = 1 << -(-n.bit_length() // k)  # >= the root
    while True:
        y = ((k - 1) * x + n // x ** (k - 1)) // k
        if y >= x:
            return x
        x = y


def _mul(a, b, p):
    c = [a[0] * b[0], a[0] * b[1], a[1] * b[0], a[1] * b[1]]
    return _down(min(c), p), _up(max(c), p)


def _div(a, b, p):
    if b[0] <= 0 <= b[1]:
        raise Unsupported('division by an enclosure of 0')
    return _mul(a, (_down(1 / b[1], p), _up(1 / b[0], p)), p)


def _pospow(x, n, p, up):
    """x^n for x >= 0 and an integer n >= 0, rounded down (or up) at every step"""
    r, b = F(1), F(x)
    rnd = _up if up else _down
    while n:
        if n & 1:
            r = rnd(r * b, p)
        n >>= 1
        if n:
            b = rnd(b * b, p)
    return r


def _ipow(a, n, p):
    if n < 0:
        return _div((F(1), F(1)), _ipow(a, -n, p), p)
    lo, hi = a
    if n % 2 == 1 or lo >= 0:
        f = lambda x, up: _pospow(x, n, p, up) if x >= 0 else -_pospow(-x, n, p, not up)
        return f(lo, False), f(hi, True)
    if hi <= 0:
        return _pospow(-hi, n, p, False), _pospow(-lo, n, p, True)
    return F(0), _pospow(max(-lo, hi), n, p, True)


def _root_pos(x, k, p, up):
    """x^(1/k) for x >= 0, rounded down or up"""
    if x == 0:
        return F(0)
    e = abs(x.numerator).bit_length() - x.denominator.bit_length()
    s = p - e // k + 1
    y = x * F(2) ** (k * s)
    n = (-(-y.numerator // y.denominator)) if up else y.numerator // y.denominator
    r = _iroot(n, k)
    if up and r ** k < n:
        r += 1
    return F(r) / F(2) ** s


def _root(a, k, p, odd_negative=False):
    lo, hi = a
    if lo < 0:
        if not (odd_negative and k % 2 == 1):
            raise Unsupported('even root of a negative number')
        f = lambda x, up: _root_pos(x, k, p, up) if x >= 0 else -_root_pos(-x, k, p, not up)
        return f(lo, False), f(hi, True)
    return _root_pos(lo, k, p, False), _root_pos(hi, k, p, True)


def _exp_point(r, p):
    """an enclosure of exp(r) for a rational r"""
    s = 0
    while abs(r) / 2 ** s > F(1, 2):
        s += 1
    t = r / 2 ** s  # |t| <= 1/2
    w = p + s + 16
    tt = (t, t)
    total, term, k = (F(1), F(1)), (F(1), F(1)), 0
    while True:
        _tick()
        k += 1
        term = _mul(term, tt, w)
        term = (_down(term[0] / k, w), _up(term[1] / k, w)) if term[0] <= term[1] else term
        m = max(abs(term[0]), abs(term[1]))
        if m < F(1, 2 ** (w + 2)):
            break  # |remainder from here| <= 2*m: the tail is a series with ratio <= 1/2
        total = (_down(total[0] + term[0], w), _up(total[1] + term[1], w))
    total = (_down(total[0] - 2 * m, w), _up(total[1] + 2 * m, w))
    for _ in range(s):
        total = (_down(total[0] * total[0], w), _up(total[1] * total[1], w))
    return _down(total[0], p), _up(total[1], p)


def _atanh_point(z, w):
    """an enclosure of atanh(z) for a rational 0 <= z <= 1/3"""
    z2 = (z * z, z * z)
    zp = (z, z)
    total, j = (F(0), F(0)), 0
    while True:
        _tick()
        term = (_down(zp[0] / (2 * j + 1), w), _up(zp[1] / (2 * j + 1), w))
        if term[1] < F(1, 2 ** (w + 2)):
            break  # the remainder is at most term/(1 - z^2) <= 9/8 term
        total = (_down(total[0] + term[0], w), _up(total[1] + term[1], w))
        zp = _mul(zp, z2, w)
        j += 1
    return total[0], _up(total[1] + term[1] * F(9, 8), w)


_LN2 = {}


def _ln2(w):
    if w not in _LN2:
        a = _atanh_point(F(1, 3), w)
        _LN2[w] = (2 * a[0], 2 * a[1])
    return _LN2[w]


def _ln_point(q, p):
    """an enclosure of ln(q) for a rational q > 0"""
    k = q.numerator.bit_length() - q.denominator.bit_length()
    m = q / F(2) ** k
    while m < 1:
        m, k = m * 2, k - 1
    while m >= 2:
        m, k = m / 2, k + 1
    w = p + abs(k).bit_length() + 16
    a = _atanh_point((m - 1) / (m + 1), w)
    l2 = _ln2(w)
    kk = (k * l2[0], k * l2[1]) if k >= 0 else (k * l2[1], k * l2[0])
    return _down(kk[0] + 2 * a[0], p), _up(kk[1] + 2 * a[1], p)


_PI = {}


def _pi(p):
    if p not in _PI:
        w = p + 24

        def atan_inv(x):
            one, x2 = 1 << w, x * x
            xp, s, j, n = one // x, 0, 0, 0
            while xp:
                _tick()
                t = xp // (2 * j + 1)
                s = s + t if j % 2 == 0 else s - t
                xp //= x2
                j += 1
            return s, 3 * j + 3  # xp is off by less than 2 and each term by less than 3; the tail after a zero xp is below 1
        a, ea = atan_inv(5)
        b, eb = atan_inv(239)
        s, err = 16 * a - 4 * b, 16 * ea + 4 * eb
        _PI[p] = (_down(F(s - err, 1 << w), p), _up(F(s + err, 1 << w), p))
    return _PI[p]


def _exact(ast):
    """the exact rational value of a small exponent expression, or None"""
    k = ast[0] if isinstance(ast, tuple) else None
    if k == 'num':
        return F(ast[1])
    if k == 'neg':
        v = _exact(ast[1])
        return None if v is None else -v
    if k == 'bin' and ast[1] in '+-*/':
        a, b = _exact(ast[2]), _exact(ast[3])
        if a is None or b is None or ast[1] == '/' and b == 0:
            return None
        return {'+': a + b, '-': a - b, '*': a * b, '/': a / b if b else None}[ast[1]]
    return None


def enclose(ast, lets, p, memo=None, seen=()):
    """(lo, hi), rationals with lo <= value <= hi, for a closed expression, at about p significant bits"""
    memo = {} if memo is None else memo
    k = ast[0] if isinstance(ast, tuple) else None
    if k == 'num':
        q = F(ast[1])
        return _down(q, p), _up(q, p)
    if k == 'name':
        n = ast[1]
        if n in lets:
            if n in seen:
                raise Unsupported('a let that refers to itself')
            if n not in memo:
                memo[n] = enclose(lets[n], lets, p, memo, seen + (n,))
            return memo[n]
        if n == 'pi':
            return _pi(p)
        if n == 'e':
            return _exp_point(F(1), p)
        raise Unsupported('name %s' % n)
    if k == 'neg':
        a = enclose(ast[1], lets, p, memo, seen)
        return -a[1], -a[0]
    if k == 'bin':
        op = ast[1]
        if op == '^':
            q = _exact(ast[3])
            if q is not None:
                a = enclose(ast[2], lets, p, memo, seen)
                if q.denominator == 1:
                    return _ipow(a, int(q), p)
                return _ipow(_root(a, q.denominator, p), q.numerator, p)
            a, b = enclose(ast[2], lets, p, memo, seen), enclose(ast[3], lets, p, memo, seen)
            if a[0] <= 0:
                raise Unsupported('a power with a base that may be <= 0 and an irrational exponent')
            return _exp_iv(_mul(b, _ln_iv(a, p), p), p)
        a, b = enclose(ast[2], lets, p, memo, seen), enclose(ast[3], lets, p, memo, seen)
        if op == '+':
            return _down(a[0] + b[0], p), _up(a[1] + b[1], p)
        if op == '-':
            return _down(a[0] - b[1], p), _up(a[1] - b[0], p)
        if op == '*':
            return _mul(a, b, p)
        if op == '/':
            return _div(a, b, p)
        raise Unsupported('operator %s' % op)
    if k == 'call':
        f, args = ast[1], ast[2]
        xs = [enclose(a, lets, p, memo, seen) for a in args] if f != 'root' else [enclose(args[0], lets, p, memo, seen)]
        if f == 'sqrt' and len(xs) == 1:
            return _root(xs[0], 2, p)
        if f == 'cbrt' and len(xs) == 1:
            return _root(xs[0], 3, p, odd_negative=True)
        if f == 'root' and len(args) == 2:
            n = _exact(args[1])
            if n is None or n.denominator != 1 or n < 1:
                raise Unsupported('root degree')
            return _root(xs[0], int(n), p)
        if f == 'exp' and len(xs) == 1:
            return _exp_iv(xs[0], p)
        if f in ('ln', 'log') and len(xs) == 1:
            return _ln_iv(xs[0], p)
        if f == 'log' and len(xs) == 2:
            return _div(_ln_iv(xs[0], p), _ln_iv(xs[1], p), p)
        if f in ('log2', 'log10') and len(xs) == 1:
            return _div(_ln_iv(xs[0], p), _ln_iv((F(2), F(2)) if f == 'log2' else (F(10), F(10)), p), p)
        if f in ('sin', 'cos', 'atan') and len(xs) == 1:
            return _trig_iv(f, xs[0], p)
        if f == 'abs' and len(xs) == 1:
            lo, hi = xs[0]
            return (lo, hi) if lo >= 0 else (-hi, -lo) if hi <= 0 else (F(0), max(-lo, hi))
        raise Unsupported('function %s' % f)
    raise Unsupported('expression %s' % (k,))


def _alternating(x, p, first, step):
    """an enclosure of the sum of an alternating series for a rational x: `first` is the first term and step(term, k)
    the next one. Valid when the magnitudes of the true terms decrease (|x| <= 1 for the series below): the sum then lies
    within the first omitted term of a partial sum. Every term is an outward rounded interval holding the true term."""
    w = p + 16
    total, term, k = (F(0), F(0)), (_down(first, w), _up(first, w)), 0
    while True:
        _tick()
        m = max(abs(term[0]), abs(term[1]))
        if m < F(1, 2 ** (w + 2)):
            break
        total = (_down(total[0] + term[0], w), _up(total[1] + term[1], w))
        k += 1
        term = step(term, k, w)
    return _down(total[0] - m, p), _up(total[1] + m, p)


def _sin_point(x, p):
    """sin x = x - x^3/3! + x^5/5! - ..., rational |x| <= 1"""
    x2 = -x * x
    return _alternating(x, p, x, lambda t, k, w: _mul(t, (_down(x2 / ((2 * k) * (2 * k + 1)), w), _up(x2 / ((2 * k) * (2 * k + 1)), w)), w))


def _cos_point(x, p):
    """cos x = 1 - x^2/2! + x^4/4! - ..., rational |x| <= 1"""
    x2 = -x * x
    return _alternating(x, p, F(1), lambda t, k, w: _mul(t, (_down(x2 / ((2 * k - 1) * (2 * k)), w), _up(x2 / ((2 * k - 1) * (2 * k)), w)), w))


def _atan_point(x, p):
    """atan x = x - x^3/3 + x^5/5 - ..., rational |x| <= 1/2: the k-th term is x^(2k+1)/(2k+1); the powers are carried
    in the closure so each term is computed from an enclosure of the exact power"""
    x2, pw = -x * x, [(x, x)]

    def step(t, k, w):
        pw[0] = _mul(pw[0], (_down(x2, w), _up(x2, w)), w)
        a, b = pw[0][0] / (2 * k + 1), pw[0][1] / (2 * k + 1)
        return _down(min(a, b), w), _up(max(a, b), w)
    return _alternating(x, p, x, step)


def _trig_iv(f, a, p):
    """sin and cos on [-1, 1], where sin increases and cos is even and decreases in |x|; atan on [-1/2, 1/2], where it
    increases. Other arguments are not supported (the series bound needs decreasing terms)."""
    lo, hi = a
    if f == 'atan':
        if lo < F(-1, 2) or hi > F(1, 2):
            raise Unsupported('atan outside [-1/2, 1/2]')
        return _atan_point(lo, p)[0], _atan_point(hi, p)[1]
    if lo < -1 or hi > 1:
        raise Unsupported('%s outside [-1, 1]' % f)
    if f == 'sin':
        return _sin_point(lo, p)[0], _sin_point(hi, p)[1]
    near, far = (lo, hi) if lo >= 0 else (hi, lo) if hi <= 0 else (F(0), lo if -lo > hi else hi)
    return _cos_point(far, p)[0], min(F(1), _cos_point(near, p)[1])


def _exp_iv(a, p):
    return _exp_point(a[0], p)[0], _exp_point(a[1], p)[1]


def _ln_iv(a, p):
    if a[0] <= 0:
        raise Unsupported('ln of a number that may be <= 0')
    return _ln_point(a[0], p)[0], _ln_point(a[1], p)[1]


def _cmp(op, a, b):
    if op == '<':
        return True if a[1] < b[0] else False if a[0] >= b[1] else None
    if op == '<=':
        return True if a[1] <= b[0] else False if a[0] > b[1] else None
    if op == '>':
        return _cmp('<', b, a)
    if op == '>=':
        return _cmp('<=', b, a)
    if op == '=':
        return False if a[1] < b[0] or b[1] < a[0] else None  # never true: closeness is no proof
    if op == '!=':
        return True if a[1] < b[0] or b[1] < a[0] else None
    raise Unsupported('comparison %s' % op)


def truth(ast, lets, p, memo):
    """True, False or None (undecided) for a comparison, or and/or/not of comparisons"""
    k = ast[0] if isinstance(ast, tuple) else None
    if k == 'cmp':
        ops, xs = ast[1], ast[2]
        vs = [enclose(x, lets, p, memo) for x in xs]
        rs = [_cmp(op, vs[i], vs[i + 1]) for i, op in enumerate(ops)]
        return False if False in rs else None if None in rs else True
    if k == 'not':
        r = truth(ast[1], lets, p, memo)
        return None if r is None else not r
    if k in ('and', 'or'):
        rs = [truth(x, lets, p, memo) for x in ast[1:]]
        if k == 'and':
            return False if False in rs else None if None in rs else True
        return True if True in rs else None if None in rs else False
    raise Unsupported('not a comparison')


def decide(ast, lets, deadline):
    """(verdict, bits): the truth of a comparison with the precision doubled from START up to CAP while the next round
    (about 6x the last one: the cost grows like bits^2.2) fits before the deadline; verdict None if it stays undecided or is not supported."""
    p, took = START, 0.0
    _DEADLINE[0] = deadline
    try:
        while p <= CAP and time.time() + 6 * took < deadline:
            t = time.time()
            try:
                r = truth(ast, lets, p, {})
            except (Unsupported, ZeroDivisionError, RecursionError, _Late):
                return None, p
            if r is not None:
                return r, p
            took = time.time() - t
            p *= 2
    finally:
        _DEADLINE[0] = float('inf')
    return None, p


def floor_of(ast, lets, deadline):
    """The floor of a closed expression: ('exact', k) with k <= value < k + 1 proved by an enclosure (lo, hi) with
    k <= lo and hi < k + 1, or ('between', a, b) when the best enclosure leaves the floors a..b open (an exact integer
    value is never separated from the integer below it), or None when the expression is not supported. Displayed
    decimals are never used: the floors come from the rational ends of a rigorous enclosure."""
    import math
    p, took, best = START, 0.0, None
    _DEADLINE[0] = deadline
    try:
        while p <= CAP and time.time() + 6 * took < deadline:
            t = time.time()
            try:
                lo, hi = enclose(ast, lets, p, {})
            except (Unsupported, ZeroDivisionError, RecursionError):
                return None
            except _Late:
                break
            a, b = math.floor(lo), math.floor(hi)
            if a == b:
                return 'exact', a
            best = ('between', a, b)
            took = time.time() - t
            p *= 2
    finally:
        _DEADLINE[0] = float('inf')
    return best
