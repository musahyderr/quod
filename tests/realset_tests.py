"""`find s = set x`: the exact solution set of conditions in one real unknown, built from rational functions, abs,
and, or, not. Every endpoint is an exact real algebraic number (isolated by Sturm sequences); a point where a
condition has no value (a zero denominator) is not in the set. Anything else is refused, never approximated.
(Translator tests T1 and T2: the solution set of an inequality had to be stated by hand as [min x, max x].)"""
import os, re, sys, random
from fractions import Fraction
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from quod import program

failed = 0


def run(body, dom='R'):
    sh, (q,) = program.parse_program('question t\nvar x in %s\n%s\nfind s = set x\nanswer s\nend\n' % (dom, body), 't')
    return program.run_question(q, sh)


def report(ok, what, extra=''):
    global failed
    failed += not ok
    print('ok  ' if ok else 'FAIL', what, '' if ok else extra)


exact = [('given abs(3x - 7) <= 5', 'R', '2/3 <= x <= 4'),
         ('given (x + 3)/(x - 2) >= 2', 'R', '2 < x <= 7'),
         ('given x^2 - 4x < 2*abs(x) + 7', 'R', '1 - 2*sqrt(2) < x < 7'),
         ('given abs(2x - 3) + abs(2x + 5) < 8', 'R', 'no real x'),
         ('given x^2 - 2x - 3 > 0', 'R', 'x < -1 or x > 3'),
         ('given x^2 >= 0', 'R', 'every real x'),
         ('given (x^2 - 5x + 6)/(x - 2) = 2x - 5', 'R', 'no real x'),
         ('given (x^2 - 4)/(x - 2) <= 4', 'R', 'x < 2'),
         ('given (x - 1)^2*(x - 5) <= 0', '[0, 10]', '0 <= x <= 5'),
         ('given x^2 = 2', 'R', 'x = -sqrt(2) or x = sqrt(2)'),
         ('given 1/x > 1/2', 'R', '0 < x < 2'),
         ('given x > 0 and not (x >= 1 and x <= 2)', 'R', '0 < x < 1 or x > 2'),
         ('given x^2 <= 9', '(0, 4]', '0 < x <= 3'),
         ('given x != 3\ngiven (x - 3)*(x + 1) <= 0', 'R', '-1 <= x < 3'),
         ('given x^2 + x - 1 >= 0', 'R', 'x <= (-1 - sqrt(5))/2 or x >= (-1 + sqrt(5))/2'),
         ('given x*x^-1 = 1', 'R', 'x < 0 or x > 0')]
for body, dom, want in exact:
    r = run(body, dom)
    report(r['status'] == 'ANSWERED' and r['answer'] == want and r['level'] == 'EXACT' and r.get('confirmed') == 'independent',
           '%s (x in %s) -> %s' % (body.replace('\n', '; '), dom, want), (r['status'], r['answer'], r['level'], r.get('detail'), r.get('confirmed'), r.get('final')))

r = run('given x^3 - 2 < 0')
report(r['status'] == 'ANSWERED' and r['answer'].startswith('x < 1.25992104989') and r['level'] == 'EXACT' and r.get('confirmed') == 'independent',
       'cubic endpoint shown as a proved enclosure', (r['status'], r['answer'], r['level']))

# T11 (review of c991dec): every printed "m (+/- r)" must enclose its root; f changes sign across [m-r, m+r]
def encloses(answer, f):
    hits = re.findall(r'([-0-9.e+]+) \(\+/- ([0-9.e+-]+)\)', answer)
    return bool(hits) and all(f(Fraction(m) - Fraction(r)) * f(Fraction(m) + Fraction(r)) < 0 for m, r in hits)
for body, f in [('given x^3 = 2', lambda t: t ** 3 - 2), ('given x^3 - 2 < 0', lambda t: t ** 3 - 2),
                ('given x^3 = 3', lambda t: t ** 3 - 3), ('given x^5 - x - 1 = 0', lambda t: t ** 5 - t - 1),
                ('given x^3 = 1/7', lambda t: t ** 3 - Fraction(1, 7)), ('given x^3 = 2*10^9', lambda t: t ** 3 - 2 * 10 ** 9)]:
    r = run(body)
    report(r['status'] == 'ANSWERED' and encloses(r['answer'], f), 'printed interval encloses the root: ' + body,
           (r['status'], r['answer'], r['level']))

# the independent re-check (quod/setcheck.py, SymPy) catches a wrong set: here the engine is made to drop an end
from quod import realset
real_solve = realset.solve
def shifted(solver, name, mk):
    got = real_solve(solver, name, mk)
    lo, lc, hi, hc = got.pieces[0]
    got.pieces[0] = (lo, not lc, hi, hc)
    return got
realset.solve = shifted
r = run('given abs(3x - 7) <= 5')
realset.solve = real_solve
report(r.get('confirmed') != 'independent' and (r['status'] != 'ANSWERED' or r['level'] == 'TESTED'),
       'a wrong set (2/3 < x <= 4) is caught by the re-check', (r['status'], r['answer'], r['level'], r.get('confirmed'), r.get('final')))

# outside the supported forms: refused, never approximated
for body in ['given sin(x) > 0', 'given sqrt(x) < 2', 'given 2^x < 3', 'given x^(1/2) < 2']:
    r = run(body)
    report(r['status'] != 'ANSWERED', 'refused: ' + body, (r['status'], r['answer']))
sh, (q,) = program.parse_program('question t\nvar x, y in R\ngiven x < y\nfind s = set x\nanswer s\nend\n', 't')
r = program.run_question(q, sh)
report(r['status'] != 'ANSWERED', 'refused: two unknowns', (r['status'], r['answer']))
r = run('given abs(abs(x) - 1) < 1/2')
report(r['status'] != 'ANSWERED' or r['answer'] == '-3/2 < x < -1/2 or 1/2 < x < 3/2', 'nested abs: right or refused',
       (r['status'], r['answer']))

# random rational inequalities: membership at random rational points against the exact evaluator
random.seed(13)
from quod.evaluate import Ev
bad = done = 0
for k in range(40):
    def poly():
        return ' + '.join('(%d)*x^%d' % (random.randint(-5, 5), j) for j in range(random.randint(1, 3) + 1))
    op = random.choice(['<', '<=', '>', '>=', '!='])
    lhs = poly() if random.random() < 0.5 else '(%s)/(%s)' % (poly(), poly())
    if random.random() < 0.4:
        lhs = 'abs(%s) - %d' % (poly(), random.randint(0, 6))
    body = 'given %s %s 0' % (lhs, op)
    sh, (q,) = program.parse_program('question t\nvar x in R\n%s\nfind s = set x\nanswer s\nend\n' % body, 't')
    r = program.run_question(q, sh)
    if r['status'] != 'ANSWERED':
        continue
    done += 1
    from quod import realset
    S = realset.last
    for _ in range(60):
        t = Fraction(random.randint(-4000, 4000), random.randint(1, 400))
        try:
            truth = program.parse_program('question u\nanswer %s\nend\n' % body[6:].replace('x', '(%s)' % t), 'u')
            sh2, (q2,) = truth
            r2 = program.run_question(q2, sh2)
            want = {'true': True, 'false': False}.get(r2['answer'])
            if r2['status'] != 'ANSWERED':
                want = False  # no value there (a zero denominator): not in the set
        except Exception:
            continue
        if want is not None and S.contains(t) != want:
            bad += 1
            print('   mismatch', body, t, S, want)
report(bad == 0 and done >= 30, 'random: %d sets answered, membership agrees at random points' % done, 'bad=%d' % bad)
print('%d failed' % failed)
sys.exit(1 if failed else 0)
