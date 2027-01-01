"""K1 replay and refusal controls for cube."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from k1_review_case import Cases

c = Cases("k1_cube")
from fractions import Fraction as F
for name, value in [('neg', -2), ('paired', '[-2, 3]'), ('positive', F(1, 12)), ('rootzero', 0)]:
    c.mark(name, value)
c.skip('zero')
c.skip('other')
c.damage('neg', 'lost real sign', lambda s: s.update(result=[2, 2]), '2')
c.damage('positive', 'missing factor three', lambda s: s.update(result=['1/4', '1/4']), '1/4')
c.transplant('positive', 'answer deriv(cbrt(x),x,1)')
from quod import k1runner, k1values
for x, value, accepted in [(-8, '1/12', True), (-8, '-1/12', False), (0, 0, False)]:
    try:
        cert = k1values.certificate(['cube', 'deriv', x], [value, value])
        ok = (k1runner.replay(cert['query'], cert['proof']) == 'ACCEPT') == accepted
    except Exception:
        ok = False
    c.check('direct derivative ' + str((x, value)), ok)
c.finish()
