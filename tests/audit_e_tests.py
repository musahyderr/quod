"""High findings E01, E02, E03, E05, E06, E10 of the audit at 81321db: each answer must be refused or correct."""
import sys
from decimal import Decimal, getcontext
sys.path.insert(0, '.')
from quod import program

getcontext().prec = 50
FAILED = []
SQRT2 = Decimal(2).sqrt()


def run(body):
    sh, qs = program.parse_program('question 1\n%s\nend\n' % body, 't')
    return program.run_question(qs[0], sh)


def expect(name, ok, got):
    print('%s %s' % ('PASS' if ok else 'FAIL', name), '' if ok else got)
    if not ok:
        FAILED.append(name)


def refused(r):
    return r.get('status') != 'ANSWERED'


def contains(r, v):
    mid, _, rad = str(r.get('answer')).partition('(+/-')
    mid, rad = Decimal(mid.strip()), Decimal(rad.strip(' )') or 0)
    return mid - rad <= v <= mid + rad


# E01: sqrt of a tiny negative number is imaginary, its imaginary part 1e-10
r = run('answer im(sqrt(pi-pi-1/10^20)) = 0')
expect('E01 im(sqrt(-1e-20)) = 0 is not answered true', refused(r) or r.get('answer') == 'false', (r.get('status'), r.get('answer')))
r = run('answer im(sqrt(pi-pi-1/10^20))')
expect('E01 im(sqrt(-1e-20)) refused or encloses 1e-10', refused(r) or contains(r, Decimal('1e-10')), r.get('answer'))
# E02: ln of zero or of a negative number has no value, so no comparison with it holds
for body in ('answer ln(pi-pi)<0', 'answer ln(pi-pi-1/10^20)<0'):
    r = run(body)
    expect('E02 %s refused' % body[7:], refused(r), (r.get('status'), r.get('answer')))
# E03: a user's own definition wins over the built-in sign rule
for f in ('exp', 'cosh'):
    r = run('%s(x) := x - x\nanswer %s(pi) > 0' % (f, f))
    expect('E03 redefined %s: 0 > 0 is not true' % f, refused(r) or r.get('answer') == 'false', (r.get('status'), r.get('answer')))
# E05: incompatible shapes are refused
for body in ('answer [[1,2],[3,4]]*[5]', 'answer linsolve([[1,0],[0,1]],[3])'):
    r = run(body)
    expect('E05 %s refused' % body[7:], refused(r), (r.get('status'), r.get('answer')))
# E06: unmatched values and weights are refused
for body in ('answer wmean([2],[1,1])', 'answer wvariance([2],[1,1])'):
    r = run(body)
    expect('E06 %s refused' % body[7:], refused(r), (r.get('status'), r.get('answer')))
# E10: printed error bars contain the true value
r = run('answer sqrt(2)')
expect('E10 printed sqrt(2) encloses sqrt(2)', contains(r, SQRT2), r.get('answer'))
# E11: a fractional range end is refused inside an optimisation too, never shortened to whole numbers
for rng in ('1..1.5', '0.5..1'):
    r = run('var x, y in [0.5, 2]\nfind m = min sum(k*(x/y+y/x) for k in %s)\nanswer m' % rng)
    expect('E11 min over sum with range %s refused' % rng, refused(r), (r.get('status'), r.get('answer')))
r = run('var x, y in [0.5, 2]\nfind m = min sum(k*(x/y+y/x) for k in 1..2)\nanswer m')
expect('E11 control: range 1..2 gives 6', r.get('status') == 'ANSWERED' and contains(r, Decimal(6)) if r.get('answer') and '(' in str(r.get('answer')) else r.get('answer') in ('6', '6.0'), r.get('answer'))
# E02, numeric case: a plain number whose argument may lie outside a domain is never given a proof level
for body in ('answer sqrt(pi-pi-1/10^30)', 'answer ln(pi-pi+1/10^30) + 1'):
    r = run(body)
    expect('E02 %s is refused or TESTED' % body, refused(r) or r.get('level') == 'TESTED', (r.get('status'), r.get('answer'), r.get('level')))
r = run('answer sqrt(2-1)')
expect('E02 control sqrt(2-1) = 1 exact', r.get('answer') == '1' and r.get('level') != 'TESTED', (r.get('answer'), r.get('level')))
r = run('answer sqrt(pi)')
expect('E02 control sqrt(pi) keeps its bound', r.get('level') == 'BOUNDED', r.get('level'))
# controls
for body, want in (('answer sqrt(4)', '2'), ('answer ln(1) < 1', 'true'), ('answer [[1,2],[3,4]]*[5,6]', '[17, 39]'),
                   ('answer wmean([2,4],[1,1])', '3')):
    r = run(body)
    expect('control %s = %s' % (body[7:], want), r.get('answer') == want, r.get('answer'))
print('%d failed: %s' % (len(FAILED), ', '.join(FAILED)))
sys.exit(1 if FAILED else 0)
