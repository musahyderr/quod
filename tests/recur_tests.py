"""Limits of sequences defined by a first-order recursion u(n) = (a u(n-1) + b)/(c u(n-1) + d).
An answer must agree with brute force; a step that divides by zero, or a recursion outside this form, is refused."""
import os, sys
from fractions import Fraction as F
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from quod import program


def run(body):
    sh, (q,) = program.parse_program('question t\n%s\nend\n' % body, 't')
    return program.run_question(q, sh)


def brute(u0, a, b, c, d, scale, target, n=400):
    u = F(u0)
    for _ in range(n):
        u = (a * u + b) / (c * u + d)
    return float(F(scale) ** n * (u - target))


failed = 0


def expect(name, row, value=None):
    global failed
    if value is None:
        ok = row['status'] != 'ANSWERED'
    else:
        ok = row['status'] == 'ANSWERED' and abs(float(row['value'].split(' ')[0].replace('(', '')) - value) < 1e-9 * max(1, abs(value))
    failed += not ok
    print('ok  ' if ok else 'FAIL', name, '' if ok else (row['status'], row.get('value'), row.get('detail'), value))


# u(n+1) = (4u + 2)/(u + 3): fixed points 2 and -1, eigenvalues 5 and 2
mob = 'u(n) := cases(n = 0, %s, (4u(n - 1) + 2)/(u(n - 1) + 3))'
expect('Moebius limit', run(mob % '1' + '\nanswer limseq(u(n), n)'), 2.0)
expect('Moebius rate', run(mob % '1' + '\nanswer limseq((5/2)^n*(u(n) - 2), n)'), brute(1, 4, 2, 1, 3, F(5, 2), 2))
expect('Moebius rate from 7', run(mob % '7' + '\nanswer limseq((5/2)^n*(u(n) - 2), n)'), brute(7, 4, 2, 1, 3, F(5, 2), 2))
# affine: u(n) = u(n-1)/2 + 1 tends to 2, and 2^n (u - 2) to -2 from u0 = 0
aff = 'u(n) := cases(n = 0, 0, u(n - 1)/2 + 1)'
expect('affine limit', run(aff + '\nanswer limseq(u(n), n)'), 2.0)
expect('affine rate', run(aff + '\nanswer limseq(2^n*(u(n) - 2), n)'), brute(0, F(1, 2), 1, 0, 1, 2, 2))
# a step divides by zero: u0 = -3 at once, u0 = -11/7 one step later
expect('pole at the first step is refused', run(mob % '-3' + '\nanswer limseq(u(n), n)'))
expect('pole at the second step is refused', run(mob % '-11/7' + '\nanswer limseq(u(n), n)'))
# outside the method: a negative eigenvalue, a square, irrational eigenvalues
expect('negative eigenvalue is refused', run('u(n) := cases(n = 0, 1, (u(n - 1) + 2)/(u(n - 1)))\nanswer limseq(u(n), n)'))
expect('nonlinear recursion is refused', run('u(n) := cases(n = 0, 1/2, u(n - 1)^2)\nanswer limseq(2^n*u(n), n)'))
expect('irrational eigenvalues are refused', run('u(n) := cases(n = 0, 1, (u(n - 1) + 1)/u(n - 1))\nanswer limseq(u(n), n)'))
r = run('a(n) := cases(n = 1, sqrt(2), sqrt(2 + a(n - 1)))\nanswer limseq(a(n), n)')
ok = r['status'] == 'INCONCLUSIVE'
failed += not ok
print('ok  ' if ok else 'FAIL', 'an irrational start is refused, not an error', '' if ok else (r['status'], r.get('detail')))
print('%d failed' % failed)
sys.exit(1 if failed else 0)
