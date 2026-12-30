"""X01 (audit 81321db, critical): an inexact constant inside an exponent was dropped, so exp(-k*ln(1/2)) = 2^k was summed
as exp(-k). Every case must either be refused or enclose the true value."""
import math
import sys
sys.path.insert(0, '.')
from quod import program

FAILED = []


def run(expr):
    sh, qs = program.parse_program('question 1\nanswer %s\nend\n' % expr, 't')
    return program.run_question(qs[0], sh)


def expect(name, ok, got):
    print('%s %s' % ('PASS' if ok else 'FAIL', name), '' if ok else got)
    if not ok:
        FAILED.append(name)


def encloses(r, v):
    if True:
        txt = str(r.get('answer'))
        mid, _, rad = txt.partition('(+/-')
        lo = hi = float(mid)
        if rad:
            lo, hi = lo - float(rad.strip(' )')), hi + float(rad.strip(' )'))
    return lo <= v <= hi


for expr, true in (('series(exp(-k*ln(1/2)),k,0,1/10^8)', None),  # 2^k: diverges
                   ('series(exp(k*ln(2)),k,0,1/10^8)', None),  # 2^k: diverges
                   ('series(exp(-k*ln(2)),k,0,1/10^8)', 2.0),  # (1/2)^k
                   ('series(exp(-k*ln(3)),k,0,1/10^8)', 1.5)):  # (1/3)^k
    r = run(expr)
    if true is None:
        expect('%s refused (diverges)' % expr, r.get('status') != 'ANSWERED', r.get('answer'))
    else:
        expect('%s refused or encloses %s' % (expr, true), r.get('status') != 'ANSWERED' or encloses(r, true), r.get('answer'))
# controls that must keep working
for expr, true in (('series(exp(-k),k,0,1/10^8)', 1 / (1 - math.exp(-1))), ('series((1/2)^k,k,0)', 2.0)):
    r = run(expr)
    expect('%s still answers %.6f' % (expr, true), r.get('status') == 'ANSWERED' and encloses(r, true), r.get('answer'))
print('%d failed: %s' % (len(FAILED), ', '.join(FAILED)))
sys.exit(1 if FAILED else 0)
