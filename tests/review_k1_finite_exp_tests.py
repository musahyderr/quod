"""K1 replay and refusal controls for finite-exp."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from k1_review_case import Cases

c = Cases("k1_finite_exp")
from fractions import Fraction as F
c.mark('single', F('1.284025416687741484'))
c.mark('nested', F('6.06162829459981062062743399888'))
c.skip('holes')
c.skip('rangeq')
c.damage('single', 'false interval', lambda s: s.update(result=[1, 1]), '1 (+/- 0)')
c.damage('nested', 'substitute leaf', lambda s: s['inputs'][1].__setitem__(0, 1))
c.transplant('nested', 'answer sum(exp(t+s) for t in [1/3,1] for s in [t,0] if s<1/3)')
c.finish()
