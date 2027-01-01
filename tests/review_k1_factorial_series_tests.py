"""K1 replay and refusal controls for factorial-series."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from k1_review_case import Cases

c = Cases("k1_factorial_series")
from fractions import Fraction as F
c.mark('e1', F('2.71828182845904523536'))
c.mark('e2', F('7.38905609893065022723'))
c.skip('shift')
c.skip('wrong')
c.damage('e1', 'false series result', lambda s: s.update(result=[2, 2]), '2 (+/- 0)')
c.transplant('e1', 'answer series(1/fact(k+1),k,0)')
c.finish()
