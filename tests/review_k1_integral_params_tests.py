"""K1 replay and refusal controls for integral-params."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from k1_review_case import Cases

c = Cases("k1_integral_params")
from fractions import Fraction as F

c.mark('beta', 0)
c.mark('rational', F(1, 48))
c.mark('separate', 1)
for name in ('zero', 'hidden', 'capture', 'fake'):
    c.skip(name)
c.damage('beta', 'drop constant', lambda s: s['inputs'][0].__setitem__(1, 0))
c.damage('rational', 'wrong integral', lambda s: s.update(result=[0, 0]), '0')
c.transplant('beta', 'I(m,n) := integral(x^(m-1)*(1-x)^(n-1),x,0,1)\nanswer I(2,4)-1/12')
c.finish()
