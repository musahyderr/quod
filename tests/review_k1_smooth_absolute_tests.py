"""K1 replay and refusal controls for smooth-absolute."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from k1_review_case import Cases

c = Cases("k1_smooth_absolute")
c.mark('rightq', 4)
c.mark('leftq', -2)
c.skip('corner')
c.skip('touch')
c.damage('leftq', 'wrong side', lambda s: s.update(result=[2, 2]), '2')
c.transplant('rightq', 'answer integral(deriv(abs(t),t,x),x,-1,5)')
c.finish()
