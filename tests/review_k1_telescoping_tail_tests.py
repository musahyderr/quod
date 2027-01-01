"""K1 replay and refusal controls for telescoping-tail."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from k1_review_case import Cases

c = Cases("k1_telescoping_tail")
from fractions import Fraction as F
c.mark('unit', 1)
c.mark('step', F(5, 12))
c.skip('pole')
c.skip('other')
c.damage('step', 'drop the second surviving term', lambda s: s.update(result=['1/4', '1/4']), '1/4')
c.transplant('unit', 'a := 3\nanswer series(1/(k*(k+a)),k,a)')
c.finish()
