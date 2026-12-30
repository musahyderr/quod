"""Remove an unknown through an equation before a max, min, sup or inf.

An equation p = 0, p a polynomial with rational coefficients that holds the unknown v to the first power, reads
p = A*v + B with A and B free of v, so it says v = -B/A wherever A is not zero. The unknown is removed only when A
cannot be zero on the domain: a nonzero constant, or a single product c * x^i * y^j ... of unknowns whose domains
exclude 0 (a, b in (0, inf) for abc = 1). Then the points that satisfy every condition and the values of the target
are the same with v replaced by -B/A, provided v's own domain is kept: it is added as conditions on -B/A, with its
exact ends (an end that is not an exact rational keeps v). Only plain expressions are rewritten: after inlining, the
target and every condition use numbers, unknowns, arithmetic and ordinary functions, nothing that binds a name or
calls a definition. The removed values are put back into the solution points, so the re-check sees every unknown."""
import math
from fractions import Fraction
from . import symdiff
from .interval import I
from .evaluate import creal

try:
    import flint
except ImportError:  # without python-flint nothing is removed
    flint = None

PLAIN = {'num', 'name', 'bin', 'neg', 'call', 'cmp', 'and', 'or', 'not'}


def _plain(e, defs, lets):
    t = e[0]
    if t not in PLAIN:
        return False
    if t == 'name':
        return e[1] not in lets and e[1] not in defs
    if t == 'num':
        return isinstance(e[1], (int, Fraction))
    if t == 'call':
        f = e[1]
        if f in defs or f in symdiff.BINDERS or f == 'identity' or f.endswith("'"):
            return False
        return all(_plain(a, defs, lets) for a in e[2])
    if t == 'cmp':
        return all(_plain(a, defs, lets) for a in e[2])
    return all(_plain(p, defs, lets) for p in e[1:] if isinstance(p, tuple))


def _never_zero(v):
    return v.lo > 0 or (v.lo == 0 and v.lo_open) or v.hi < 0 or (v.hi == 0 and v.hi_open)


def _domain(v, e):
    """Conditions on the expression e that say it lies in v's domain; None if an end is not an exact rational."""
    ends = getattr(v, 'exact', (None, None))
    out = []
    for end, side, opn in ((v.lo, 0, v.lo_open), (v.hi, 1, v.hi_open)):
        if math.isinf(end):
            continue
        x = ends[side]
        if x is None:
            return None
        op = ('>' if opn else '>=') if side == 0 else ('<' if opn else '<=')
        out.append(('cmp', [op], [e, ('num', Fraction(x))]))
    return out


def to_ast(p, names):
    """A polynomial as a plain expression: no factor 1, a minus sign for -1, higher degrees first."""
    out = None
    for mono, c in sorted(p.to_dict().items(), key=lambda t: (-sum(t[0]), t[0])):
        c = Fraction(int(c.p), int(c.q))
        term = None
        for n, k in zip(names, mono):
            k = int(k)
            if k:
                f = ('name', n) if k == 1 else ('bin', '^', ('name', n), ('num', Fraction(k)))
                term = f if term is None else ('bin', '*', term, f)
        if term is None:
            term = ('num', abs(c))
        elif abs(c) != 1:
            term = ('bin', '*', ('num', abs(c)), term)
        if out is None:
            out = ('neg', term) if c < 0 else term
        else:
            out = ('bin', '-' if c < 0 else '+', out, term)
    return out if out is not None else ('num', Fraction(0))


def _removal(p, reals, ctx):
    """(index, expression) of the best unknown that p = 0 gives outright with a coefficient that is never zero."""
    names = [v.name for v in reals]
    terms = p.to_dict()
    best = None
    for i, v in enumerate(reals):
        degs = [m[i] for m in terms]
        if not degs or max(degs) != 1:
            continue
        lin = {m: c for m, c in terms.items() if m[i] == 1}
        if len(lin) != 1:
            continue
        (mono, c), = lin.items()
        others = [j for j, k in enumerate(mono) if k and j != i]
        if not all(_never_zero(reals[j]) for j in others):
            continue
        rest = p - ctx.from_dict(lin)
        if others:
            a = ctx.from_dict({tuple(0 if j == i else k for j, k in enumerate(mono)): c})
            e = ('bin', '/', to_ast(-rest, names), to_ast(a, names))
        else:
            e = to_ast(-rest * (1 / flint.fmpq(c)), names)
        score = (len(others), len(rest.to_dict()))
        if best is None or score < best[0]:
            best = (score, i, e)
    return None if best is None else best[1:]


def _rational(e, ctx, names, reals):
    """Return numerator and denominator, retaining all possible poles, or None."""
    from .factorsplit import to_poly, NotPoly
    t = e[0]
    try:
        if t in ('num', 'name'):
            return to_poly(e, ctx, names), ctx.from_dict({}) + 1
    except (NotPoly, ZeroDivisionError, ValueError, TypeError):
        return None
    if t == 'neg':
        r = _rational(e[1], ctx, names, reals)
        return None if r is None else (-r[0], r[1])
    if t != 'bin':
        return None
    op, a = e[1], _rational(e[2], ctx, names, reals)
    if a is None:
        return None
    if op == '^':
        k = e[3]
        if k[0] != 'num' or not isinstance(k[1], (int, Fraction)) or Fraction(k[1]).denominator != 1 or abs(k[1]) > 12:
            return None
        # A nonpositive exponent removes the base denominator from d.
        if k[1] <= 0 and not _monomial_never_zero(a[1], reals):
            return None
        n, d = (a[0] ** int(k[1]), a[1] ** int(k[1])) if k[1] >= 0 else (a[1] ** -int(k[1]), a[0] ** -int(k[1]))
        return None if d.is_zero() else (n, d)
    b = _rational(e[3], ctx, names, reals)
    if b is None:
        return None
    if op == '+':
        return a[0] * b[1] + b[0] * a[1], a[1] * b[1]
    if op == '-':
        return a[0] * b[1] - b[0] * a[1], a[1] * b[1]
    if op == '*':
        return a[0] * b[0], a[1] * b[1]
    if op == '/':
        # Inverting b would turn a pole of b into a zero of the result.
        if not _monomial_never_zero(b[1], reals):
            return None
        return (None if b[0].is_zero() else (a[0] * b[1], a[1] * b[0]))
    return None


def _monomial_never_zero(p, reals):
    terms = p.to_dict()
    return len(terms) == 1 and all(not k or _never_zero(reals[j]) for j, k in enumerate(next(iter(terms))))


def _laurent(n, d, names):
    """n/d as a sum of terms c * x^i * y^j with integer exponents, d a single term; signs and order as in to_ast."""
    (dm, dc), = d.to_dict().items()
    out = None
    for mono, c in sorted(n.to_dict().items(), key=lambda t: (-sum(t[0]), t[0])):
        c = Fraction(int(c.p), int(c.q)) / Fraction(int(dc.p), int(dc.q))
        up, down = None, None
        for nm, k in zip(names, (int(a) - int(b) for a, b in zip(mono, dm))):
            if k:
                f = ('name', nm) if abs(k) == 1 else ('bin', '^', ('name', nm), ('num', Fraction(abs(k))))
                if k > 0:
                    up = f if up is None else ('bin', '*', up, f)
                else:
                    down = f if down is None else ('bin', '*', down, f)
        a = abs(c)
        if up is None:
            term = ('num', a)
        elif a != 1:
            term = ('bin', '*', ('num', a), up)
        else:
            term = up
        if down is not None:
            term = ('bin', '/', term, down)
        if out is None:
            out = ('neg', term) if c < 0 else term
        else:
            out = ('bin', '-' if c < 0 else '+', out, term)
    return out if out is not None else ('num', Fraction(0))


def tidy(e, reals, ctx):
    """e rewritten exactly where a part of it is a rational expression whose denominator, after cancelling only
    factors that are never zero on the domain, is a single term: a*(9/a) becomes 9, 1/(1/y) becomes y. A factor that
    may be zero is never cancelled, so the rewritten expression is defined at exactly the same points."""
    names = [v.name for v in reals]
    r = _rational(e, ctx, names, reals)
    if r is not None and not r[1].is_zero():
        n, d = r
        g = n.gcd(d)
        if not g.is_zero() and (g.is_constant() or _monomial_never_zero(g, reals)):
            n, d = n / g, d / g
            if len(d.to_dict()) == 1 and (d.is_constant() or _monomial_never_zero(d, reals)):
                return _laurent(n, d, names)
    t = e[0]
    if t == 'bin':
        return ('bin', e[1], tidy(e[2], reals, ctx), tidy(e[3], reals, ctx))
    if t == 'neg':
        return ('neg', tidy(e[1], reals, ctx))
    if t == 'call':
        return ('call', e[1], [tidy(a, reals, ctx) for a in e[2]])
    if t == 'cmp':
        return ('cmp', e[1], [tidy(a, reals, ctx) for a in e[2]])
    if t in ('and', 'or'):
        return (t, tidy(e[1], reals, ctx), tidy(e[2], reals, ctx))
    if t == 'not':
        return ('not', tidy(e[1], reals, ctx))
    return e


def plain(solver, target):
    """(target, givens) inlined, if both are plain expressions, else None."""
    ev = solver.mk('interval')
    defs, lets = ev.defs, ev.lets
    try:
        tgt = symdiff.inline(target, defs, lets)
    except (symdiff.NotDifferentiable, RecursionError):
        return None
    givens = list(solver.givens0)
    if not _plain(tgt, defs, lets) or not all(_plain(g, defs, lets) for g in givens):
        return None
    return tgt, givens


def reduced(solver, target):
    """(smaller solver, target, givens, back) or None. back(env) adds the removed unknowns to a solution point;
    givens are the conditions of the smaller problem as built here (the solver adds its own guards to them)."""
    if flint is None or solver.ints or len(solver.reals) < 2:
        return None
    from .factorsplit import to_poly, NotPoly
    from .solve import Solver
    got = plain(solver, target)
    if got is None:
        return None
    tgt, givens = got
    variables, removed = list(solver.vars), []
    while True:
        reals = [v for v in variables if v.kind == 'real']
        if len(reals) < 2:
            break
        names = [v.name for v in reals]
        ctx = flint.fmpq_mpoly_ctx.get(tuple(names), 'lex')
        found = None
        for k, g in enumerate(givens):
            if g[0] != 'cmp' or g[1] != ['=']:
                continue
            try:
                p = to_poly(g[2][0], ctx, names) - to_poly(g[2][1], ctx, names)
            except (NotPoly, ZeroDivisionError, OverflowError, ValueError, TypeError):
                continue
            if p.is_constant():
                continue
            got = _removal(p, reals, ctx)
            if got is None:
                continue
            v = reals[got[0]]
            conds = _domain(v, got[1])
            if conds is not None:
                found = (k, v, got[1], conds)
                break
        if found is None:
            break
        k, v, e, conds = found
        m = {v.name: e}
        givens = [symdiff.subst(g, m) for j, g in enumerate(givens) if j != k] + conds
        tgt = symdiff.subst(tgt, m)
        removed.append((v.name, e))
        variables = [w for w in variables if w is not v]
    if not removed:
        return None
    reals = [v for v in variables if v.kind == 'real']
    ctx = flint.fmpq_mpoly_ctx.get(tuple(v.name for v in reals), 'lex')
    tgt, givens = tidy(tgt, reals, ctx), [tidy(g, reals, ctx) for g in givens]
    sub = Solver(solver.mk, variables, givens)
    sub.plain_givens = givens

    def back(env):
        env = dict(env)
        for name, e in reversed(removed):
            env[name] = I.of(creal(solver.mk('interval').ev(e, dict(env))))
        return env
    return sub, tgt, givens, back
