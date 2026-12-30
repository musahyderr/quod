"""quod/factorsplit.py adds conditions that follow from the givens: an unknown that one polynomial equation gives
outright is put into the others, the results are factored, and a factor that contradicts some given is ruled out;
if one factor is left, it must vanish. Nothing that holds at a solution can be ruled out: a fuzz builds systems
around a random exact point and checks every added condition there. A chord of a parabola whose two ends are
unknowns on all of R then no longer runs out of time."""
import os, sys, random, time
from fractions import Fraction as F
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from quod import program, factorsplit, evaluate

failed = 0


def report(ok, what, extra=''):
    global failed
    failed += not ok
    print('ok  ' if ok else 'FAIL', what, '' if ok else extra)


def givens(text, names='c, p, q'):
    sh, (qq,) = program.parse_program('question t\nvar %s in R\n%s\nfind v = value c\nanswer v\nend\n' % (names, text), 't')
    return qq.givens


CHORD = 'given p < q\ngiven p^2 + 1 = p + c\ngiven q^2 + 1 = q + c\ngiven (q - p)^2 = 9'
new = factorsplit.implied(givens(CHORD), ['c', 'p', 'q'])
ex = evaluate.Ev({}, {}, mode='exact')
ok = (all(ex.ev(g, {'c': F(3), 'p': F(-1), 'q': F(2)}) is True for g in new)
      and any(ex.ev(g, {'c': F(0), 'p': F(5), 'q': F(8)}) is False for g in new))
report(ok, 'chord: p = q is ruled out by (q - p)^2 = 9, so p + q = 1 is added (and q - p = 3, as p < q)', new)
new = factorsplit.implied(givens('given p^2 + 1 = p + c\ngiven q^2 + 1 = q + c'), ['c', 'p', 'q'])
report(new == [], 'nothing is added when both factors may vanish (p = q is allowed)', new)
new = factorsplit.implied(givens('given sin(p) = c\ngiven sin(q) = c\ngiven p < q'), ['c', 'p', 'q'])
report(new == [], 'not polynomial: nothing added', new)

# soundness fuzz: every added condition holds at the exact point the system was built around
rnd = random.Random(20261230)
added, tried, bad = 0, 0, 0
for _ in range(400):
    a, b, d = F(rnd.choice([-3, -2, -1, 1, 2, 3])), F(rnd.randint(-6, 6)), F(rnd.randint(-6, 6))
    x1 = F(rnd.randint(-8, 8), rnd.choice([1, 2, 3]))
    x2 = x1 + F(rnd.randint(-8, 8) or 1, rnd.choice([1, 2]))
    qf = lambda x: a * x * x + b * x + d
    k = (qf(x1) - qf(x2)) / (x1 - x2)
    c = qf(x1) - k * x1
    pt = {'c': c, 'p': x1, 'q': x2}
    lines = ['given (%s)*p^2 + (%s)*p + (%s) = (%s)*p + c' % (a, b, d, k), 'given (%s)*q^2 + (%s)*q + (%s) = (%s)*q + c' % (a, b, d, k)]
    extra = rnd.choice(['(q - p)^2 = (%s)' % ((x2 - x1) ** 2), 'p %s q' % ('<' if x1 < x2 else '>'), '(q - p)^3 = (%s)' % ((x2 - x1) ** 3),
                        'p + 2q = (%s)' % (x1 + 2 * x2), 'p*q = (%s)' % (x1 * x2), 'c = (%s)' % c])
    lines.append('given ' + extra)
    if rnd.random() < 0.5:
        lines.append('given p %s q' % ('<=' if x1 <= x2 else '>='))
    rnd.shuffle(lines)
    tried += 1
    for g in factorsplit.implied(givens('\n'.join(lines)), ['c', 'p', 'q']):
        added += 1
        if ex.ev(g, dict(pt)) is not True:
            bad += 1
            print('  bad', lines, pt, g)
report(bad == 0 and added > 50, 'fuzz: %d systems, %d conditions added, none false at the solution' % (tried, added), '%d bad' % bad)


# an equation whose sides cancel to a lower degree is added in its expanded form
EQ = 'given h + k = 5\ngiven h^2 + k^2 = (h - 4)^2 + (k - 2)^2'
new = factorsplit.implied(givens(EQ, 'h, k'), ['h', 'k'])
ok = len(new) == 1 and ex.ev(new[0], {'h': F(0), 'k': F(5)}) is True and ex.ev(new[0], {'h': F(0), 'k': F(0)}) is False
report(ok, 'h^2 + k^2 = (h - 4)^2 + (k - 2)^2 is added as the linear 8h + 4k - 20 = 0 (holds at the centre (0, 5))', new)
new = factorsplit.implied(givens('given h^2 + k^2 = 9', 'h, k'), ['h', 'k'])
report(new == [], 'nothing added when expanding does not lower the degree', new)
bad = 0
for _ in range(300):
    pt = {n: F(rnd.randint(-9, 9), rnd.choice([1, 2, 3])) for n in 'hk'}
    a, b, c, d = (F(rnd.randint(-6, 6)) for _ in range(4))
    lhs = '(h - (%s))^2 + (k - (%s))^2' % (a, b)
    rhs0 = (pt['h'] - c) ** 2 + (pt['k'] - d) ** 2
    const = (pt['h'] - a) ** 2 + (pt['k'] - b) ** 2 - rhs0
    for g in factorsplit.implied(givens('given %s = (h - (%s))^2 + (k - (%s))^2 + (%s)' % (lhs, c, d, const), 'h, k'), ['h', 'k']):
        if ex.ev(g, dict(pt)) is not True:
            bad += 1
report(bad == 0, 'fuzz: 300 cancelling equations, no added condition false at the solution', '%d bad' % bad)


def run(body):
    sh, (qq,) = program.parse_program('question t\n%s\nend\n' % body, 't')
    return program.run_question(qq, sh)


t = time.time()
r = run('var h, k in R\n' + EQ + '\nfind r = value sqrt(h^2 + k^2)\nanswer r')
report(r['status'] == 'ANSWERED' and abs(float(r['answer'].split()[0]) - 5) < 1e-6, 'circle question answers 5 (centre (0, 5))', (r['status'], r.get('answer'), (r.get('detail') or '')[:60]))
r = run('var c, p, q in R\n' + CHORD + '\nfind v = value c\nanswer v')
report(r['status'] == 'ANSWERED' and abs(float(r['answer'].split()[0]) - 3) < 1e-6, 'chord question answers c = 3 (%.0f s)' % (time.time() - t), (r['status'], r.get('answer'), (r.get('detail') or '')[:60]))
print('%d failed' % failed)
sys.exit(1 if failed else 0)
