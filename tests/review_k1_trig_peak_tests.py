"""K1 replay and refusal controls for trig-peak."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from k1_review_case import Cases

c = Cases("k1_trig_peak")
for name in ('half', 'square', 'absolute', 'edge', 'negative'):
    c.mark(name, 1)
c.skip('openedge')
c.skip('extra')
c.damage('square', 'wrong amplitude', lambda s: s.update(result=[2, 2]), '2')
c.damage('edge', 'fabricate witness', lambda s: s['inputs'][1].append(0))
c.transplant('edge', 'var x in (0,inf)\ngiven x < 2pi\nfind m = max cos(x)\nanswer m')
from quod import k1runner, k1values
try:
    cert = k1values.certificate(['peak', 'cos', 'plain', 0, 2, '()'], [1, 1])
    ok = k1runner.replay(cert['query'], cert['proof']) != 'ACCEPT'
except Exception:
    ok = False
c.check('kernel excludes both peak endpoints', ok)
c.finish()
