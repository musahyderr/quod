"""A fixed lower limit and a polynomial upper limit. No free integrand parameters."""
from fractions import Fraction as F
from .k1bind import polynomial, rational, require, token


def query(q, shared):
    require(not (q.givens or q.lets or q.vars or q.finds) and len(q.defs) <= 1)
    names = {'integral', 'deriv', 'abs', 'exp', 'cases', 'e', 'i', 'pi', 'inf', 'true', 'false'}
    outer = set(shared.lets) | set(shared.defs) if shared is not None else set()
    require(names.isdisjoint(outer) and set(q.defs).isdisjoint(names | outer))
    names |= outer | set(q.defs)
    e = q.answer
    require(e[:2] == ('call', 'deriv') and len(e[2]) == 3)
    body, x, point = e[2]
    require(x[0] == 'name' and x[1] not in names)
    param = x[1]
    if q.defs:
        key, (params, definition) = next(iter(q.defs.items()))
        require(body == ('call', key, [x]) and len(params) == 1 and params[0] not in names)
        param, body = params[0], definition
    require(body[:2] == ('call', 'integral') and len(body[2]) == 4)
    f, t, low, high = body[2]
    require(t[0] == 'name' and t[1] not in names | {param, x[1]})

    def coeff(e, var=t[1]):
        p = polynomial(e, [var])
        degree = max((j for j, in p), default=0)
        require(degree <= 16)
        return [token(p.get((j,), F(0))) for j in range(degree+1)]

    if f[:2] == ('call', 'cases'):
        require(len(f[2]) == 3)
        test, a, b = f[2]
        require(test[0] == 'cmp' and test[1] in (['<'], ['<=']) and test[2][0] == t)
        rule = ['cut', token(rational(test[2][1])), coeff(a), coeff(b)]
    elif f[0] == 'call' and f[1] in ('abs', 'exp'):
        require(len(f[2]) == 1)
        rule = [f[1], coeff(f[2][0])]
    else:
        rule = ['poly', coeff(f)]
    return ['ftc', token(rational(low)), coeff(high, param), token(rational(point)), rule]
