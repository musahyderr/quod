"""K1 replay and refusal controls for abs-extrema."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from k1_review_case import Cases

c = Cases("k1_abs_extrema")
for name, value in [('median', 3), ('peak', 3), ('left', 4), ('flat', 2)]:
    c.mark(name, value)
c.skip('extra')
c.skip('opened')
c.damage('median', 'wrong minimum', lambda s: s.update(result=[2, 2]), '2')
c.damage('peak', 'invented knot', lambda s: s['inputs'][1].append(0))
c.transplant('peak', 'var x in [-2,0]\nfind y = max 3-abs(2x-1)\nanswer y')
from quod import k1values, k1runner
for mode, sign in [('max', 1), ('min', -1)]:
    try:
        cert = k1values.certificate(['abs_ext', mode, [], 0, [[sign, 1, 0]]], [0, 0])
        invalid = k1runner.replay(cert['query'], cert['proof']) != 'ACCEPT'
    except Exception:
        invalid = False
    c.check(mode + ' unbounded tail', invalid)
c.finish()
