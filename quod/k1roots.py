"""Bind the precise polynomial, endpoints and full output of direct polynomial calls."""
from fractions import Fraction as F
import json
from math import lcm

from .k1bind import polynomial, rational, require, token
from .k1scalar import printed

CALLS = {'countroots', 'realroots', 'unitcircle', 'mahler', 'cyclotomic'}


def query(name, args, shadowed):
    if name == 'countroots_mult':
        require(name not in shadowed)
    require(len(args) == 2 or (name in ('countroots', 'countroots_mult') and len(args) == 4))
    expr, var = args[:2]
    require(var[0] == 'name' and var[1] not in shadowed | {'pi', 'i', 'e', 'inf'})
    terms = polynomial(expr, [var[1]])
    require(terms and max(terms)[0] <= 128)
    coefficients = [terms.get((j,), F(0)) for j in range(max(terms)[0]+1)]
    if name in ('mahler', 'unitcircle', 'cyclotomic'):
        if name == 'unitcircle':
            coefficients = [v/coefficients[-1] for v in coefficients]
        require(all(v.denominator == 1 for v in coefficients) and coefficients[-1] == 1)
        p = list(map(int, coefficients))
        if name == 'cyclotomic':
            require(1 < len(p) <= 17 and p[0])
            return ['noCyclotomic', p]
        require(3 <= len(p) and len(p) % 2 == 1 and p == p[::-1])
        return ['mahler' if name == 'mahler' else 'outside', p]

    # Scaling by a positive constant preserves the set of distinct roots.
    scale = lcm(*(v.denominator for v in coefficients))
    require(scale.bit_length() <= 4096)
    p = [int(v*scale) for v in coefficients]
    if name == 'realroots':
        return ['isolate', p]
    # Strict Cauchy bound. For a ray keep the finite endpoint even when it
    # lies beyond every root. Never turn an empty interval into a nonempty one.
    a = b = None
    if len(args) == 4:
        require('inf' not in shadowed)
        if args[2] != ('neg', ('name', 'inf')):
            a = rational(args[2])
        if args[3] != ('name', 'inf'):
            b = rational(args[3])
    limit = 1 + max((abs(F(v, p[-1])) for v in p[:-1]), default=F(0))
    if a is None:
        a = min(-limit, b-1) if b is not None else -limit
    if b is None:
        b = max(limit, a+1)
    require(a < b)
    return ['sturm_mult' if name == 'countroots_mult' else 'sturm', p, token(a), token(b), '[]']


def brackets(p, answer):
    require(answer.startswith('[') and answer.endswith(']'))
    parts = answer[1:-1].split(', ') if answer != '[]' else []
    require(len(parts) < len(p))
    out = []
    for part in parts:
        a, b = printed(part)
        if a == b:
            # K1 isolation needs non-root endpoints. First prove exact
            # membership by rational substitution, then require K1 to
            # establish uniqueness in this neighbourhood and completeness.
            require(max(a.numerator.bit_length(), a.denominator.bit_length()) <= 4096)
            v = F(0)
            for c in reversed(p):
                v = a*v+c
            require(v == 0)
            a, b = a-F(1, 10**30), a+F(1, 10**30)
        out.append([token(a), token(b)])
    return out


def expected(query, answer):
    kind, p = query[:2]
    if kind == 'isolate':
        return brackets(p, answer)
    if kind in ('sturm', 'sturm_mult'):
        return int(answer)
    if kind == 'mahler':
        return list(map(token, printed(answer)))
    if kind == 'outside':
        # K1 proves the reciprocal trace hypotheses. Inversion then pairs
        # every exterior root with an interior one, with multiplicities.
        triple = json.loads(answer)
        require(type(triple) is list and len(triple) == 3 and all(type(x) is int for x in triple))
        n = triple[2]
        require(triple == [n, len(p)-1-2*n, n])
        return n
    require(kind == 'noCyclotomic' and json.dumps(json.loads(answer)) == json.dumps([[], 0, p]))
    return 'TRUE'
