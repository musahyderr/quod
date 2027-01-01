"""K1 replay and refusal controls for integral-derivative."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from k1_review_case import Cases

c = Cases("k1_integral_derivative")
from fractions import Fraction as F
for name, val in [('poly', 4), ('corner', 0), ('jump', 5), ('reversedq', -4),
                  ('gauss', F('0.73575888234288464319'))]:
    c.mark(name, val)
for name in ('boundary', 'changing', 'pole'):
    c.skip(name)
c.damage('gauss', 'omitted chain factor', lambda s: s.update(result=[0, '1/2']), '0.25 (+/- 0.25)')
c.damage('jump', 'wrong branch', lambda s: s.update(result=[1, 1]), '1')
c.transplant('corner', 'answer deriv(integral(abs(t-1),t,0,x),x,0)')
c.finish()
