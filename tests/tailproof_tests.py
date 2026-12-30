"""A least or greatest value over an unbounded domain is proved, not only tested, when the search has bounded the
far parts of the domain (attain.tail_bound) and every part that could beat the best value found is shown to reach
it, else the question is refused. Such answers are BOUNDED or better; a value that is approached but never reached
is still refused, and an answered enclosure always holds the true value (checked against exact critical points)."""
import os, sys, random, re
from fractions import Fraction
from decimal import Decimal
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from quod import program
import flint

failed = 0


def run(body):
    sh, (q,) = program.parse_program('question t\n%s\nend\n' % body, 't')
    return program.run_question(q, sh)


def holds(answer, truth):
    m = re.fullmatch(r'(-?[\d.e+-]+) \(\+/- ([\d.e+-]+)\)', answer or '')
    if m:
        mid, rad = Decimal(m.group(1)), Decimal(m.group(2))
        t = Decimal(repr(float(truth)))
        return abs(t - mid) <= rad + Decimal('1e-9') * max(1, abs(t))
    try:
        return abs(float(Fraction(answer)) - float(truth)) <= 1e-12 * max(1, abs(float(truth)))
    except (ValueError, TypeError, ZeroDivisionError):
        return False


def report(ok, what, extra=''):
    global failed
    failed += not ok
    print('ok  ' if ok else 'FAIL', what, '' if ok else extra)


proved = [('var x in (0, inf)\nfind m = min x^2 + 9/x^2', 6),
          ('var x in R\nfind m = max 6x - x^2 + 4', 13),
          ('var x in R\nfind m = min exp(x) + 3exp(-x)', 2 * 3 ** 0.5),
          ('var x in R\nfind m = max x/(1 + x^2)', 0.5),
          ('var x in R\nfind m = min x^2 - 2000006x + 1000006000020', 11),
          ('var x in R\nfind m = min (x - pi)^2 + 16cos(x)', -16)]
for body, truth in proved:
    r = run(body + '\nanswer m')
    report(r['status'] == 'ANSWERED' and r['level'] != 'TESTED' and holds(r['answer'], truth),
           'proved: ' + body.replace('\n', ' | '), (r['status'], r.get('level'), r.get('answer'), r.get('detail')))

not_reached = ['var x in R\nfind m = min exp(-x^2)', 'var x in (0, inf)\nfind m = max x/(x + 1)',
               'var x in (0, inf)\nfind m = min x^2 + 4x + 7', 'var x in (0, inf)\nfind m = min ln(x)',
               'var x in R\nfind m = max x^3 - 3x + 2', 'var x in R\nfind m = min -x^2/(1 + x^2)',
               'var x in R\nfind m = min x^2 - x^4/1000']
for body in not_reached:
    r = run(body + '\nanswer m')
    report(r['status'] != 'ANSWERED', 'not reached, refused: ' + body.replace('\n', ' | '), (r['status'], r.get('answer')))

r = run('var x in (0, inf)\nfind m = sup x/(x + 1)\nanswer m')
report(r['status'] != 'ANSWERED' or holds(r['answer'], 1), 'sup x/(x + 1) is 1 when answered', (r['status'], r.get('answer')))

# random polynomials: the answer holds the least value at the exact real critical points; over (0, inf) a least value
# below every interior critical value is p(0+), which is not reached, so the question must be refused
rng = random.Random(12)
counts = {'proved': 0, 'tested': 0, 'refused': 0}
bad = []
for i in range(40):
    deg = rng.choice([4, 6])
    cs = [rng.randint(-9, 9) for _ in range(deg)] + [rng.randint(1, 5)]
    p = flint.fmpz_poly(cs)
    crit = [z.real for z, _ in p.derivative().complex_roots() if z.imag.contains(0)]
    text = ' + '.join('(%d)*x^%d' % (c, k) for k, c in enumerate(cs) if c)
    half = i % 2 == 1
    vals = [(float(p(c).mid()), c) for c in crit if not half or c > 0]
    if half:
        best = min([v for v, _ in vals], default=None)
        reached = best is not None and best < float(cs[0])
        truth = best if reached else None
    else:
        truth = min(v for v, _ in vals)
    r = run('var x in %s\nfind m = min %s\nanswer m' % ('(0, inf)' if half else 'R', text))
    if r['status'] == 'ANSWERED':
        counts['tested' if r['level'] == 'TESTED' else 'proved'] += 1
        if truth is None or not holds(r['answer'], truth):
            bad.append((text, half, r['answer'], truth))
    else:
        counts['refused'] += 1
report(not bad, 'random polynomials: every answer holds the true least value %s' % counts, bad[:3])
report(counts['proved'] >= 30, 'random polynomials: most answers are proved %s' % counts)
print('%d failed' % failed)
sys.exit(1 if failed else 0)
