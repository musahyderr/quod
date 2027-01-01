"""K1 replay and refusal controls for integral-cut."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from k1_review_case import Cases

c = Cases("k1_integral_cut")
from fractions import Fraction as F

c.mark('step', F(3, 2))
c.mark('half', F(5, 4))
c.mark('reverse', -5)
for name in ('partial', 'nested', 'nonlinear'):
    c.skip(name)
c.damage('step', 'omit second piece', lambda s: s['inputs'][0][2].pop())
c.damage('half', 'invent mass at cut', lambda s: s.update(result=[2, 2]), '2')
c.transplant('step', 's := integral(cases(x < 1/2,1,x-1),x,0,2)\nanswer s')
c.finish()
