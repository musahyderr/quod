"""Exact comparisons with the ordered, distinct real roots of a polynomial."""
from . import k1roots
from .k1bind import rational, require, token
from .k1scalar import printed


def query(e, shadowed):
    blocked = {'maxrealroot', 'realroots', 'any', 'list', 'true', 'false', 'pi', 'i', 'inf', 'e'}
    require(blocked.isdisjoint(shadowed))

    def make(call, mode, vals):
        require(len(call[2]) == 2)
        _, p = k1roots.query('realroots', call[2], shadowed | blocked)
        require(len(p) >= 2)
        return ['root_order', p, mode, [token(rational(v)) for v in vals]]

    def equal(t):
        require(t[0] == 'cmp' and t[1] in (['='], ['==']) and len(t[2]) == 2)
        return t[2]

    if e[:2] == ('call', 'maxrealroot'):
        return make(e, 'max', [])
    if e[0] == 'comp':
        require(e[1] in ('any', 'list') and len(e[3]) == 1 and e[4] is None)
        (name, src), = e[3]
        require(type(name) is str and name not in blocked | shadowed)
        require(src[:2] == ('call', 'realroots'))
        a, b = equal(e[2])
        if b == ('name', name):
            a, b = b, a
        require(a == ('name', name))
        return make(src, e[1], [b])
    left, right = equal(e)
    if left[:2] == ('call', 'maxrealroot'):
        return make(left, 'largest', [right])
    require(left[:2] == ('call', 'realroots') and right[0] == 'list')
    require(1 <= len(right[1]) <= 128)
    return make(left, 'equals', right[1])


def expected(query, answer):
    def boolean(s):
        require(s in ('true', 'false'))
        return s.upper()
    if query[2] == 'max':
        return list(map(token, printed(answer)))
    if query[2] == 'list':
        require(answer.startswith('[') and answer.endswith(']'))
        return [boolean(b) for b in answer[1:-1].split(', ')]
    return boolean(answer)
