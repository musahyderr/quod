"""Guards against wrong readings: declared bounds (`expect`), declared checks (`check`) and
re-checking the answer against the question's own conditions.

The re-check starts from the solution points the search reports and goes back to the givens as
they were WRITTEN (not the inlined, rewritten forms the solver works with). A guard can only take
an answer away; it never raises an evidence level.

Verdicts: 'exact' (true in rational arithmetic), 'ok' (true, or equal within 1e-6: TESTED
evidence), 'unsure', 'bad' (false on the whole box around the point).
"""
import math
import time
from fractions import Fraction
from . import symdiff
from .interval import I, EmptyDomain
from .evaluate import Inexact, Inconclusive, FlkError, creal, QC, CI, is_real_exact

CHECK_LIMIT = 8.0   # seconds for the givens, and again for the declared checks
MAX_POINTS = 12
# forms whose value is itself an estimate: a small disagreement is not a contradiction
SOFT = {'limit', 'limseq', 'suminf', 'identity', 'coeffs', 'roots', 'localmaxima', 'localminima',
        'rat', 'num', 'den', 'intrel'}
MATH_ERRORS = (FlkError, ZeroDivisionError, OverflowError, TypeError, ValueError, IndexError,
               KeyError, AttributeError, RecursionError)
KINDS = {'probability', 'integer', 'positive', 'negative', 'nonnegative', 'nonzero'}


# ---------------------------------------------------------------- expect
def value_in(v, lo, hi, lo_open, hi_open):
    """Is v inside the range? True / False / None. Overlap alone cannot settle a closed bound."""
    x, a, b = I.of(v), I.of(lo), I.of(hi)
    if is_real_exact(v) and is_real_exact(lo) and is_real_exact(hi):
        return (lo < v if lo_open else lo <= v) and (v < hi if hi_open else v <= hi)
    out = True
    for left, right, is_open in ((a, x, lo_open), (x, b, hi_open)):
        if math.isinf(left.lo) and left.lo < 0 or math.isinf(right.hi) and right.hi > 0:
            continue
        if left.hi < right.lo or (not is_open and left.hi <= right.lo):
            continue
        if left.lo > right.hi or (is_open and left.lo >= right.hi):
            return False
        out = None
    return out


def is_integer(v):
    if is_real_exact(v):
        return Fraction(v).denominator == 1
    x = I.of(v)
    if not math.isfinite(x.lo) or not math.isfinite(x.hi):
        return None
    if math.floor(x.hi) < math.ceil(x.lo):
        return False
    return True if x.lo == x.hi else None


def exact_endpoint(e, v, mk):
    """Try a closed identity at the sole integer inside a narrow enclosure."""
    from . import claims
    if not isinstance(v, I) or not math.isfinite(v.width) or v.width >= 1:
        return None
    n = math.ceil(v.lo)
    if n > v.hi or e is None or claims.names(e):
        return None
    ev = mk('interval')
    if not claims.trig(e) or calls(e, set(ev.defs) | set(ev.odes)):
        return None
    try:
        dom = claims.Range(ev, None, claims.N(0), claims.N(1))
        if claims.equal(ev, dom, e, claims.N(n)):
            return Fraction(n)
    except (claims.Unknown, claims.Restart, *claims.BAD) as ex:
        claims.quiet(ex)
    return None


def expectation(kind, v, evaluate):
    """True / False / None for one declared bound; kind is a word or ('in', lo, hi, lo_open, hi_open, whole)."""
    v = creal(v)
    if isinstance(v, bool) or not (is_real_exact(v) or isinstance(v, I)):
        raise FlkError('expect needs one real number')
    if kind == 'integer':
        return is_integer(v)
    if kind == 'nonzero':
        inside = value_in(v, Fraction(0), Fraction(0), False, False)
        if is_real_exact(v):
            return v != 0
        return None if inside is not False else True
    if kind == 'probability':
        return value_in(v, Fraction(0), Fraction(1), False, False)
    if kind == 'positive':
        return value_in(v, Fraction(0), I(math.inf), True, False)
    if kind == 'nonnegative':
        return value_in(v, Fraction(0), I(math.inf), False, False)
    if kind == 'negative':
        return value_in(v, I(-math.inf), Fraction(0), False, True)
    _, lo, hi, lo_open, hi_open, whole = kind
    r = value_in(v, creal(evaluate(lo, {})), creal(evaluate(hi, {})), lo_open, hi_open)
    if whole and r is not False:
        w = is_integer(v)
        r = w if w is not True else r
    return r


# ---------------------------------------------------------------- judging one condition
def conjuncts(g, defs=None):
    """Split A and B, and chains a < b < c, into single conditions; a condition that is a call of
    a function defined in the program (defs) is opened, so its equations can be judged."""
    if g[0] == 'and':
        return conjuncts(g[1], defs) + conjuncts(g[2], defs)
    if g[0] == 'cmp' and len(g[1]) > 1:
        return [('cmp', [op], [a, b]) for op, a, b in zip(g[1], g[2], g[2][1:])]
    if g[0] == 'call' and defs and g[1] in defs and len(defs[g[1]][0]) == len(g[2]):
        params, body = defs[g[1]]
        if body[0] in ('and', 'cmp', 'call'):
            rest = {k: v for k, v in defs.items() if k != g[1]}
            return conjuncts(symdiff.subst(body, dict(zip(params, g[2])), defs), rest)
    return [g]


def calls(e, names):
    if isinstance(e, tuple):
        return (e[:1] == ('call',) and e[1] in names) or any(calls(p, names) for p in e[1:])
    return isinstance(e, list) and any(calls(p, names) for p in e)


def flat(v):
    v = creal(v)
    if isinstance(v, list):
        return [y for x in v for y in flat(x)]
    if isinstance(v, (QC, CI)):
        return [I.of(v.re), I.of(v.im)]
    if isinstance(v, bool):
        raise FlkError('truth value')
    return [I.of(v)]


def gap(a, b):
    """Largest relative distance between two values (numbers, vectors or complex numbers)."""
    xs, ys = flat(a), flat(b)
    if len(xs) != len(ys):
        return math.inf
    out = 0.0
    for x, y in zip(xs, ys):
        if math.isinf(x.width) or math.isinf(y.width):
            return math.nan
        out = max(out, abs(x.mid - y.mid) / max(1.0, abs(x.mid), abs(y.mid)))
    return out


def judge(g, point, box, mk, soft_names):
    """Verdict for one condition at a point, with a small box around it."""
    soft = calls(g, soft_names)
    if not soft:  # an estimated value is never exact evidence, for or against
        try:
            r = mk('exact').ev(g, dict(point))
            if isinstance(r, bool):
                return 'exact' if r else 'bad'
        except (Inexact, EmptyDomain) + MATH_ERRORS:
            pass

    def distance():
        if g[0] != 'cmp':
            return math.nan
        e = mk('interval')
        return gap(e.ev(g[2][0], dict(point)), e.ev(g[2][1], dict(point)))
    try:
        on_box = mk('interval').ev(g, dict(box))
    except EmptyDomain:
        on_box = False
    if on_box is False:
        if not soft:
            return 'bad'
        try:
            far = distance()
            return 'bad' if far > 1e-3 else 'ok' if far <= 1e-6 and g[1][0] in ('=', '<=', '>=') else 'unsure'
        except EmptyDomain:
            return 'unsure'
    try:
        if mk('interval').ev(g, dict(point)) is True:
            return 'ok'
        if g[0] == 'cmp' and g[1][0] in ('=', '<=', '>=') and distance() <= 1e-6:
            return 'ok'
    except EmptyDomain:
        pass
    return 'unsure'


# ---------------------------------------------------------------- the re-check
def inflate(x):
    if not isinstance(x, I):
        return x
    pad = max(x.width, 1e-9 * max(1.0, abs(x.mid)))
    return I(x.lo - pad, x.hi + pad) if math.isfinite(pad) else x


def refine(solver, env):
    """The point of a small solution box: a rational point if every condition holds there exactly,
    else the midpoint after a few interval-Newton steps."""
    box = {k: inflate(v) for k, v in env.items()}
    ints = {k: v for k, v in env.items() if not isinstance(v, I)}
    solver.specialize(ints)
    X = [env[v.name] for v in solver.reals]
    if solver.newton is not None:
        for _ in range(4):
            K, _u = solver.kraw_x(X, ints)
            if K is None:
                break
            for j, k in zip(solver.newton[2], K):
                b = box[solver.reals[j].name]
                if b.lo <= k.mid <= b.hi:
                    X[j] = I(k.mid) if k.width < 1e-13 else I(max(b.lo, k.lo), min(b.hi, k.hi))
    point = dict(ints)
    for v, x in zip(solver.reals, X):
        point[v.name] = I(x.mid)
    snapped = dict(ints)
    for v in solver.reals:
        x = point[v.name].mid
        q = Fraction(x).limit_denominator(10000) if math.isfinite(x) else None
        if q is None or not (box[v.name].lo <= q <= box[v.name].hi):
            return point, box, None
        snapped[v.name] = q
    return point, box, snapped


class Tally:
    def __init__(self):
        self.seen, self.first = [], {}

    def add(self, verdict, what):
        self.seen.append(verdict)
        self.first.setdefault(verdict, what)

    def result(self, points):
        out = {'status': 'none', 'exact': False, 'points': points, 'conditions': len(self.seen)}
        if 'bad' in self.seen:
            out.update(status='failed', detail=self.first['bad'])
        elif 'unsure' in self.seen:
            out.update(status='undecided', detail=self.first['unsure'])
        elif self.seen:
            out.update(status='passed', exact=all(v == 'exact' for v in self.seen))
        return out


def thin(xs, n):
    return xs if len(xs) <= n else [xs[k * len(xs) // n] for k in range(n)]


def at_point(e, env, mk):
    try:
        return mk('exact').ev(e, dict(env))
    except (Inexact, FlkError, ZeroDivisionError):
        return mk('interval').ev(e, dict(env))


def recheck(solver, givens, finds, mk, odes):
    """Put the solution points back into the conditions as written, and recompute what was found.
    finds: [(name, kind, expression, reported value, solution boxes)].
    Returns (tally, points) where points are (point, box) environments."""
    tally, points, done = Tally(), [], set()
    if solver is None:
        return tally, points
    soft = SOFT | set(odes)
    conds = [c for g in givens for c in conjuncts(g, mk('exact').defs)]
    try:
        for name, kind, body, value, boxes in finds:
            for env in thin(boxes, MAX_POINTS):
                point, box, snapped = refine(solver, env)
                if snapped is not None:
                    try:
                        if all(mk('exact').ev(c, dict(snapped)) is True for c in conds):
                            point = snapped
                    except (Inexact, EmptyDomain) + MATH_ERRORS:
                        pass
                key = tuple(sorted((k, '%.6g' % (v.mid if isinstance(v, I) else v)) for k, v in point.items()))
                if key not in done:
                    done.add(key)
                    points.append((point, box))
                    for c in conds:
                        try:
                            verdict = judge(c, point, box, mk, soft)
                        except (Inexact,) + MATH_ERRORS:
                            verdict = 'unsure'
                        tally.add(verdict, 'a condition fails at %s' % where(point) if verdict == 'bad' else
                                  'a condition could not be decided at %s' % where(point))
                if body is not None and kind not in ('solutions', 'count', 'set'):
                    tally.add(revalue(body, value, point, box, mk, soft), 'recomputing %s at %s' % (name, where(point)))
            if kind in ('max', 'min', 'sup', 'inf') and boxes and not solver.has_eq:
                ints = {k: v for k, v in boxes[0].items() if not isinstance(v, I)}
                better = beaten(solver, body, value, kind, ints, mk)
                if better is not None:
                    tally.add('bad', 'the %s is beaten at %s' % (kind, where(better)))
    except Inconclusive as ex:
        tally.add('unsure', 'the re-check stopped: %s' % ex)
    return tally, points


def revalue(body, value, point, box, mk, soft):
    """Does the expression at the solution point agree with the reported value?"""
    try:
        v = at_point(body, point, mk)
        if is_real_exact(creal(v)) and is_real_exact(creal(value)):
            return 'exact' if creal(v) == creal(value) else 'bad'
        if is_real_exact(creal(v)) and isinstance(creal(value), I) and creal(value).lo <= creal(v) <= creal(value).hi:
            return 'exact'  # the exact value lies inside the reported enclosure
        xs, ys = flat(v), flat(value)
        if len(xs) != len(ys):
            return 'bad'
        if gap(v, value) <= 1e-6 or all(y.lo <= x.mid <= y.hi for x, y in zip(xs, ys)):
            return 'ok'
        wide = flat(mk('interval').ev(body, dict(box)))
        for x, y in zip(wide, ys):
            eps = 1e-9 * max(1.0, abs(y.mid))
            if x.hi < y.lo - eps or x.lo > y.hi + eps:
                return 'unsure' if calls(body, soft) and gap(v, value) <= 1e-3 else 'bad'
    except (Inexact, EmptyDomain) + MATH_ERRORS:
        pass
    return 'unsure'


def beaten(solver, body, value, kind, ints, mk):
    """A sample point that satisfies the conditions and beats the reported optimum, or None."""
    top = I.of(creal(value))
    eps = 1e-9 * max(1.0, abs(top.mid))
    for env in solver.sample_points(ints, 60):
        try:
            v = I.of(creal(mk('interval').ev(body, dict(env))))
        except (Inexact, EmptyDomain) + MATH_ERRORS:
            continue
        if (v.lo > top.hi + eps) if kind in ('max', 'sup') else (v.hi < top.lo - eps):
            return env
    return None


def declared(checks, points, env, mk, odes):
    """The translator's own `check` conditions, at every solution point. ANS is the answer given."""
    tally = Tally()
    soft = SOFT | set(odes)
    try:
        for src, g in checks:
            for c in conjuncts(g, mk('exact').defs):
                for point, box in points or [({}, {})]:
                    verdict = judge(c, {**env, **point}, {**env, **box}, mk, soft)
                    tally.add(verdict, 'check %s' % src)
    except Inconclusive as ex:
        tally.add('unsure', 'a check could not be decided: %s' % ex)
    return tally


def where(point):
    return ', '.join('%s = %s' % (k, '%.8g' % v.mid if isinstance(v, I) else v) for k, v in sorted(point.items())) or 'the answer'


def deadline():
    return time.time() + CHECK_LIMIT
