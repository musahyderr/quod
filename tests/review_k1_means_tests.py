"""K1 replay and refusal controls for means."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from k1_review_case import Cases

c = Cases("k1_means")
for name, val in [('sumq', 2), ('product', 8), ('limit', 25)]:
    c.mark(name, val)
c.skip('strict')
c.skip('squares')
c.skip('extra')
c.damage('sumq', 'wrong minimum', lambda s: s.update(result=[4, 4]), '4')
c.damage('limit', 'replace supremum', lambda s: s.update(result=[24, 24]), '24')
c.transplant('sumq', 'var x,y in (0,inf)\ngiven x*y=4\nfind m = min x+y\nanswer m')
from quod import k1values, k1runner
for mode, op, lo, hi in [('max', '<', 0, 6), ('sup', '<', 3, 6), ('max', '=', 0, 2)]:
    try:
        query = ['means', mode, op, 6, [[lo, hi], [lo, hi]]]
        cert = k1values.certificate(query, [9, 9])
        ok = k1runner.replay(cert['query'], cert['proof']) != 'ACCEPT'
    except Exception:
        ok = False
    c.check('unattainable or clipped ' + str((mode, lo, hi)), ok)
c.finish()
