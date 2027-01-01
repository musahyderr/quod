"""UNTRUSTED: propose transformations of an answer's integrals and sums. quod/conclude.py decides.

Nothing here is evidence: a wrong proposal is turned down, and the worst a bad proposer can do is waste time
and leave the question to the engine as it is. To add a strategy, write a generator
    propose_NAME(shape) -> yields (rule in conclude.RULES, [params as expression trees])
and list it in PROPOSERS. `hints` (tests/strategy.hints.json, or FILE.hints.json) are proposals from the
translator: {question id: [[rule, "param", ...], ...]}.

    python -I -B run.py --strategies FILE.quod
"""
import copy
import json
import math
import os
import sys
import time
from fractions import Fraction

if __package__:
    from . import conclude, program, symdiff
    from .evaluate import Ev, LEVELS
    from .parse import parse_expr

MAX_STEPS = 6
CLAIM_TIME = 20.0  # seconds for one claim


def num(v):
    return ('num', Fraction(v))


def op(o, a, b):
    return ('bin', o, a, b)


def total(terms):
    out = num(0)
    for t in terms:
        out = symdiff.add(out, t)
    return out


def value(e, env):
    """A float for sampling. Raises on anything it does not know."""
    t = e[0]
    if t == 'num':
        return float(e[1])
    if t == 'name':
        return env[e[1]] if e[1] in env else {'pi': math.pi, 'e': math.e}[e[1]]
    if t == 'neg':
        return -value(e[1], env)
    if t == 'bin':
        a, b = value(e[2], env), value(e[3], env)
        v = a + b if e[1] == '+' else a - b if e[1] == '-' else a * b if e[1] == '*' else a / b if e[1] == '/' else a ** b
        if isinstance(v, complex):
            raise ValueError
        return v
    f = {'ln': math.log, 'abs': abs, 'cot': lambda q: 1 / math.tan(q), 'sec': lambda q: 1 / math.cos(q),
         'csc': lambda q: 1 / math.sin(q)}.get(e[1]) or getattr(math, e[1])
    return f(value(e[2][0], env))


def same(e, pairs):
    """Do the sampled values agree? pairs: (environment, expected float)"""
    try:
        return all(abs(value(e, env) - v) <= 1e-8 * max(1.0, abs(v)) for env, v in pairs)
    except (ArithmeticError, ValueError, KeyError, AttributeError, TypeError):
        return False


# ------------------------------------------------------------------ telescoping
def atoms(e, k, out):
    """Building blocks for F suggested by the term: reciprocals of denominator factors, roots, logarithms."""
    if e[0] == 'bin' and e[1] == '/':
        stack = [e[3]]
        while stack:
            q = stack.pop()
            if q[0] == 'bin' and q[1] == '*':
                stack += q[2:]
            elif symdiff.free_in(q, k):
                out.append(('recip', q))
    if e[0] == 'call' and e[1] in ('sqrt', 'ln'):
        out.append((e[1], e[2][0]))
    for q in (e[2:] if e[0] == 'bin' else e[1:] if e[0] == 'neg' else e[2] if e[0] == 'call' else ()):
        atoms(q, k, out)


def basis(t, k):
    """Candidate families of functions of k, tried one family at a time."""
    found = []
    atoms(t, k, found)
    K = ('name', k)
    shifted = lambda u, i: symdiff.subst(u, {k: symdiff.add(K, num(i))}) if i else u
    for kind, u in found:
        if kind == 'recip' and u[0] != 'call':
            yield [op('/', num(1), shifted(u, i)) for i in range(0, 4)] + [op('/', num(1), shifted(u, -1))]
        elif kind == 'sqrt':
            for i in (0, -1):
                yield [('call', 'sqrt', [shifted(u, i)])]
        elif kind == 'ln':
            yield [('call', 'ln', [K])]
            yield [('call', 'ln', [shifted(K, 1)])]
    yield [K if n == 1 else op('^', K, num(n)) for n in range(1, 8)]


def solve(rows, rhs):
    """Least-squares-free elimination: a solution of the square system, free unknowns 0, or None."""
    m = [r + [v] for r, v in zip(rows, rhs)]
    n, pivots, r = len(rows[0]), [], 0
    for c in range(n):
        best = max(range(r, len(m)), key=lambda i: abs(m[i][c]), default=None)
        if best is None or abs(m[best][c]) <= 1e-9 * max([abs(q[c]) for q in m] + [1]):
            continue
        m[r], m[best] = m[best], m[r]
        for i in range(len(m)):
            if i != r and m[i][c]:
                q = m[i][c] / m[r][c]
                m[i] = [x - q * y for x, y in zip(m[i], m[r])]
        pivots.append(c)
        r += 1
    out = [Fraction(0)] * n
    for i, c in enumerate(pivots):
        out[c] = m[i][n] / m[i][c]
    return out


def propose_telescope(shape):
    kind, t, k, a, b = shape
    if kind != 'sum':
        return
    for family in basis(t, k):
        points = range(a, a + len(family) + 3)
        try:
            rows = [[Fraction(value(f, {k: j + 1}) - value(f, {k: j})) for f in family] for j in points]
            rhs = [Fraction(value(t, {k: j})) for j in points]
        except (ArithmeticError, ValueError, KeyError, AttributeError, TypeError):
            continue
        cs = [c.limit_denominator(1000) for c in solve(rows, rhs)]
        F = total(symdiff.mul(num(c), f) for c, f in zip(cs, family) if c)
        if F != num(0) and same(op('-', symdiff.subst(F, {k: op('+', ('name', k), num(1))}), F),
                                [({k: j}, float(q)) for j, q in zip(points, rhs)]):
            yield 'telescope', [F]


# ------------------------------------------------------------------ periods, symmetry
def propose_periodic(shape):
    kind, t, k, a, b = shape
    if kind != 'sum' or b - a < 100:
        return
    at = [0.3, 1.7, 2.9, 5.1]
    try:
        have = [value(t, {k: q}) for q in at]
    except (ArithmeticError, ValueError, KeyError, AttributeError, TypeError):
        return
    for p in range(1, 49):
        if same(t, [({k: q + p}, v) for q, v in zip(at, have)]):
            yield 'periodic', [num(p)]
            return


def propose_reflect(shape):
    kind, f, x, a, b = shape
    if kind != 'integral':
        return
    mirror = symdiff.subst(f, {x: op('-', op('+', a, b), ('name', x))})
    h = op('+', f, mirror)
    try:
        lo, hi = value(a, {}), value(b, {})
        points = [{x: lo + (hi - lo) * q} for q in (0.11, 0.27, 0.5, 0.64, 0.93)]
        values = [value(h, p) for p in points]
    except (ArithmeticError, ValueError, KeyError, AttributeError, TypeError):
        return
    if max(values) - min(values) <= 1e-9 * max(1.0, abs(values[0])):
        v = values[0]
        for unit, tree in ((1.0, num(1)), (math.pi, ('name', 'pi')), (math.log(2), ('call', 'ln', [num(2)]))):
            c = Fraction(v / unit).limit_denominator(64)
            if abs(float(c) * unit - v) <= 1e-9 * max(1.0, abs(v)):
                yield 'reflect', [symdiff.mul(num(c), tree)]
        mid = symdiff.subst(f, {x: op('/', op('+', a, b), num(2))})
        yield 'reflect', [op('*', num(2), mid)]
        return
    # f = x*g(x) with g unchanged by the mirror: h = (a+b)*g
    g = without_factor(f, x)
    if g is not None:
        h2 = symdiff.mul(op('+', a, b), g)
        if same(h2, [(p, v) for p, v in zip(points, values)]):
            yield 'reflect', [h2]


def without_factor(f, x):
    """f / x, if x is written as a factor of f"""
    if f == ('name', x):
        return num(1)
    if f[0] == 'bin' and f[1] in '*/':
        left = without_factor(f[2], x)
        if left is not None:
            return op(f[1], left, f[3])
        if f[1] == '*':
            right = without_factor(f[3], x)
            if right is not None:
                return op('*', f[2], right)
    return None


# ------------------------------------------------------------------ powers of sine and cosine
def powers(f, x):
    """(constant, m, n) with f = constant * sin(x)^m * cos(x)^n, or None"""
    if not symdiff.free_in(f, x):
        return f, 0, 0
    if f[0] == 'call' and f[1] in ('sin', 'cos') and f[2][0] == ('name', x):
        return num(1), int(f[1] == 'sin'), int(f[1] == 'cos')
    if f[0] == 'bin' and f[1] == '*':
        p, q = powers(f[2], x), powers(f[3], x)
        return p and q and (symdiff.mul(p[0], q[0]), p[1] + q[1], p[2] + q[2])
    if f[0] == 'bin' and f[1] == '^' and f[3][0] == 'num' and f[3][1].denominator == 1 and 0 < f[3][1] <= 40:
        p, n = powers(f[2], x), int(f[3][1])
        return p and (op('^', p[0], num(n)), p[1] * n, p[2] * n)
    return None


def propose_trig(shape):
    """The antiderivative from the expansion in exp(ikx)."""
    kind, f, x, a, b = shape
    got = powers(f, x) if kind == 'integral' else None
    if not got or not 2 <= got[1] + got[2] <= 40:
        return
    c, m, n = got
    wave = {0: 1 + 0j}  # sin^m cos^n = sum of wave[k] exp(ikx), times (2i)^-m 2^-n
    for sign in [-1] * m + [1] * n:
        new = {}
        for k, v in wave.items():
            new[k + 1] = new.get(k + 1, 0) + v
            new[k - 1] = new.get(k - 1, 0) + sign * v
        wave = new
    scale = (-1j) ** m / 2 ** (m + n)
    X, terms = ('name', x), []
    for k, v in sorted(wave.items()):
        q = v * scale
        if k == 0:
            terms.append(symdiff.mul(num(Fraction(q.real)), X))
        elif k > 0:
            for part, fn, s in ((2 * q.real, 'sin', 1), (-2 * q.imag, 'cos', -1)):  # the integrals of cos kx and sin kx
                if part:
                    terms.append(symdiff.mul(num(s * Fraction(part) / k), ('call', fn, [symdiff.mul(num(k), X)])))
    yield 'antiderivative', [symdiff.mul(c, total(terms))]


PROPOSERS = [propose_telescope, propose_periodic, propose_trig, propose_reflect]


# ------------------------------------------------------------------ the runner
def targets(e, path=()):
    """The integrals and sums of an expression that are not inside another binder, with their places."""
    if isinstance(e, tuple) and (e[0] == 'comp' and e[1] == 'sum' or e[0] == 'call' and e[1] == 'integral'):
        yield path, e
    elif isinstance(e, list) or isinstance(e, tuple) and (e[0] in ('bin', 'neg', 'cmp', 'list') or
                                                          e[0] == 'call' and e[1] in conclude.SMOOTH | {'floor', 'ceil'}):
        for i, q in enumerate(e):  # only through operators that see values, never ones that read their arguments
            yield from targets(q, path + (i,))


def put(e, path, new):
    if not path:
        return new
    out = list(e)
    out[path[0]] = put(out[path[0]], path[1:], new)
    return out if isinstance(e, list) else tuple(out)


def show(e):
    if e[0] == 'num':
        return str(e[1])
    if e[0] == 'name':
        return e[1]
    if e[0] == 'neg':
        return '-(%s)' % show(e[1])
    if e[0] == 'bin':
        return '(%s %s %s)' % (show(e[2]), e[1], show(e[3]))
    if e[0] == 'call':
        return '%s(%s)' % (e[1], ', '.join(map(show, e[2])))
    return '%s ...' % e[0]


def step(target, hints, defs, lets, odes, done):
    """The first proposal for this target that conclude accepts: (replacement, rule, params, flags), or None."""
    def ev():
        e = Ev(defs, lets, odes, time.time() + CLAIM_TIME, 'interval')
        e.flags = set()
        return e
    try:
        shape = conclude.split(ev(), target)
    except MemoryError:
        raise
    except Exception:
        # not a target that any rule takes
        shape = None
    if shape is None:
        return None

    def proposals():
        yield from hints
        for p in PROPOSERS:
            if p is propose_reflect and repr(target) in done:  # half of h again would go round in circles
                continue
            yield from p(shape)
    try:
        for rule, params in proposals():
            e = ev()
            new = conclude.apply(e, rule, target, params)
            if new is not None:
                return new, rule, params, e.flags
    except MemoryError:
        raise
    except Exception:
        pass  # a proposer's fault costs its proposals, never the question
    return None


def transform(q, shared, hints):
    """(new answer expression, steps, flags of the accepted claims)"""
    lib = program.stdlib()
    defs, lets, odes = dict(lib.defs), dict(lib.lets), q.odes
    for part in (shared, q):
        if part is not None:
            defs.update(part.defs)
            lets.update(part.lets)
    answer, steps, flags, done = q.answer, [], set(), set()
    while len(steps) < MAX_STEPS:
        for path, target in targets(answer):
            got = step(target, hints, defs, lets, odes, done)
            if got:
                new, rule, params, used = got
                answer = put(answer, path, new)
                steps.append([rule] + [show(p) for p in params])
                flags |= used
                if rule == 'reflect':
                    done.update(repr(t) for _, t in targets(new))
                break
        else:
            break
    return answer, steps, flags


def run_question(q, shared=None, hints=()):
    """The question with its answer transformed by proved steps; the engine's own run if that gives no answer."""
    t0 = time.time()
    steps = []
    if not getattr(q, 'broken', None) and not q.windows and not q.readings and q.answer is not None and q.pick is None:
        try:
            answer, steps, flags = transform(q, shared, hints)
        except MemoryError:
            raise
        except Exception:
            steps = []
    if steps:
        new = copy.copy(q)
        new.answer = answer
        res = program.run_question(new, shared)
        if res['status'] == 'ANSWERED':
            res['level'] = max([res['level'], *flags], key=LEVELS.index)  # the weakest
            res['strategies'] = steps
            res['time'] = round(time.time() - t0, 2)
            return res
    return program.run_question(q, shared)


def hints_of(path):
    name = os.path.splitext(path)[0] + '.hints.json'
    if not os.path.exists(name):
        return {}
    with open(name, encoding='utf-8') as f:
        return {qid: [(h[0], [parse_expr(s) for s in h[1:]]) for h in hs] for qid, hs in json.load(f).items()}


def run_file(path, ids=None):
    """Like isolate.run_file, with this module as the worker: a process of its own for every question."""
    from . import isolate
    _, qs = program.parse_program(open(path, encoding='utf-8').read(), os.path.basename(path))
    for k, q in enumerate(qs):
        if not ids or q.qid in ids:
            yield isolate.run_one(path, k, q, isolate.ROOT, os.path.abspath(__file__), 2 * isolate.hard_limit(q), isolate.MEMORY_MB)


def work(argv):
    """The question process, as isolate.work."""
    engine, path, k = argv
    if os.name == 'nt':
        import ctypes
        ctypes.windll.kernel32.SetErrorMode(0x0003)
        ctypes.windll.kernel32.SetPriorityClass(ctypes.c_void_p(-1), 0x40)  # idle priority (laptop rule)
    sys.stdin.buffer.read(1)
    sys.setrecursionlimit(5000)
    sys.path.insert(0, engine)
    from quod import program, strategy
    shared, qs = program.parse_program(open(path, encoding='utf-8').read(), os.path.basename(path))
    q = qs[int(k)]
    res = strategy.run_question(q, shared, strategy.hints_of(path).get(q.qid, ()))
    print(json.dumps(res, ensure_ascii=True), flush=True)


if __name__ == '__main__':
    work(sys.argv[1:])
