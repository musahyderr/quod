"""Stand-alone replay of one certificate: Python standard library only, exact rational arithmetic only.

    python -I -B replay.py            (reads certificate.json and CLAIM.md beside this file)

Exit 0: the claim was proved again from nothing but the statement. Exit 1: rejected, with the reason.
"""
import ast
import itertools
import json
import os
import sys
from fractions import Fraction

MAX_POWER, MAX_CASES = 200, 200000
MAX_DEGREE, MAX_BITS = 2000, 20000  # beyond these a certificate is rejected, not computed


class Bad(Exception):
    pass


def parse(text):
    try:
        return ast.parse(str(text).replace('^', '**').strip(), mode='eval').body
    except SyntaxError:
        raise Bad('not an expression: %r' % text)


# ---- polynomials: lists of Fractions, lowest degree first, no trailing zeros

def trim(p):
    while p and not p[-1]:
        p.pop()
    return p


def add(a, b, s=1):
    return trim([x + s * y for x, y in itertools.zip_longest(a, b, fillvalue=Fraction(0))])


def bits(x):
    return x.numerator.bit_length() + x.denominator.bit_length()


def mul(a, b):
    if len(a) + len(b) > MAX_DEGREE + 2 or max(map(bits, a), default=0) + max(map(bits, b), default=0) > MAX_BITS:
        raise Bad('the numbers or the degree are too large')
    out = [Fraction(0)] * max(len(a) + len(b) - 1, 0)
    for i, x in enumerate(a):
        for j, y in enumerate(b):
            out[i + j] += x * y
    return trim(out)


def divide(a, b):
    a, q = a[:], [Fraction(0)] * max(len(a) - len(b) + 1, 0)
    while len(a) >= len(b):
        c, s = a[-1] / b[-1], len(a) - len(b)
        q[s] = c
        for i, d in enumerate(b):
            a[s + i] -= c * d
        a.pop()
        trim(a)
    return trim(q), a


def value(p, x):
    v = Fraction(0)
    for c in reversed(p):
        v = v * x + c
    return v


def rational(node, var):
    """(numerator, denominator) of a rational expression in one variable."""
    if isinstance(node, ast.Constant) and type(node.value) is int:
        return trim([Fraction(node.value)]), [Fraction(1)]
    if isinstance(node, ast.Name) and node.id == var:
        return [Fraction(0), Fraction(1)], [Fraction(1)]
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.USub, ast.UAdd)):
        n, d = rational(node.operand, var)
        return ([-c for c in n] if isinstance(node.op, ast.USub) else n), d
    if isinstance(node, ast.BinOp):
        n, d = rational(node.left, var)
        if isinstance(node.op, ast.Pow):
            e = constant(node.right)
            if e.denominator != 1 or abs(e) > MAX_POWER:
                raise Bad('a power must be a whole number up to %d' % MAX_POWER)
            if e < 0:
                if not n:
                    raise Bad('division by zero')
                n, d, e = d, n, -e
            rn, rd = [Fraction(1)], [Fraction(1)]
            for _ in range(int(e)):
                rn, rd = mul(rn, n), mul(rd, d)
            return rn, rd
        m, e = rational(node.right, var)
        if isinstance(node.op, (ast.Add, ast.Sub)):
            return add(mul(n, e), mul(m, d), 1 if isinstance(node.op, ast.Add) else -1), mul(d, e)
        if isinstance(node.op, ast.Mult):
            return mul(n, m), mul(d, e)
        if isinstance(node.op, ast.Div):
            if not m:
                raise Bad('division by zero')
            return mul(n, e), mul(d, m)
    raise Bad('only + - * / ^, whole numbers and the variable %r are allowed' % var)


def constant(node):
    n, d = rational(node, None)
    return value(n, 0) / value(d, 0)


def polynomial(spec, var):
    if isinstance(spec, list):
        return trim([constant(parse(c)) for c in spec])
    n, d = rational(parse(spec), var)
    if len(d) != 1:
        raise Bad('not a polynomial')
    return [c / d[0] for c in n]


# ---- Sturm

def sturm(p):
    """The Sturm chain of the square-free part of p."""
    if not p:
        raise Bad('the zero polynomial')
    g, r = p, [i * c for i, c in enumerate(p)][1:]
    while r:
        g, r = r, divide(g, r)[1]
    f = divide(p, g)[0]
    chain = [f, [i * c for i, c in enumerate(f)][1:]]
    while len(chain[-1]) > 1:
        chain.append([-c for c in divide(chain[-2], chain[-1])[1]])
    return [[c / abs(q[-1]) for c in q] for q in chain if q]


def changes(chain, x):
    s = [v > 0 for v in (value(q, x) for q in chain) if v]
    return sum(u != v for u, v in zip(s, s[1:]))


def root_witness(claim):
    var = claim.get('var', 'x')
    p, a, b = polynomial(claim['poly'], var), constant(parse(claim['a'])), constant(parse(claim['b']))
    if not a < b:
        raise Bad('the interval needs a < b')
    chain = sturm(p)
    va, vb, at_a = changes(chain, a), changes(chain, b), value(chain[0], a) == 0
    return {'chain': [[str(c) for c in q] for q in chain], 'changes_at_a': va, 'changes_at_b': vb, 'root_at_a': at_a,
            'roots': va - vb + at_a, 'positive_at_a': value(p, a) > 0}


# ---- finite counts

OPS = {ast.Add: lambda a, b: a + b, ast.Sub: lambda a, b: a - b, ast.Mult: lambda a, b: a * b}
CMPS = {ast.Eq: lambda a, b: a == b, ast.NotEq: lambda a, b: a != b, ast.Lt: lambda a, b: a < b,
        ast.LtE: lambda a, b: a <= b, ast.Gt: lambda a, b: a > b, ast.GtE: lambda a, b: a >= b}


def holds(node, env):
    """The value of a condition or of a whole number inside it."""
    if isinstance(node, ast.Constant) and type(node.value) is int:
        return node.value
    if isinstance(node, ast.Name) and node.id in env:
        return env[node.id]
    if isinstance(node, ast.BoolOp):
        return (all if isinstance(node.op, ast.And) else any)(holds(v, env) for v in node.values)
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Not):
        return not holds(node.operand, env)
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
        return -holds(node.operand, env)
    if isinstance(node, ast.Compare) and len(node.ops) == 1 and type(node.ops[0]) in CMPS:
        return CMPS[type(node.ops[0])](holds(node.left, env), holds(node.comparators[0], env))
    if isinstance(node, ast.BinOp):
        a, b = holds(node.left, env), holds(node.right, env)
        if isinstance(node.op, ast.Mult) and a.bit_length() + b.bit_length() > MAX_BITS or \
                isinstance(node.op, ast.Pow) and a.bit_length() * b > MAX_BITS:
            raise Bad('the numbers are too large')
        if type(node.op) in OPS:
            return OPS[type(node.op)](a, b)
        if isinstance(node.op, ast.Mod) and b > 0:
            return a % b
        if isinstance(node.op, ast.Pow) and 0 <= b <= MAX_POWER:
            return a ** b
    raise Bad('the condition uses something that is not allowed')


def count(claim):
    names, spans, total = list(claim['ranges']), [], 1
    for lo, hi in claim['ranges'].values():
        if type(lo) is not int or type(hi) is not int or hi < lo:
            raise Bad('a range is [first, last] in whole numbers')
        spans.append(range(lo, hi + 1))
        total *= len(spans[-1])
    if total > MAX_CASES:
        raise Bad('more than %d cases' % MAX_CASES)
    cond = parse(claim['condition'])
    return sum(bool(holds(cond, dict(zip(names, t)))) for t in itertools.product(*spans))


# ---- the claims

def sentence(c):
    """The claim in plain words, from the data alone."""
    kind, var = c.get('claim'), c.get('var', 'x')
    if kind in ('roots', 'positive'):
        p = c['poly']
        if isinstance(p, list):
            p = ' + '.join('(%s)*%s^%d' % (k, var, i) for i, k in enumerate(p) if str(k) != '0')
        where = '%s in the closed interval [%s, %s]' % (var, c['a'], c['b'])
        if kind == 'roots':
            return 'The polynomial p(%s) = %s has exactly %s distinct real roots for %s.' % (var, p, c['count'], where)
        return 'The polynomial p(%s) = %s is positive for every %s.' % (var, p, where)
    if kind == 'identity':
        return 'As rational functions of %s (so wherever both sides are defined): %s = %s.' % (var, c['lhs'], c['rhs'])
    if kind == 'count':
        ranges = ', '.join('%s from %d to %d' % (n, lo, hi) for n, (lo, hi) in c['ranges'].items())
        return 'Exactly %s choices of %s satisfy: %s.' % (c['count'], ranges, c['condition'])
    raise Bad('unknown kind of claim: %r' % kind)


def witness(c):
    """Prove the claim again; Bad if it is false. Returns the data of the proof."""
    kind = c.get('claim')
    if kind in ('roots', 'positive'):
        w = root_witness(c)
        if kind == 'roots' and w['roots'] != c['count']:
            raise Bad('false: there are %d roots, not %s' % (w['roots'], c['count']))
        if kind == 'positive' and (w['roots'] or not w['positive_at_a']):
            raise Bad('false: p is not positive on the whole interval')
        return w
    if kind == 'identity':
        var = c.get('var', 'x')
        (n, d), (m, e) = rational(parse(c['lhs']), var), rational(parse(c['rhs']), var)
        if not d or not e:
            raise Bad('a denominator is identically zero')
        if add(mul(n, e), mul(m, d), -1):
            raise Bad('false: the two sides differ')
        return {'cross_difference': 'zero'}
    if kind == 'count':
        n = count(c)
        if n != c['count']:
            raise Bad('false: the count is %d, not %s' % (n, c['count']))
        return {'count': n}
    raise Bad('unknown kind of claim: %r' % kind)


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    try:
        cert = json.load(open(os.path.join(here, 'certificate.json'), encoding='utf-8'))
        claim = cert['claim']
        words = sentence(claim)
        md = open(os.path.join(here, 'CLAIM.md'), encoding='utf-8').read()
        stated = md.split('# Claim', 1)[-1].split('# Checking it', 1)[0]
        if ' '.join(stated.split()) != ' '.join(words.split()):  # M06: the whole claim section, whitespace normalised
            raise Bad('CLAIM.md does not state the claim that certificate.json holds')
        if witness(claim) != cert['witness']:
            raise Bad('the certificate data is not what the claim gives')
    except Exception as ex:  # anything unreadable is a rejection
        print('REJECTED: %s' % (ex if isinstance(ex, Bad) else '%s: %s' % (type(ex).__name__, ex)))
        return 1
    print('VERIFIED: %s' % words)
    return 0


if __name__ == '__main__':
    sys.exit(main())
