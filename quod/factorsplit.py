"""Conditions that follow from the givens by factoring, for a search over unknowns that range over all of R.

Polynomial givens with rational coefficients only (no division by an unknown, no functions). An unknown that an
equation gives outright (x = r, r free of x) is put into the other equations; each result is factored over Q, and
a product is 0 only where one of its factors is 0. A factor that gives some unknown outright is put into every
given: if one of them becomes false for every value of the rest (a nonzero constant = 0, or a false comparison of
constants), that factor never vanishes on the solutions. When one factor is left, `factor = 0` follows from the
givens and is returned as a new condition. An equation whose sides cancel to a lower degree (h^2 + k^2 = (h - 6)^2
+ (k - 2)^2) is returned expanded as well. It adds nothing that the givens do not already say: the solutions are
the same, and an interval search can leave out far regions where the new condition fails. Without python-flint
nothing is added."""
from fractions import Fraction

try:
    import flint
except ImportError:  # optional: the search still works, only without these conditions
    flint = None

OPS = {'=': lambda k: k == 0, '<': lambda k: k < 0, '<=': lambda k: k <= 0, '>': lambda k: k > 0,
       '>=': lambda k: k >= 0, '!=': lambda k: k != 0}


class NotPoly(Exception):
    pass


def to_poly(t, ctx, names):
    k = t[0]
    if k == 'num':
        if not isinstance(t[1], (int, Fraction)):
            raise NotPoly
        return ctx.from_dict({}) + flint.fmpq(Fraction(t[1]).numerator, Fraction(t[1]).denominator)
    if k == 'name':
        if t[1] not in names:
            raise NotPoly
        return ctx.gens()[names.index(t[1])]
    if k == 'neg':
        return -to_poly(t[1], ctx, names)
    if k != 'bin':
        raise NotPoly
    op, a, b = t[1], t[2], t[3]
    if op in ('+', '-', '*'):
        x, y = to_poly(a, ctx, names), to_poly(b, ctx, names)
        return x + y if op == '+' else x - y if op == '-' else x * y
    if op == '/':
        d = to_poly(b, ctx, names)
        if not d.is_constant() or d.is_zero():
            raise NotPoly
        return to_poly(a, ctx, names) * (1 / flint.fmpq(d.leading_coefficient()))
    if op == '^' and b[0] == 'num' and isinstance(b[1], (int, Fraction)) and Fraction(b[1]).denominator == 1 and 0 <= b[1] <= 12:
        return to_poly(a, ctx, names) ** int(b[1])
    raise NotPoly


def to_ast(p, names):
    """A polynomial back as an expression with exact rational coefficients."""
    out = None
    for mono, c in p.to_dict().items():
        term = ('num', Fraction(int(c.p), int(c.q)))
        for n, e in zip(names, mono):
            if e:
                f = ('name', n) if e == 1 else ('bin', '^', ('name', n), ('num', Fraction(e)))
                term = ('bin', '*', term, f)
        out = term if out is None else ('bin', '+', out, term)
    return out if out is not None else ('num', Fraction(0))


def solved_for(p, names):
    """[(i, r)]: p = 0 says x_i = r, r free of x_i (x_i appears once, to the first power, with a constant factor)."""
    out = []
    for i in range(len(names)):
        degs = [m[i] for m in p.to_dict()]
        if max(degs, default=0) != 1:
            continue
        lin = {m: c for m, c in p.to_dict().items() if m[i] == 1}
        if len(lin) != 1 or any(e for j, e in enumerate(next(iter(lin))) if j != i):
            continue
        a = next(iter(lin.values()))
        rest = p - p.context().from_dict(lin)
        out.append((i, -rest * (1 / flint.fmpq(a))))
    return out


def put(p, i, r):
    gens = list(p.context().gens())
    gens[i] = r
    return p.compose(*gens)


def implied(givens, names, limit=12):
    if flint is None or not names:
        return []
    names = list(names)
    ctx = flint.fmpq_mpoly_ctx.get(tuple(names), 'lex')
    eqs, rels, expanded = [], [], []
    for g in givens:
        if g[0] != 'cmp' or len(g[1]) != 1 or g[1][0] not in OPS:
            continue
        try:
            lp, rp = to_poly(g[2][0], ctx, names), to_poly(g[2][1], ctx, names)
        except (NotPoly, ZeroDivisionError, OverflowError, ValueError, TypeError):
            continue
        p = lp - rp
        rels.append((g[1][0], p))
        if g[1][0] == '=':
            eqs.append(p)
            if not p.is_constant() and p.total_degree() < max(lp.total_degree(), rp.total_degree()):
                expanded.append(p)  # the sides cancel on paper: the expanded equation has a lower degree
    out, seen = [], set()
    for p in expanded:
        p = p * (1 / flint.fmpq(p.leading_coefficient()))
        if str(p) not in seen:
            seen.add(str(p))
            out.append(('cmp', ['='], [to_ast(p, names), ('num', Fraction(0))]))
    if len(eqs) < 2 or len(eqs) > limit:
        return out

    def ruled_out(f):
        for i, r in solved_for(f, names):
            for op, p in rels:
                q = put(p, i, r)
                if q.is_constant() and not OPS[op](Fraction(int(q.leading_coefficient().p), int(q.leading_coefficient().q)) if not q.is_zero() else 0):
                    return True
        return False
    derived = []
    for k, e in enumerate(eqs):
        for i, r in solved_for(e, names):
            for j, other in enumerate(eqs):
                if j != k:
                    derived.append(put(other, i, r))
    for p in derived:
        if p.is_constant() or p.total_degree() > 8:
            continue
        _, facs = p.factor()
        facs = [f * (1 / flint.fmpq(f.leading_coefficient())) for f, _ in facs if not f.is_constant()]
        if len(facs) < 2:
            continue
        left = [f for f in facs if not ruled_out(f)]
        if len(left) == 1 and str(left[0]) not in seen:
            seen.add(str(left[0]))
            out.append(('cmp', ['='], [to_ast(left[0], names), ('num', Fraction(0))]))
    return out
