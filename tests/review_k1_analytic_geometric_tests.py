"""K1 replay and refusal controls for analytic-geometric."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from k1_review_case import Cases

c = Cases("k1_analytic_geometric")
from fractions import Fraction as F
c.mark('expq', F('1.581976706869326424385'))
c.mark('logq', F('1.386294361119890618834'))
c.mark('ratio', F(1, 2))
for name in ('shift', 'pole', 'zero', 'varstart'):
    c.skip(name)
c.damage('expq', 'wrong tail', lambda s: s.update(result=[0, 0]), '0 (+/- 0)')
c.damage('ratio', 'wrong ratio', lambda s: s.update(result=[1, 1]), '1')
c.transplant('logq', 'answer series(ln(2)/3^k,k,0)')
c.finish()
