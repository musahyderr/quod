"""A max or min of a quadratic f(x) = x^T Q x + b.x + c over all of R^n, with no other condition, is decided exactly:
when Q (for min) or -Q (for max) is positive definite, by its leading minors, the point x* with 2Q x* = -b is the
only critical point and f(x) = f(x*) + (x - x*)^T Q (x - x*), so f(x*) is the exact least (greatest) value. Anything
else (an indefinite or singular Q, a bounded domain, a condition) is left to the search, which must still never give
a wrong answer."""
import os, sys, random, re
from fractions import Fraction
from decimal import Decimal
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from quod import program

failed = 0


def run(body):
    sh, (q,) = program.parse_program('question t\n%s\nanswer m\nend\n' % body, 't')
    return program.run_question(q, sh)


def report(ok, what, extra=''):
    global failed
    failed += not ok
    print('ok  ' if ok else 'FAIL', what, '' if ok else extra)


def holds(answer, truth):
    m = re.fullmatch(r'(-?[\d.e+-]+) \(\+/- ([\d.e+-]+)\)', answer or '')
    if m:
        t = Decimal(truth.numerator) / Decimal(truth.denominator)
        return abs(t - Decimal(m.group(1))) <= Decimal(m.group(2))
    try:
        return Fraction(answer) == truth
    except (ValueError, TypeError, ZeroDivisionError):
        return False


exact = [('var x, y in R\nfind m = max 6x + 4y - 2x^2 + 2x*y - y^2', Fraction(29)),
         ('var x, y, z in R\ngiven x + y + z = 6\nfind m = max x*y + y*z + z*x', Fraction(12)),
         ('var x in R\nfind m = max 6x - x^2 + 4', Fraction(13)),
         ('var x, y in R\ngiven x - 2y = 10\nfind m = min x^2 + y^2', Fraction(20)),
         ('var x, y, z in R\nfind m = min x^2 + y^2 + z^2 - 2x + 4y', Fraction(-5)),
         ('var x, y in R\nfind m = min 3x^2 + 2x*y + y^2 - x/2 + 7', Fraction(223, 32))]
for body, truth in exact:
    r = run(body)
    report(r['status'] == 'ANSWERED' and r['level'] == 'EXACT' and holds(r['answer'], truth) and (r.get('check') or {}).get('status') != 'failed',
           'exact: %s = %s' % (body.replace('\n', ' | '), truth), (r['status'], r.get('level'), r.get('answer'), r.get('check'), r.get('detail')))

# no least or greatest value, or one the exact method must not claim: refused, or the true value from the search
never_wrong = [('var x, y in R\nfind m = max x^2 + y^2', None), ('var x, y in R\nfind m = min x^2 - y^2', None),
               ('var x, y in R\nfind m = min x*y', None), ('var x, y in R\nfind m = min x^2 + y^2 - 4x*y', None),
               ('var x, y in R\nfind m = min x + y', None),
               ('var x, y in R\nfind m = min (x + y)^2 + 1', Fraction(1)),                 # singular: a whole line of minima
               ('var x in [0, 1], y in R\nfind m = min (x - 2)^2 + y^2', Fraction(1)),     # bounded domain: not for this method
               ('var x, y in R\ngiven x^2 + y^2 <= 1\nfind m = max x + y - x^2', None)]   # a condition: not for this method
for body, truth in never_wrong:
    r = run(body)
    ok = r['status'] != 'ANSWERED' if truth is None else (r['status'] != 'ANSWERED' or holds(r['answer'], truth))
    if body.endswith('x^2') and r['status'] == 'ANSWERED':
        ok = r['level'] != 'EXACT'
    report(ok, 'never wrong: ' + body.replace('\n', ' | '), (r['status'], r.get('level'), r.get('answer')))


def det(m):
    """exact determinant by cofactors (independent of the engine's elimination)"""
    if len(m) == 1:
        return m[0][0]
    return sum((-1) ** j * m[0][j] * det([row[:j] + row[j + 1:] for row in m[1:]]) for j in range(len(m)))


rng = random.Random(3)
bad, counts = [], {'exact': 0, 'other': 0, 'refused': 0}
for i in range(30):
    n = rng.choice([2, 3])
    xs = 'xyz'[:n]
    L = [[rng.randint(-3, 3) for _ in range(n)] for _ in range(n)]
    Q = [[sum(L[i2][k] * L[j][k] for k in range(n)) + (i2 == j) * rng.randint(1, 3) for j in range(n)] for i2 in range(n)]
    indefinite = i % 3 == 2
    if indefinite:
        Q[0][0] = -Q[0][0] - 1
    b = [rng.randint(-9, 9) for _ in range(n)]
    c = rng.randint(-9, 9)
    terms = ['(%d)*%s*%s' % (Q[a][a2] * (1 if a == a2 else 2), xs[a], xs[a2]) for a in range(n) for a2 in range(a, n) if Q[a][a2]]
    terms += ['(%d)*%s' % (b[a], xs[a]) for a in range(n) if b[a]] + ['(%d)' % c]
    body = 'var %s in R\nfind m = min %s' % (', '.join(xs), ' + '.join(terms))
    # min of x^T Q x + b.x + c is c - b^T Q^-1 b / 4, by Cramer's rule
    D = det(Q)
    definite = all(det([row[:k] for row in Q[:k]]) > 0 for k in range(1, n + 1))
    truth = None
    if definite:
        sol = [Fraction(det([[(-Fraction(b[r2], 2) if j == k else Q[r2][j]) for j in range(n)] for r2 in range(n)]), D) for k in range(n)]
        truth = c + sum(b[k] * sol[k] for k in range(n)) / 2
    r = run(body)
    if r['status'] == 'ANSWERED':
        counts['exact' if r['level'] == 'EXACT' else 'other'] += 1
        if truth is None or not holds(r['answer'], truth):
            bad.append((body, r['answer'], truth))
    else:
        counts['refused'] += 1
        if definite:
            bad.append(('refused', body))
report(not bad, 'random quadratics: definite ones exact and right, indefinite ones refused %s' % counts, bad[:3])
print('%d failed' % failed)
sys.exit(1 if failed else 0)
