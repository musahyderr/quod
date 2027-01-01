"""K1 replay and refusal controls for sine-integral."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from k1_review_case import Cases

c = Cases("k1_sine_integral")
c.mark('half', 2)
c.mark('back', -2)
c.mark('rate', 1)
c.skip('partial')
c.skip('shift')
c.damage('back', 'reversal ignored', lambda s: s.update(result=[2, 2]), '2 (+/- 0)')
c.transplant('rate', 'answer integral(sin(2x),x,0,pi)')
c.finish()
