"""Is a greatest or least value reached, or only approached?

A continuous function on a closed bounded set has a greatest value. The search leaves boxes that may
still hold a value above the best one found. If every such box is bounded, away from excluded ends, and
the conditions there are closed (<=, >=, =) between continuous expressions, the supremum is reached.
Everything else is "not proved": a refusal, never a claim that it is not reached."""
import math
from fractions import Fraction
from .interval import I, EmptyDomain
from .evaluate import FlkError, Inconclusive, Inexact, NoValue, creal
from . import symdiff

CONTINUOUS = {'sin', 'cos', 'tan', 'cot', 'sec', 'csc', 'exp', 'log', 'ln', 'sqrt', 'cbrt', 'asin', 'acos', 'atan', 'acot',
              'sinh', 'cosh', 'tanh', 'abs', 'norm', 'dot', 'cross', 'det', 'integral', 'smooth', 'floor', 'ceil', 'frac',
              'sgn', 'mod', 'cases', 'min', 'max', 're', 'im', 'conj'}  # the jumps of some are listed by symdiff.breaks
BAD = (EmptyDomain, FlkError, Inexact, Inconclusive, ZeroDivisionError, OverflowError, TypeError, ValueError, KeyError)


def unrolled(e):
    """e with short sums and products over fixed integers written out."""
    if isinstance(e, list):
        return [unrolled(q) for q in e]
    if not isinstance(e, tuple):
        return e
    if e[0] == 'comp' and e[1] in ('sum', 'prod') and e[4] is None and len(e[3]) == 1 and e[3][0][1][0] == 'range':
        name, (_, a, b) = e[3][0]
        a, b = symdiff.fold(a), symdiff.fold(b)
        if isinstance(name, str) and a[0] == b[0] == 'num' and 0 <= b[1] - a[1] <= 60 \
                and a[1] == int(a[1]) and b[1] == int(b[1]):  # E11: never shorten a range with a fractional end
            terms = [unrolled(symdiff.subst(e[2], {name: ('num', a[1] + k)})) for k in range(int(b[1] - a[1]) + 1)]
            out = terms[0]
            for t in terms[1:]:
                out = ('bin', '+' if e[1] == 'sum' else '*', out, t)
            return out
    return tuple(unrolled(q) for q in e)


def known(e):
    """Only functions whose jumps are known?"""
    if isinstance(e, list):
        return all(known(q) for q in e)
    if not isinstance(e, tuple):
        return True
    if e[0] == 'call' and e[1] in ('mean', 'variance'):
        # On a fixed nonempty list these are polynomials in the entries.
        # Keep checking every entry for jumps, poles and domain boundaries.
        args = e[2]
        return len(args) == 1 and args[0][0] == 'list' and bool(args[0][1]) and known(args[0])
    if e[0] == 'call' and e[1] not in CONTINUOUS:
        return False
    if e[0] == 'comp':
        return False
    return all(known(q) for q in e[1:])


def continuous(ev, e, names, env):
    """Is e certainly continuous on the box env (as a function of names)?"""
    if not any(symdiff.free_in(e, n) for n in names):
        return True
    if not known(e):
        return False
    whole = ev.ev(e, env)
    for v in whole if isinstance(whole, list) else [whole]:
        if not I.of(creal(v)).width < math.inf:
            return False
    ev.unsure = False
    ev.ev(e, env)
    if ev.unsure:  # a derivative that may not exist somewhere in the box
        return False
    for n in names:
        for kind, group in enumerate(symdiff.breaks(e, n, jumps=True)):
            for u in group:
                U = I.of(creal(ev.ev(u, env)))
                if kind == 2:
                    if not math.ceil(U.lo) > U.hi:
                        return False
                elif U.lo <= 0 <= U.hi and kind != 0:
                    return False
    return True


def has_value(ev, e, names, env):
    """Do the points of the box where e has a value form a closed set? Not beside a pole or the start of a logarithm."""
    for n in names:
        _, _, _, poles, logs = symdiff.breaks(e, n)
        for u in poles + logs:
            U = I.of(creal(ev.ev(u, env)))
            if U.lo <= 0 <= U.hi:
                return False
    return True


def closed(ev, g, names, env):
    """Do the points of the box that satisfy g form a closed set?"""
    now = ev.ev(g, env)
    if now is True and g[:2] == ('comp', 'any'):
        # The aggregate is true via a witness, not a strict disjunction.
        # Check a single fixed item over the entire remaining box.
        _, _, body, gens, cond = g
        if len(gens) != 1 or cond is not None or body[0] != 'cmp':
            return False
        name, items = gens[0]
        if not isinstance(name, str) or items[0] != 'range' or any(t[0] != 'num' for t in items[1:]):
            return False
        for item in ev.iterate(ev.ev(items, env)):
            ev.tick()
            here = dict(env, **{name: item})
            edge, ev.unsure = ev.unhandled(), False
            try:
                if ev.ev(body, here) is True and not ev.unsure and edge == ev.unhandled():
                    return True
            except (EmptyDomain, NoValue, ZeroDivisionError):
                continue
        return False
    if now is False or now is True and g[0] != 'cmp' and has_value(ev, g, names, env):
        return True  # all of the box or nothing
    if g[0] in ('and', 'or'):
        return closed(ev, g[1], names, env) and closed(ev, g[2], names, env)
    if g[0] != 'cmp':
        return False
    for op, a, b in zip(g[1], g[2], g[2][1:]):
        if ev.ev(('cmp', [op], [a, b]), env) is True and op != 'in':
            ev.unsure = False
            ev.ev(a, env), ev.ev(b, env)
            if not ev.unsure and has_value(ev, a, names, env) and has_value(ev, b, names, env):
                continue
        if op not in ('<=', '>=', '=') or not (continuous(ev, a, names, env) and continuous(ev, b, names, env)):
            return False
    return True


def _slope(e, x):
    """Prove e = r*x + b with rational r and x-independent b, without cancellation."""
    from .solve import _affine
    if not symdiff.free_in(e, x):
        return Fraction(0)
    line = _affine(e, x)
    if line is not None:
        return line[0]
    if e[0] == 'neg':
        r = _slope(e[1], x)
        return -r if r is not None else None
    if e[0] == 'bin' and e[1] in ('+', '-'):
        a, b = (_slope(t, x) for t in e[2:])
        if a is not None and b is not None:
            return a + b if e[1] == '+' else a - b
    return None


def _period(e, x):
    """A multiplier of 2*pi, or None. A zero derivative between jumps is insufficient."""
    from .solve import _affine
    if not symdiff.free_in(e, x):
        return 1
    if e[0] == 'call' and e[1] in ('sin', 'cos', 'tan', 'cot', 'sec', 'csc') and len(e[2]) == 1:
        slope = _slope(e[2][0], x)
        return None if slope is None else slope.denominator
    if e[0] in ('name', 'comp'):
        return None
    if e[0] == 'bin':
        line = _affine(e, x)
        if line is not None and not line[0]:
            return 1  # e.g. 0*x, with no variable denominator
    n = 1
    for part in e[1:]:
        for child in part if isinstance(part, list) else [part]:
            if isinstance(child, tuple):
                k = _period(child, x)
                if k is None:
                    return None
                n = math.lcm(n, k)
    return n


def periodic(e, x):
    return _period(e, x) is not None


def turns(es, x):
    """Check the objective and every constraint before shortening a search."""
    n = 1
    for e in es:
        k = _period(e, x)
        if k is None:
            return 0
        n = math.lcm(n, k)
        if n > 60:
            return 0
    return n if any(symdiff.free_in(e, x) for e in es) else 0


def step_peak(ev, target, givens, x, sgn):
    """Exact extrema on R for a trig function of constant branches with affine tests."""
    from .solve import _affine
    if target[0] != 'call' or target[1] not in ('sin', 'cos') or len(target[2]) != 1:
        return None
    fn, phase = target[1], target[2][0]
    if fn in ev.defs or fn in ev.odes or x == 'pi' or 'pi' in ev.lets:
        return None

    # A shifted integer step need not repeat. A single exact zero of its
    # real phase attains the universal upper bound of cosine.
    if fn == 'cos' and sgn == 1 and not givens and phase[:2] == ('bin', '-'):
        step, shift = phase[2:]
        if (step[0] == 'call' and step[1] in ('sgn', 'floor', 'ceil') and len(step[2]) == 1
                and step[1] not in ev.defs and step[1] not in ev.odes and shift[0] == 'num'):
            line = _affine(step[2][0], x)
            if line and line[0]:
                p = (shift[1] - line[1]) / line[0]
                if ev.ev(phase, {x: p}) == 0:
                    return Fraction(1), p
        return None

    if phase[:2] != ('call', 'cases') or len(phase[2]) % 2 != 1:
        return None
    args = phase[2]
    cuts = set()
    for test in list(givens) + args[:-1:2]:
        if test[0] != 'cmp' or len(test[1]) != 1 or test[1][0] not in ('<', '<=', '>', '>=', '=', '!='):
            return None
        line = _affine(('bin', '-', *test[2]), x)
        if line is None:
            return None
        if line[0]:
            cuts.add(-line[1] / line[0])
    if not cuts or len(cuts) > 64:
        return None
    edges = sorted(cuts)
    # Signs are fixed on the open cells. Test singleton edges separately.
    points = [edges[0]-1, edges[-1]+1] + edges + [(a+b)/2 for a, b in zip(edges, edges[1:])]
    best = None
    for p in points:
        ev.tick()
        if not all(ev.ev(g, {x: p}) is True for g in givens):
            continue
        branch = next((args[i+1] for i in range(0, len(args)-1, 2)
                       if ev.ev(args[i], {x: p}) is True), args[-1])
        line = _affine(branch, 'pi')
        if line is None or line[1]:
            return None
        q = (line[0] if fn == 'cos' else line[0] - Fraction(1, 2)) % 2
        v = COS.get(min(q, 2-q))
        if v is None:
            return None
        if best is None or sgn*v > sgn*best[0]:
            best = Fraction(v), p
    return best


def poly(e, x):
    """The rational coefficients (constant first) of a polynomial in x, or None."""
    if e[0] == 'num':
        return [Fraction(e[1])]
    if e == ('name', x):
        return [Fraction(0), Fraction(1)]
    if e[0] == 'neg':
        a = poly(e[1], x)
        return a and [-c for c in a]
    if e[0] != 'bin':
        return None
    a, b = poly(e[2], x), poly(e[3], x)
    if a is None or b is None:
        return None
    if e[1] in '+-':
        a, b = a + [Fraction(0)] * (len(b) - len(a)), b + [Fraction(0)] * (len(a) - len(b))
        r = [p + q if e[1] == '+' else p - q for p, q in zip(a, b)]
    elif e[1] == '*':
        r = [Fraction(0)] * (len(a) + len(b) - 1)
        for i, p in enumerate(a):
            for j, q in enumerate(b):
                r[i + j] += p * q
    elif e[1] == '/' and len(b) == 1 and b[0]:
        r = [p / b[0] for p in a]
    elif e[1] == '^' and len(b) == 1 and b[0].denominator == 1 and 0 <= b[0] <= 40:
        r = [Fraction(1)]
        for _ in range(int(b[0])):
            r = poly(('bin', '*', _back(r, x), _back(a, x)), x)
    else:
        return None
    while len(r) > 1 and not r[-1]:
        r.pop()
    return r


def _back(c, x):
    e = ('num', c[-1])
    for q in reversed(c[:-1]):
        e = ('bin', '+', ('bin', '*', e, ('name', x)), ('num', q))
    return e


def poly_tail(c, tail, inner):
    """Bounds of the polynomial over an infinite tail, or None. Beyond 1 + max |c_i/c_n| the polynomial has
    no zero, and (roots of the derivative lie among them) it is monotone there."""
    n = len(c) - 1
    if n == 0:
        return I.of(c[0])
    if not (math.isinf(tail.lo) or math.isinf(tail.hi)) or abs(Fraction(inner)) <= 1 + max(abs(q / c[-1]) for q in c[:-1]):
        return None
    start = I.of(sum(q * Fraction(inner) ** k for k, q in enumerate(c)))
    up = (c[-1] > 0) == (inner > 0 or n % 2 == 0)
    return I(start.lo, math.inf) if up else I(-math.inf, start.hi)


def has_quotient(e):
    return isinstance(e, tuple) and e[:2] == ('bin', '/') or isinstance(e, (tuple, list)) and any(has_quotient(q) for q in e)


def tail_bound(ev, e, x, tail, inner, env):
    """An enclosure of e over a tail of x. inner: the end of the tail that lies in the searched range.
    Where the slope has one sign, e lies between its value at the inner end and its limit at the outer one."""
    memo, count = {}, [0]

    def at(e, X):
        try:
            v = I.of(creal(ev.ev(e, {**env, x: X})))
            return v if not math.isnan(v.lo) and not math.isnan(v.hi) else I(-math.inf, math.inf)
        except EmptyDomain:
            raise
        except BAD:
            return I(-math.inf, math.inf)

    def cut(v, w):
        lo, hi = max(v.lo, w.lo), min(v.hi, w.hi)
        return I(lo, hi) if lo <= hi else v

    def growth(e):
        """The sign of e' from e'/e, the sum of f'/f over the factors f of e."""
        total, sign, free = I(0.0), 1, I(-math.inf, math.inf)
        stack = [(e, 1)]
        while stack:
            f, p = stack.pop()
            if f[0] == 'neg':
                sign = -sign
                stack.append((f[1], p))
            elif f[0] == 'bin' and f[1] in '*/':
                stack += [(f[2], p), (f[3], p if f[1] == '*' else -p)]
            elif symdiff.free_in(f, x) or f[0] != 'num':
                v = at(f, tail)
                if v.lo < 0 < v.hi or v.lo == v.hi == 0:
                    return free
                sign = sign if v.lo >= 0 else -sign
                part = symdiff.d(f[2][0], x) if f[0] == 'call' and f[1] == 'exp' else ('bin', '/', symdiff.d(f, x), f)
                total = total + at(symdiff.fold(part), tail) * p
            elif f[1] == 0:
                return free
            elif f[1] < 0:
                sign = -sign
        return I(0.0, 1.0) if total.lo * sign >= 0 and total.hi * sign >= 0 else I(-1.0, 0.0) if total.lo * sign <= 0 and total.hi * sign <= 0 else free

    def go(e, depth):
        key = repr(e)
        if key in memo:
            return memo[key]
        count[0] += 1
        c = poly(e, x)
        v = c and poly_tail(c, tail, inner)
        if v is not None:
            memo[key] = v
            return v
        v = at(e, tail)
        if v.width < math.inf or not symdiff.free_in(e, x) or depth > 8 or count[0] > 400 or not known(e):
            return v
        if e[0] == 'bin' and e[1] in '+-*/' or e[0] == 'neg':
            parts = [('const', go(p, depth + 1)) for p in e[1:] if isinstance(p, tuple)]
            v = cut(v, at((e[0], e[1], *parts) if e[0] == 'bin' else (e[0], *parts), tail))
            if e[0] == 'bin' and e[1] in '*/':  # rounding must not blur the sign
                sides = [1 if p.lo >= 0 else -1 if p.hi <= 0 else 0 for _, p in parts]
                if sides[0] * sides[1]:
                    v = cut(v, I(0.0, math.inf) if sides[0] == sides[1] else I(-math.inf, 0.0))
        if e[0] == 'bin' and e[1] == '*' and e[3][:2] == ('bin', '/') and e[3][3] == e[2]:
            v = cut(v, go(e[3][2], depth + 1))  # a * (b/a)
        if (v.lo > 0 or v.hi < 0) and depth or symdiff.has_nonsmooth(e) or depth and (has_quotient(e) or len(key) > 3000):
            memo[key] = v
            return v
        try:
            slope = growth(e)  # the sign of e'
            if slope.lo < 0 < slope.hi:
                slope = go(symdiff.fold(symdiff.d(e, x)), depth + 1)
        except symdiff.NotDifferentiable:
            return v
        if slope.lo >= 0 or slope.hi <= 0:
            start = at(e, I(inner))
            up = (slope.lo >= 0) == (inner <= tail.lo)  # does e grow on the way out?
            v = cut(v, I(start.lo, math.inf) if up else I(-math.inf, start.hi))
            if depth == 0:
                try:
                    from . import converge
                    out = tail.hi if inner <= tail.lo else tail.lo
                    side = 0 if math.isinf(out) else -1 if inner <= tail.lo else 1
                    end = converge.limit(ev, e, x, out if math.isinf(out) else Fraction(out), side, {k: q for k, q in env.items() if k != x})
                    v = cut(v, I(-math.inf, end.hi) if up else I(end.lo, math.inf))
                except BAD:
                    pass
        memo[key] = v
        return v
    return go(e, 0)


# ------------------------------------------------- a value reached inside and also approached at an excluded end
PI = ('name', 'pi')


def pi_multiple(e):
    """q if e is q*pi for a rational q, else None."""
    if not symdiff.free_in(e, 'pi'):
        e = symdiff.fold(e)
        return Fraction(0) if e == symdiff.ZERO else None
    at = [symdiff.fold(symdiff.subst(e, {'pi': symdiff.N(k)})) for k in (0, 1, 2, 5)]
    if any(v[0] != 'num' for v in at) or at[0][1] != 0 or at[2][1] != 2 * at[1][1] or at[3][1] != 5 * at[1][1] or not _linear(e):
        return None
    return at[1][1]


def _linear(e):
    """A sum of rational multiples of pi, by its structure."""
    if e[0] == 'num' or e == PI:
        return True
    if e[0] == 'neg':
        return _linear(e[1])
    if e[0] == 'bin' and e[1] in '+-':
        return _linear(e[2]) and _linear(e[3])
    if e[0] == 'bin' and e[1] in '*/':
        return _linear(e[2]) and symdiff.fold(e[3])[0] == 'num' or e[1] == '*' and symdiff.fold(e[2])[0] == 'num' and _linear(e[3])
    return False


COS = {Fraction(0): 1, Fraction(1, 3): Fraction(1, 2), Fraction(1, 2): 0, Fraction(2, 3): Fraction(-1, 2), Fraction(1): -1}


def turned(e):
    """e with the sines and cosines at multiples of pi replaced by their values where these are rational."""
    if isinstance(e, list):
        return [turned(q) for q in e]
    if not isinstance(e, tuple):
        return e
    if e[0] == 'call' and e[1] in ('sin', 'cos') and len(e[2]) == 1:
        q = pi_multiple(e[2][0])
        if q is not None:
            q = (q if e[1] == 'cos' else q - Fraction(1, 2)) % 2  # sin t = cos(t - pi/2)
            v = COS.get(min(q, 2 - q))
            if v is not None:
                return symdiff.N(v)
    return tuple(turned(q) for q in e)


def value(ev, e, x, p):
    """The exact rational value of e at x = p (an expression), or None."""
    try:
        f = symdiff.fold(turned(symdiff.subst(e, {x: p})))
        v = f[1] if f[0] == 'num' else creal(ev._child('exact', {}).ev(f, {}))
        return Fraction(v) if isinstance(v, (int, Fraction)) and not isinstance(v, bool) else None
    except Inexact:
        return normal(ev, f)
    except BAD:
        return None


def normal(ev, f):
    """The rational value of a constant made of exp, ln, powers and pi whose normal form is a number (1/e - exp(-1) is 0), or None."""
    from . import gruntz
    try:
        total = gruntz.rat(0)
        for m, c in gruntz.read(gruntz.Limits(ev.tick), f, None, None).t.items():
            kept = []
            for g, p in m:  # q^p with a rational q: 2/sqrt(2) is sqrt(2)
                q = g[1].rational() if g[0] == 'pow' else None
                if q:
                    c, p = c * q ** math.floor(p), p - math.floor(p)
                if p:
                    kept.append((g, p))
            total = gruntz.add(total, gruntz.Sum({frozenset(kept): c}))
        return total.rational()
    except (gruntz.Unknown, RecursionError, *BAD) as ex:
        if 'time limit' in str(ex):
            raise
        return None


def monomials(e):
    """{frozenset of (factor, whole exponent): rational coefficient} of e multiplied out; a factor is a name or anything opaque."""
    if e[0] == 'num':
        return {frozenset(): Fraction(e[1])}
    if e[0] == 'neg':
        return {k: -c for k, c in monomials(e[1]).items()}
    if e[0] == 'bin' and e[1] in '+-*/':
        a, b = monomials(e[2]), monomials(e[3])
        if e[1] in '+-':
            return collect([*a.items(), *((k, c if e[1] == '+' else -c) for k, c in b.items())])
        if e[1] == '/' and len(b) == 1 and any(b.values()):
            (k, c), = b.items()
            b = {frozenset((f, -n) for f, n in k): 1 / c}
        elif e[1] == '/':
            b = {frozenset([(hashable(e[3]), -1)]): Fraction(1)}
        if len(a) * len(b) <= 200:
            return product(a, b)
    if e[0] == 'bin' and e[1] == '^' and e[3][0] == 'num' and e[3][1].denominator == 1 and 0 <= e[3][1] <= 8:
        a, r = monomials(e[2]), {frozenset(): Fraction(1)}
        if len(a) <= 4:
            for _ in range(int(e[3][1])):
                r = product(r, a)
            return r
    return {frozenset([(hashable(e), 1)]): Fraction(1)}


def hashable(e):
    return tuple(hashable(q) for q in e) if isinstance(e, (tuple, list)) else e


def product(a, b):
    out = []
    for j, c in a.items():
        for k, d in b.items():
            n = dict(j)
            for f, p in k:
                n[f] = n.get(f, 0) + p
            out.append((frozenset((f, p) for f, p in n.items() if p), c * d))
    return collect(out)


def collect(terms):
    out = {}
    for k, c in terms:
        out[k] = out.get(k, 0) + c
    return {k: c for k, c in out.items() if c} or {frozenset(): Fraction(0)}


def least_at_ones(e, names):
    """The least value of e over all positive values of the names, if it is reached where all are 1; else None.
    With x = exp(u) a sum of products of powers with positive coefficients is convex in u, so a point where all slopes are 0 gives the
    least value (Boyd and Vandenberghe, Convex Optimization, section 4.5). A constant term may have any sign."""
    m = monomials(e)
    if any(f[0] != 'name' or f[1] not in names for k in m for f, _ in k) or any(c < 0 for k, c in m.items() if k):
        return None
    if any(sum(c * dict(k).get(('name', n), 0) for k, c in m.items()) for n in names):
        return None
    return sum(m.values())


def total(e):
    """e as a sum with its constants added up and equal terms cancelled."""
    out, const, stack = {}, Fraction(0), [(e, 1)]
    while stack:
        t, s = stack.pop()
        if t[0] == 'neg':
            stack.append((t[1], -s))
        elif t[0] == 'bin' and t[1] in '+-':
            stack += [(t[3], s if t[1] == '+' else -s), (t[2], s)]
        elif symdiff.fold(t)[0] == 'num':
            const += s * symdiff.fold(t)[1]
        else:
            k = repr(t)
            out[k] = (t, out.get(k, (t, 0))[1] + s)
    r = symdiff.N(const)
    for t, n in out.values():
        if n:
            part = t if abs(n) == 1 else symdiff.mul(symdiff.N(abs(n)), t)
            r = (symdiff.add if n > 0 else symdiff.sub)(r, part)
    return r


def side(ev, e, env):
    """1 if e >= 0 on the whole box, -1 if e <= 0, 0 if e = 0, None if that is not clear from its factors and terms."""
    if e[0] == 'num':
        return (e[1] > 0) - (e[1] < 0)
    if e[0] == 'neg':
        s = side(ev, e[1], env)
        return None if s is None else -s
    if e[0] == 'bin' and e[1] in '*/':
        s, t = side(ev, e[2], env), side(ev, e[3], env)
        return 0 if s == 0 and e[1] == '*' else None if None in (s, t) else s * t
    if e[0] == 'bin' and e[1] in '+-':
        s, t = side(ev, e[2], env), side(ev, e[3], env)
        if None not in (s, t):
            t = t if e[1] == '+' else -t
            if s * t >= 0:
                return s or t
    if e[0] == 'bin' and e[1] == '^' and e[3][0] == 'num' and e[3][1].denominator == 1 and e[3][1] % 2 == 0 or e[0] == 'call' and e[1] in ('abs', 'sqrt', 'exp'):
        v = I.of(creal(ev.ev(e, env)))  # it must have a value there
        return 1 if not math.isnan(v.lo) else None
    v = I.of(creal(ev.ev(e, env)))
    return 1 if v.lo >= 0 else -1 if v.hi <= 0 else None


def side_without_factors(ev, e, env):
    """side(e) after its terms are divided by their common factors that are positive on the whole box."""
    m = monomials(e)
    powers = [dict(k) for k in m]
    for f in {f for k in powers for f in k}:
        low = min(k.get(f, 0) for k in powers)
        if low and (f[0] == 'call' and f[1] == 'exp' or I.of(creal(ev.ev(written(f), env))).lo > 0):
            for k in powers:
                k[f] = k.get(f, 0) - low
    r = symdiff.N(0)
    for k, c in zip(powers, m.values()):
        t = symdiff.N(c)
        for f, n in k.items():
            if n:
                t = symdiff.mul(t, written(f) if n == 1 else ('bin', '^', written(f), symdiff.N(n)))
        r = symdiff.add(r, t)
    return side(ev, symdiff.fold(r), env)


def written(f):
    """The expression of a factor: the arguments of a call are a list again."""
    if not isinstance(f, tuple):
        return f
    if f[0] == 'call':
        return (f[0], f[1], [written(q) for q in f[2]])
    return tuple(written(q) for q in f)


def stays_above(ev, h, x, lo, hi, marks, out, env):
    """Is h >= 0 for every x in [lo, hi] where the conditions can hold (out(X) tells that they cannot)?
    marks: exact points (float enclosure, expression, the sides that matter) where h may be 0: beside them the
    first slope that is not 0 decides (Taylor's formula)."""
    slopes = [h]

    def slope(k):
        while len(slopes) <= k:
            slopes.append(symdiff.fold(symdiff.d(slopes[-1], x)))
        return slopes[k]

    def beside(X, p, way):
        """h >= 0 on X, which starts at the mark p and goes way (1 right, -1 left)."""
        if symdiff.has_nonsmooth(h):
            return False
        for k in range(8):
            if k and any(any(I.of(creal(ev.ev(u, {**env, x: X}))).contains(0) for u in g) for g in (nonzero + poles, inside + logs)):
                return False
            s = side(ev, slope(k), {**env, x: X})
            if s is not None and s * way ** k >= 0:
                return True
            if value(ev, slope(k), x, p) != 0:
                return False
        return False

    def rises(a, b):
        """h >= 0 on an infinite range: not negative at its finite end, and from there on it never falls."""
        p, way = (a, 1) if math.isinf(b) else (b, -1)
        if math.isinf(p) or symdiff.has_nonsmooth(h):
            return False
        there = {**env, x: I(a, b)}
        if any(any(I.of(creal(ev.ev(u, there))).contains(0) for u in g) for g in (nonzero + poles, inside + logs)):
            return False
        at, s = side(ev, h, {**env, x: I(p)}), side(ev, slope(1), there)
        s = side_without_factors(ev, slope(1), there) if s is None else s
        return at is not None and at >= 0 and s is not None and s * way >= 0
    inside, nonzero, steps, poles, logs = symdiff.breaks(h, x)
    if steps:
        return False
    stack, n = [(lo, hi)], 0
    for m, _, _ in marks:
        stack = [q for a, b in stack for q in ([(a, m.lo), (m.lo, m.hi), (m.hi, b)] if a < m.lo and m.hi < b
                                              else [(m.lo, m.hi), (m.hi, b)] if a <= m.hi < b else [(a, m.lo), (m.lo, m.hi)] if a < m.lo <= b else [(a, b)])]
    while stack:
        a, b = stack.pop()
        X = I(a, b)
        n += 1
        ev.tick()
        if n > 3000:
            return False
        if out(X):
            continue
        try:
            s = side(ev, h, {**env, x: X})
            if s is not None and s >= 0:
                continue
        except EmptyDomain:
            continue
        except BAD as ex:
            if 'time limit' in str(ex):
                raise
        done = False
        for m, p, ways in marks:
            try:
                if m.lo <= a and b <= m.hi:
                    done = all(beside(m, p, w) for w in ways)
                elif m.lo <= a <= m.hi < b:
                    done = beside(I(m.lo, b), p, 1)
                elif a < m.lo <= b <= m.hi:
                    done = beside(I(a, m.hi), p, -1)
            except (symdiff.NotDifferentiable, *BAD) as ex:
                if 'time limit' in str(ex):
                    raise
            if done:
                break
        if done:
            continue
        if math.isinf(a) or math.isinf(b):
            try:
                if rises(a, b):
                    continue
            except (symdiff.NotDifferentiable, *BAD) as ex:
                if 'time limit' in str(ex):
                    raise
            c = 0.0 if math.isinf(a) and math.isinf(b) else (max(4.0, 4 * abs(a)) if math.isinf(b) else -max(4.0, 4 * abs(b)))
            if abs(c) > 1e6:
                return False
        else:
            c = a / 2 + b / 2
            if not a < c < b or b - a <= 1e-13 * max(1.0, abs(c)):
                return False
        stack += [(a, c), (c, b)]
    return True


def joints(e, x, out):
    """The points where floor, ceil, frac, sgn, abs or a comparison of linear terms changes; False if some are not known."""
    if isinstance(e, list):
        return all(joints(q, x, out) for q in e)
    if not isinstance(e, tuple) or not symdiff.free_in(e, x):
        return True
    us = []
    if e[0] == 'call' and e[1] in ('floor', 'ceil', 'frac', 'sgn', 'abs'):
        us = [(e[2][0], e[1] in ('floor', 'ceil', 'frac'))]
    elif e[0] == 'cmp':
        us = [(symdiff.sub(a, b), False) for a, b in zip(e[2], e[2][1:])]
    elif e[0] == 'call' and e[1] in ('mod', 'min', 'max'):
        return False
    for u, steps in us:
        c = poly(u, x)
        if not c or len(c) > 2:
            return False
        out.append((c, steps))
    return all(joints(q, x, out) for q in e[1:] if isinstance(q, (tuple, list)))


def between(ev, e, x, m):
    """e as one smooth expression on a piece without joints; m is a rational point inside it."""
    if isinstance(e, list):
        return [between(ev, q, x, m) for q in e]
    if not isinstance(e, tuple) or not symdiff.free_in(e, x):
        return e
    if e[0] == 'cmp':
        return ev.ev(e, {x: m})
    if e[0] in ('and', 'or', 'not'):
        return ev.ev(e, {x: m})
    if e[0] == 'call' and e[1] == 'cases':
        for k in range(0, len(e[2]) - 1, 2):
            if ev.ev(e[2][k], {x: m}) is True:
                return between(ev, e[2][k + 1], x, m)
        return between(ev, e[2][-1], x, m)
    if e[0] == 'call' and e[1] in ('floor', 'ceil', 'sgn'):
        return symdiff.N(ev.ev(e, {x: m}))
    if e[0] == 'call' and e[1] == 'frac':
        return symdiff.sub(e[2][0], symdiff.N(ev.ev(('call', 'floor', e[2]), {x: m})))
    if e[0] == 'call' and e[1] == 'abs':
        return e[2][0] if ev.ev(e[2][0], {x: m}) > 0 else ('neg', e[2][0])
    return tuple(between(ev, q, x, m) if isinstance(q, (tuple, list)) else q for q in e)


def exact_peak(ev, f, sgn, x, lo, hi, near, feasible, out, env, claim=None):
    """The greatest (sgn = 1) or least value of f, if it is a rational number V reached at an exact point that is
    feasible, and V - f (or f - V) is proved never negative: (V, the point). Else None. near: floats close to which to look.
    claim: a constant (an expression) that is to be proved to be that value."""
    def points():
        for c in near:
            q = Fraction(c).limit_denominator(1000)
            if abs(float(q) - c) < 1e-6 * max(1.0, abs(c)):
                yield symdiff.N(q)
            q = Fraction(c / math.pi).limit_denominator(24)
            if q and abs(float(q) * math.pi - c) < 1e-6 * max(1.0, abs(c)):
                yield symdiff.mul(symdiff.N(q), PI)
            q = Fraction(math.exp(c)).limit_denominator(24) if claim and abs(c) < 10 else 0
            if q > 0 and q != 1 and abs(math.log(q) - c) < 1e-6 * max(1.0, abs(c)):
                yield ('call', 'ln', [symdiff.N(q)])
            if claim and c > 0:  # sqrt(q) and exp(q)
                for f, u in (('sqrt', c * c), ('exp', math.log(c))):
                    q = Fraction(u).limit_denominator(24)
                    rational = q == 0 if f == 'exp' else math.isqrt(q.numerator) ** 2 == q.numerator and math.isqrt(q.denominator) ** 2 == q.denominator
                    if not rational and abs(float(q) - u) < 1e-6 * max(1.0, abs(u)):
                        yield ('call', f, [symdiff.N(q)])
    seen = []
    for p in points():
        if p not in seen and len(seen) < 24:
            seen.append(p)
    exact = ev._child('exact', {})
    if claim:
        h = total(symdiff.sub(claim, f) if sgn == 1 else symdiff.sub(f, claim))
        values = [(Fraction(0) if value(ev, h, x, p) == 0 else None, p) for p in seen]
    else:
        values = [(value(ev, f, x, p), p) for p in seen]
    best = [(sgn * v, p) for v, p in values if v is not None and feasible(p, v)]
    if not best:
        return None
    top = sgn * max(v for v, _ in best)
    if not claim:
        h = total(symdiff.sub(symdiff.N(top), f) if sgn == 1 else symdiff.sub(f, symdiff.N(top)))
    found = []
    if not known(h) or not joints(h, x, found):
        return None
    cuts = set()
    for c, steps in found:
        if len(c) < 2 or c[1] == 0:
            continue
        ks = [Fraction(0)]
        if steps:
            if not (math.isfinite(lo) and math.isfinite(hi)):
                return None
            u, w = sorted((c[0] + c[1] * Fraction(lo), c[0] + c[1] * Fraction(hi)))
            if w - u > 100:
                return None
            ks = range(math.ceil(u), math.floor(w) + 1)
        cuts |= {(k - c[0]) / c[1] for k in ks}
    cuts = sorted(c for c in cuts if lo < c < hi)
    for c in cuts:
        if I.of(c).lo != I.of(c).hi:
            return None  # the cut must be a machine number
        if not out(I.of(c)):
            v = value(ev, h, x, symdiff.N(c))
            if v is None or v < 0:
                return None
    ends = [lo] + [float(c) for c in cuts] + [hi]
    for a, b in zip(ends, ends[1:]):
        m = 0.0 if math.isinf(a) and math.isinf(b) else a + 1 if math.isinf(b) else b - 1 if math.isinf(a) else a / 2 + b / 2
        try:
            piece = total(between(exact, h, x, Fraction(m)))
        except BAD:
            return None
        marks = []
        for p in seen + [symdiff.N(Fraction(q)) for q in (a, b) if math.isfinite(q)]:
            P = I.of(creal(ev.ev(p, {})))
            if P.hi >= a and P.lo <= b and all(p != q for _, q, _ in marks) and value(ev, piece, x, p) == 0:
                marks.append((P, p, (1,) if P.lo == P.hi == a else (-1,) if P.lo == P.hi == b else (1, -1)))
        marks.sort(key=lambda q: q[0].lo)
        if any(q[0].hi >= r[0].lo for q, r in zip(marks, marks[1:])) or not stays_above(ev, piece, x, a, b, marks, out, env):
            return None
    return top, next(p for v, p in best if v == sgn * top)
