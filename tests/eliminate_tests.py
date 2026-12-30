"""An equation that holds one unknown v to the first power, p = A*v + B = 0, gives v = -B/A wherever A is not zero.
Before a max, min, sup or inf the engine removes v this way when A cannot be zero (a nonzero constant, or one
product of unknowns whose domains exclude 0), keeps v's own domain as conditions, and puts v back into the solution
points. The smaller problem has the same values, so answers become provable; a coefficient that may be zero, or a
domain condition that is dropped, would lose or add points, and both are tested here."""
import os, sys, random, re
from fractions import Fraction
from decimal import Decimal
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from quod import program

failed = 0


def run(body):
    sh, (q,) = program.parse_program('question t\n%s\nanswer m\nend\n' % body, 't')
    return program.run_question(q, sh)


def holds(answer, truth):
    m = re.fullmatch(r'(-?[\d.e+-]+) \(\+/- ([\d.e+-]+)\)', answer or '')
    if m:
        t = Decimal(repr(float(truth)))
        return abs(t - Decimal(m.group(1))) <= Decimal(m.group(2)) + Decimal('1e-9') * max(1, abs(t))
    try:
        return abs(float(Fraction(answer)) - float(truth)) <= 1e-12 * max(1, abs(float(truth)))
    except (ValueError, TypeError, ZeroDivisionError):
        return False


def report(ok, what, extra=''):
    global failed
    failed += not ok
    print('ok  ' if ok else 'FAIL', what, '' if ok else extra)


P2, P3 = 'var a, b in (0, inf)\n', 'var a, b, c in (0, inf)\n'
proved = [(P2 + 'given a*b = 9\nfind m = max a*b/(a + b)', 1.5),
          (P3 + 'given a*b*c = 1\nfind m = min a^2 + b^2 + c^2', 3),
          ('var x, y in (0, inf)\ngiven x*y = 1\nfind m = min x^2 + y^2 + 54/(x + y)', 25),
          ('var x, y in R\ngiven x - 2y = 10\nfind m = min x^2 + y^2', 20),
          ('var x, y in (0, inf)\ngiven x*y = 1\nfind m = max 1/(x + y)', 0.5)]
for body, truth in proved:
    r = run(body)
    report(r['status'] == 'ANSWERED' and r['level'] != 'TESTED' and holds(r['answer'], truth) and (r.get('check') or {}).get('status') != 'failed',
           'proved: ' + body.replace('\n', ' | '), (r['status'], r.get('level'), r.get('answer'), r.get('check'), r.get('detail')))

# never wrong: a dropped domain condition of the removed unknown, or a removal through a coefficient that may be 0,
# would give the value in brackets instead of the true one
safe = [('var x in [0, 1], y in R\ngiven x = y^3\nfind m = min (y - 3)^2', 4),           # x removed: needs 0 <= y^3 <= 1 (else 0)
        ('var x in (0, inf), y in R\ngiven x + y = 1\nfind m = min (y - 2)^2', 1),      # x = 1 - y > 0 means y < 1 (else 0), not reached
        ('var a in [0, 1], b in [0, 5]\ngiven a*b = 0\nfind m = max b', 5),             # b = 0/a would say 0
        ('var a, b in R\ngiven a*b = 1\nfind m = min a^2 + b^2', 2),                     # coefficient a may be 0 on R: not removed
        ('var x in [0, 1], y in R\ngiven y = 2\nfind m = max (x^2 - x)/(x - 1) + y', None)]    # x = 1 is not in the domain of the target: no max (cancelling x - 1 would say 3)
for body, truth in safe:
    r = run(body)
    ok = r['status'] != 'ANSWERED' or holds(r['answer'], truth) if truth is not None else r['status'] != 'ANSWERED'
    report(ok, 'never wrong: ' + body.replace('\n', ' | '), (r['status'], r.get('answer'), r.get('detail')))
r = run('var x in (0, inf), y in R\ngiven x + y = 1\nfind m = min (y - 2)^2')
report(r['status'] != 'ANSWERED', 'a least value approached at an excluded end is still refused', (r['status'], r.get('answer')))

not_reached = [P3 + 'given a*b*c = 1\nfind m = max a*b + b*c + c*a', 'var x, y in (0, inf)\ngiven x*y = 1\nfind m = min x',
               'var x, y in (0, inf)\ngiven x*y = 1\nfind m = max x + y']
for body in not_reached:
    r = run(body)
    report(r['status'] != 'ANSWERED', 'not reached, refused: ' + body.replace('\n', ' | '), (r['status'], r.get('answer')))

# random: min p a^2 + q b^2 + r c^2 with abc = k is 3 (p q r k^2)^(1/3); min sum w_i x_i^2 with sum c_i x_i = d is
# d^2 / sum(c_i^2 / w_i)
rng = random.Random(7)
bad, counts = [], {'proved': 0, 'tested': 0, 'refused': 0}
linear_proved = 0
for i in range(24):
    if i % 2 == 0:
        p, q, s, k = (rng.randint(1, 9) for _ in range(4))
        body = P3 + 'given a*b*c = %d\nfind m = min %d*a^2 + %d*b^2 + %d*c^2' % (k, p, q, s)
        truth = 3 * (p * q * s * k * k) ** (1 / 3)
    else:
        n = rng.choice([2, 3])
        w = [rng.randint(1, 6) for _ in range(n)]
        cs = [rng.choice([-1, 1]) * rng.randint(1, 5) for _ in range(n)]
        d = rng.randint(-9, 9)
        xs = 'xyz'[:n]
        body = 'var %s in R\ngiven %s = %d\nfind m = min %s' % (', '.join(xs), ' + '.join('(%d)*%s' % (c, x) for c, x in zip(cs, xs)), d,
                                                                ' + '.join('%d*%s^2' % (u, x) for u, x in zip(w, xs)))
        truth = d * d / sum(c * c / u for c, u in zip(cs, w))
    r = run(body)
    if r['status'] == 'ANSWERED':
        counts['tested' if r['level'] == 'TESTED' else 'proved'] += 1
        linear_proved += i % 2 == 1 and r['level'] != 'TESTED'
        if not holds(r['answer'], truth):
            bad.append((body, r['answer'], truth))
    else:
        counts['refused'] += 1
report(not bad, 'random constrained minima: every answer holds the true value %s' % counts, bad[:3])
# weighted products (abc = k, two unknowns left after removing c) still need the far parts of two unknowns bounded
# together, which this does not do; they must only never be wrong
report(linear_proved == 12, 'random minima under a linear equation: all 12 proved (%d)' % linear_proved)
print('%d failed' % failed)
sys.exit(1 if failed else 0)
