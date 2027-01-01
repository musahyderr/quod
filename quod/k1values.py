"""Untrusted proof proposals in the existing K1 wire format. No kernel imports."""
from fractions import Fraction as F
import json
from math import isqrt

from .k1bind import require, token


def wire(value):
    return json.dumps(value, separators=(',', ':'), allow_nan=False)


def enclosure(name, x):
    # Arb only proposes dyadic endpoints. K1 proves containment by its own
    # rational series and remainder. Restrict the argument for the fixed cost.
    from flint import arb, ctx
    require((name == 'pi' and x == 0) or (name == 'exp' and abs(x) <= 8)
            or (name == 'ln' and F(1, 4) <= x <= 4) or (name == 'atan' and abs(x) <= F(1, 2))
            or (name in ('cos', 'sin') and abs(x) <= 1))
    scale = 1 << 80
    with ctx.workprec(128):
        arg = arb(x.numerator)/x.denominator
        value = arb.pi() if name == 'pi' else getattr(arg, 'log' if name == 'ln' else name)()
        mid = (value*scale).floor().unique_fmpz()
        require(mid is not None)
        return F(int(mid)-2, scale), F(int(mid)+2, scale)


def combine(op, x, y, d):
    a, b = x
    c, f = y
    if op == '+':
        return a+c, b+f
    if op == '-':
        return (a-c, b-f) if d else (a-f, b-c)
    require(op in ('*', '/'))
    if d:
        if op == '/':
            norm = c*c-d*f*f
            require(norm)
            c, f = c/norm, -f/norm
        return a*c+d*b*f, a*f+b*c
    if op == '/':
        require(c*f > 0)
        c, f = 1/f, 1/c
    products = (a*c, a*f, b*c, b*f)
    return min(products), max(products)


def values(term, steps):
    def emit(op, args, pair, d=None):
        require(len(steps) < 999 and all(max(z.numerator.bit_length(), z.denominator.bit_length())
                                         <= 4096 for z in pair))
        result = list(map(token, pair))
        steps.append((op, args, ['Q', d, *result] if d else result))
        return len(steps), pair, d

    if not isinstance(term, list):
        return emit('point', [term], (F(term), F(term)))
    op = term[0]
    if op == 'Q':
        return emit('field', [term], (F(term[2]), F(term[3])), term[1])
    if op == 'sqrt':
        i, (a, b), d = values(term[1], steps)
        require(d and not b and a >= 0)
        n = a.numerator*a.denominator
        k = isqrt(n)
        if k*k == n:
            pair = F(k, a.denominator), F(0)
        else:
            require(n == d)
            pair = F(0), F(1, a.denominator)
        return emit('sqrt', [i], pair, d)
    if op in ('pi', 'exp', 'ln', 'atan', 'sin', 'cos'):
        x = 0 if op == 'pi' else term[1]
        return emit('series', [op, x, 64], enclosure(op, F(x)))
    i, x, d = values(term[1], steps)
    j, y, e = values(term[2], steps)
    require(d == e)
    return emit(('q' if d else '')+op, [i, j], combine(op, x, y, d), d)


def measure(p, bounds):
    lo, hi = map(F, bounds)
    if lo <= 1 <= hi:
        return []
    require(1 < lo < hi)

    def sign_at(x):
        y = F(0)
        for c in reversed(p):
            y = x*y+c
        return (y > 0) - (y < 0)

    # Propose a single signed exterior root. The kernel has to establish
    # exhaustion. Several exterior roots need a different producer.
    for s in (1, -1):
        if sign_at(s*lo)*sign_at(s*hi) < 0:
            return [[s, *bounds]]
    require(False)


def certificate(query, result, *, evidence=None):
    """Export a proposal. Explicit charts are for standalone replay only."""
    steps = []
    kind = query[0]
    supplied = evidence is not None
    if not supplied:
        evidence = []
    if kind == 'vector':
        require(not supplied)
        evidence = [certificate(q, v)['proof'] for q, v in zip(query[1], result, strict=True)]
    elif kind in ('set', 'parameters'):
        require(supplied)
    elif kind in ('exact', 'bound', 'floor'):
        require(not supplied)
        evidence = [values(query[1], steps)[0]]
    elif kind == 'integer':
        require(not supplied)
        if query[1][0] == 'extremum':
            from .k1extrema import propose
            evidence = propose(query[1], [result, result])
    elif kind == 'split_ext':
        from .k1split import propose
        require(not supplied)
        evidence = propose(query)
    elif kind == 'contact':
        from .k1extrema import propose
        require(not supplied and F(result[0]) <= F(query[1]) <= F(result[1]))
        evidence = propose(query[2], [0, 0])
    elif kind == 'compare_ext':
        from .k1comparison import propose
        require(not supplied)
        evidence = propose(query[1])
    elif kind == 'extremum':
        from .k1extrema import propose
        if not supplied:
            evidence = propose(query, result)
    elif kind == 'mahler':
        if not supplied:
            evidence = measure(query[1], result)
    else:
        require(kind in ('root_order', 'sturm', 'sturm_mult', 'isolate', 'outside', 'noCyclotomic', 'factor', 'resultant',
                         'ivt', 'monotone', 'crt', 'count', 'finite', 'geometric', 'jet', 'polyint', 'linear',
                         'disk', 'peak', 'abs_ext', 'ftc', 'means', 'harmonic', 'unbounded_range', 'cube') and evidence == [])
    steps.append((kind, [query, evidence], result))
    proof = '\n'.join(wire(dict(rule=op, inputs=args, result=out)) for op, args, out in steps)
    return {'query': wire(query), 'proof': proof}
