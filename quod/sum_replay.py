"""Exact finite-sum receipt verifier, with no imports from the optimizer.

Pass an ORIGINAL trusted parsed question and shared context. A receipt alone
does not say what was asked. Unsupported syntax, exhausted structural bounds,
bad proposals and domain holes all fail closed. Not a rule of K1.
"""
from fractions import Fraction as F
from math import comb
from hashlib import sha256
from .finite_math import (Unsupported, need, checked, number, literal,
                          evaluate, away, degrees, integer_poly, finite_range)


def shape(q, shared):
    # Restrict to pure questions. In particular a let/def can shadow a name.
    need(not getattr(q, 'broken', None) and not q.slips and q.answer is not None
         and not any((q.readings, q.vars, q.finds, q.givens, q.options, q.pick,
                      q.expects, q.checks, q.derived, q.hints, q.integer, q.defects)))
    for block in (q, shared):
        need(block is None or not any((block.defs, block.lets, block.odes, block.derived)))
    # A parser may have retained the last of several answer statements.
    # Do not bind a valid single-answer receipt to that malformed source.
    seen = False
    for _, line in q.lines:
        if line.startswith(('answer ', 'pick ')):
            need(not seen)
            seen = True
    need(seen)
    tree = q.answer
    # Iterating a growing list visits every child once. Check capacity
    # before extending, so even a malformed wide node stays bounded.
    nodes = [tree]
    for t in nodes:
        kind = type(t)
        if kind is str or t is None:
            continue
        if kind is tuple or kind is list:
            if len(nodes) + len(t) > 256:
                raise Unsupported('expression too large')
            nodes.extend(t)
        else:
            need((kind is F or kind is int) and t.denominator == 1
                 and t.numerator.bit_length() <= 80)
    # Parser-version-specific commitment. The checks below use the AST itself.
    return sha256(repr((q.qid, tree)).encode('utf8')).hexdigest()


def part(e, k, a, b, proof):
    need(type(proof) is list and 1 <= len(proof) <= 5)
    rule, n = proof[0], b-a+1
    if rule == 'split':
        need(len(proof) == 3 and e[0] == 'bin' and e[1] in ('+', '-'))
        l, r = (part(t, k, a, b, p) for t, p in zip(e[2:], proof[1:]))
        return checked(l+r if e[1] == '+' else l-r)
    if rule == 'residues':
        need(len(proof) == 2 and e[:2] == ('call','mod') and len(e[2]) == 2)
        arg, modulus = e[2]
        m = proof[1]
        need(type(m) is int and 1 <= m <= 256 and literal(modulus) == m)
        integer_poly(arg, k)
        # Count how often each residue occurs in the inclusive range.
        return F(sum(((b-i)//m - (a-1-i)//m) * (int(evaluate(arg,k,i)) % m) for i in range(m)))
    u, v = degrees(e, k, a, b)
    if rule == 'newton':
        need(len(proof) == 2 and type(proof[1]) is list and 0 < len(proof[1]) <= 13 and v == 0)
        c = list(map(number, proof[1]))
        if all(x.denominator == 1 for x in c):
            c = [x.numerator for x in c]
        d = max(u, len(c)-1)
        need(d <= 12 and n > d)
        def prefix(j):
            return checked(sum(x*comb(j, i+1) for i, x in enumerate(c)))
        # Delta(prefix) and the body have degree <= d, equal at d+1 indices.
        prev = prefix(0)
        for j in range(d+1):
            nxt = prefix(j+1)
            need(nxt-prev == evaluate(e,k,a+j))
            prev = nxt
        return F(prefix(n))
    need(rule == 'shift' and len(proof) == 5)
    p, q, scale = map(number, proof[1:4])
    h = proof[4]
    need(p and type(h) is int and 1 <= h <= 32)
    if p.denominator == q.denominator == scale.denominator == 1:
        p, q, scale = p.numerator, q.numerator, scale.numerator
    away(p, q, a, b+h)
    d = max(u+2, v)  # difference of reciprocals has constant numerator
    need(d <= 32 and n > d)
    def f(i):
        return checked(F(scale,p*i+q))
    for j in range(a, a+d+1):
        need(evaluate(e,k,j) == f(j)-f(j+h))
    return checked(sum(f(a+j)-f(b+1+j) for j in range(h)))


def calculate(q, shared, receipt):
    need(type(receipt) is dict and set(receipt) == {'format','target','steps','value'})
    need(receipt['target'] == shape(q, shared))
    steps = receipt['steps']
    need(type(steps) is list and 0 < len(steps) <= 8)
    extended = any(type(t) is list and t and t[0] in ('grid','jet','orbit') for t in steps)
    need(receipt['format'] == ('flk-finite/2' if extended else 'flk-finite/1'))
    if q.answer[:2] == ('call', 'deriv'):
        from . import jets
        args = jets.parameters(q.answer)
        need(steps == [['jet', str(args[-1])]])
        return jets.solve(args)
    used = 0

    def go(e):
        nonlocal used
        if e[0] == 'comp' and e[1] in ('sum','count'):
            need(used < len(steps))
            k, a, b = finite_range(e)
            used += 1
            step = steps[used-1]
            if type(step) is list and step and step[0] == 'grid':
                from . import lattice
                args = lattice.decode(e[2],k,a,b,e[1])
                need(step == ['grid', *map(str,args)])
                return checked(F(lattice.solve(args, replay=True)))
            need(e[1] == 'sum')
            if type(step) is list and step and step[0] == 'orbit':
                from . import lattice
                exact, total = lattice.orbit(e[2],k,a,b)
                need(len(step)==3 and all(type(i) is int for i in step[1:]) and step==exact)
                return checked(F(total))
            return part(e[2], k, a, b, step)
        if e[0] == 'bin' and e[1] in ('+', '-', '*', '/'):
            x, y = go(e[2]), go(e[3])
            if e[1] == '+':
                return checked(x+y)
            if e[1] == '-':
                return checked(x-y)
            return checked(x*y if e[1] == '*' else x/y)
        return literal(e)
    result = go(q.answer)
    need(used == len(steps))
    return result


def verify(q, shared, receipt, expected):
    """Check a decoded receipt and the requested answer against the original question."""
    try:
        return str(calculate(q, shared, receipt)) == receipt['value'] == expected
    except (ArithmeticError, ValueError, TypeError, KeyError, IndexError, RecursionError, AttributeError):
        return False
