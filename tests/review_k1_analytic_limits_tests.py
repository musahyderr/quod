"""K1 replay and refusal controls for analytic-limits."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from k1_review_case import Cases

c = Cases("k1_analytic_limits")
from fractions import Fraction as F
c.mark('ray', F('0.36787944117144232159'))
c.mark('decay', 0)
c.mark('angle', F('1.57079632679489661923'))
for name in ('finite', 'extra', 'notmax'):
    c.skip(name)
c.damage('ray', 'wrong rate', lambda s: s.update(result=[1, 1]), '1')
c.damage('angle', 'bad limit', lambda s: s.update(result=[3, 3]), '3')
c.transplant('ray', 'var x in [0,inf)\nfind m = max x*exp(-2x)\nanswer m')
c.finish()
