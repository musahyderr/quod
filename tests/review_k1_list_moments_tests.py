"""K1 replay and refusal controls for list-moments."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from k1_review_case import Cases

c = Cases("k1_list_moments")
from fractions import Fraction as F
c.mark('pop', F(5, 4))
c.mark('weighted', 2)
c.mark('singleton', 0)
c.skip('empty')
c.skip('bad')
c.damage('pop', 'sample divisor', lambda s: s.update(result='5/3'), '5/3')
c.transplant('weighted', 'answer variance([-1,2,3])')
c.finish()
