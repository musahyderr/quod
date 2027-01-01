"""The linear image of the unit circle or disk, with no clipping constraints."""
from fractions import Fraction as F
from math import isqrt
from .k1bind import Unsupported, polynomial, rational, require, token
from .parse import parse_expr


def wave(q, shared):
    """A nonconstant affine phase over R traverses the entire unit circle."""
    (x, domain), = q.vars
    (target, mode, body), = q.finds
    require(domain == 'R' and not (q.givens or q.lets or q.defs))
    require(mode in ('min', 'max', 'inf', 'sup') and q.answer == ('name', target))
    reserved = {'sin', 'cos', 'sqrt', 'pi', 'i', 'e', 'inf', 'R', 'true', 'false'}
    require(x != target and reserved.isdisjoint({x, target}))
    require(shared is None or (reserved | {x, target}).isdisjoint(set(shared.lets) | set(shared.defs)))
    phases = []
    coeff = [F(0), F(0)]

    def term(t, sign):
        if t[0] == 'bin' and t[1] in ('+', '-'):
            term(t[2], sign)
            term(t[3], sign if t[1] == '+' else -sign)
            return
        scale = ('num', F(1))
        if t[:2] == ('bin', '*'):
            scale, t = t[2:]
        require(t[0] == 'call' and t[1] in ('sin', 'cos') and len(t[2]) == 1)
        phase = polynomial(t[2][0], [x, 'pi'])
        require(set(phase) <= {(1, 0), (0, 1), (0, 0)} and phase.get((1, 0)))
        require(not phases or phases[0] == phase)
        phases.append(phase)
        if scale[:2] == ('call', 'sqrt'):
            # One radical times one wave. A circle rotation preserves the range.
            require(body[:2] == ('bin', '*') and len(scale[2]) == 1)
            c = rational(scale[2][0])
            d = c.numerator*c.denominator
            require(0 < d <= 4096)
            for i in range(isqrt(d)+1):
                j = isqrt(d-i*i)
                if i*i+j*j == d:
                    coeff[:] = [F(i, c.denominator), F(j, c.denominator)]
                    return
            require(False)
        coeff[int(t[1] == 'cos')] += sign*rational(scale)

    term(body, 1)
    require(any(coeff))
    return ['disk', mode, '=', *map(token, coeff)]


def query(q, shared):
    if len(q.vars) == 1:
        if q.vars[0][1] == 'R':
            try:
                return wave(q, shared)
            except Unsupported:
                from . import k1harmonic
                return k1harmonic.query(q, shared)
        from . import k1peak
        return k1peak.query(q, shared)
    require(len(q.vars) == 2 and len(q.givens) == 1 and not (q.lets or q.defs))
    (target, mode, body), = q.finds
    require(mode in ('max', 'min', 'inf', 'sup') and q.answer == ('name', target))
    names = [name for name, _ in q.vars]
    symbols = set(names) | {target}
    require(len(symbols) == 3 and symbols.isdisjoint({'e', 'i', 'inf', 'pi', 'true', 'false', 'R'}))
    require(shared is None or symbols.isdisjoint(set(shared.lets) | set(shared.defs)))
    for _, domain in q.vars:
        if domain != 'R':
            require(domain[0] == '[' and domain[-1] == ']' and domain.count(',') == 1)
            lo, hi = [rational(parse_expr(a.strip())) for a in domain[1:-1].split(',')]
            require(lo <= -1 and hi >= 1)
    g = q.givens[0]
    require(g[0] == 'cmp' and len(g[1]) == 1 and len(g[2]) == 2)
    op = '=' if g[1][0] == '==' else g[1][0]
    require(op in ('=', '<=', '<') and (op != '<' or mode in ('sup', 'inf')))
    p = polynomial(('bin', '-', *g[2]), names)
    require(p == {(2, 0): 1, (0, 2): 1, (0, 0): -1})
    t = polynomial(body, names)
    if t and set(t) <= {(2, 0), (1, 1), (0, 2)}:
        # Squaring x+iy maps each unit circle, open disk or closed disk
        # onto itself. In its coordinates the traceless quadratic is linear.
        a, b = t.get((2, 0), F(0)), t.get((1, 1), F(0))
        require(t.get((0, 2), F(0)) == -a)
        return ['disk', mode, op, token(a), token(b/2)]
    require(t and set(t) <= {(1, 0), (0, 1)})
    return ['disk', mode, op, token(t.get((1, 0), F(0))), token(t.get((0, 1), F(0)))]
