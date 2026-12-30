"""Cases S01-S20 from an outside review of c991dec (area2 and a recurrence). Each must be answered with an error bar
that contains the true value, or refused for the stated reason. S15: a strip of width 1e-30 and height 1e18 has
area 1e-12, but was answered as about 111 BOUNDED, because area2 subdivided the outer box of rounded endpoints."""
import os, re, sys
from fractions import Fraction as F
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from quod import program

src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'review', 'area.flk'), encoding='utf-8').read()
shared, qs = program.parse_program(src, 'area')
refuse = {1: 'limseq:', 2: 'limseq:', 3: 'convergence', 4: 'division by zero', 6: 'log', 7: 'division by zero',
          9: 'ordered', 10: 'distinct coordinates', 11: 'finite real', 14: 'singular', 15: 'ordered',
          16: 'ordered', 19: 'Boolean'}
value = {3: 2, 8: F(1, 2), 12: 1, 13: 1, 14: 1, 15: F(1, 10 ** 12), 16: 0, 17: 1, 18: 1, 20: 1}


def ok(i, r):
    if r.get('refuted') or 'engine fault' in (r.get('detail') or ''):
        return False
    if r['status'] != 'ANSWERED':
        return i in refuse and refuse[i] in (r.get('detail') or '')
    if i == 5:
        return r['answer'] == '1' and r['level'] == 'EXACT'
    if r['level'] != ('TESTED' if i == 3 else 'BOUNDED'):
        return False
    m = re.fullmatch(r'(\S+) \(\+/- (\S+)\)', r['answer'] or '')
    tol = F(1, 50) if i in (17, 18) else F(1, 10 ** 8)
    return i in value and bool(m) and abs(F(m[1]) - value[i]) <= F(m[2]) <= tol


failed = 0
for i, q in enumerate(qs, 1):
    r = program.run_question(q, shared)
    good = ok(i, r)
    failed += not good
    print('ok  ' if good else 'FAIL', q.name if hasattr(q, 'name') else i, '' if good else (r['status'], r.get('answer'), r.get('level'), (r.get('detail') or '')[:80]))
print(failed, 'failed')
sys.exit(int(bool(failed)))
