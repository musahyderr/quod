"""K1 replay and refusal controls for disk."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from k1_review_case import Cases

c = Cases("k1_disk")
from fractions import Fraction as F

c.mark('circle', 5)
c.mark('closed', -5)
c.mark('openball', F(14142135623731, 10**13))
for name in ('clipped', 'shift', 'extra', 'wrong'):
    c.skip(name)
c.damage('circle', 'wrong sign', lambda s: s.update(result=[-5, -5]), '-5')
c.damage('closed', 'wrong endpoint', lambda s: s.update(result=[-4, -4]), '-4')
c.damage('openball', 'sup as max', lambda s: s['inputs'][0].__setitem__(1, 'max'))
c.transplant('circle', 'var x,y in R\ngiven x^2+y^2=1\nfind m = max 4*x+4*y\nanswer m')
from quod import k1values, k1runner
try:
    cert = k1values.certificate(['disk', 'max', '<', 3, 4], [5, 5])
    ok = k1runner.replay(cert['query'], cert['proof']) == 'REJECT'
except Exception:
    ok = False
c.check('kernel rejects unattained open maximum', ok)
c.finish()
