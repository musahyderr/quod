"""K1 replay and refusal controls for double-angle."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from k1_review_case import Cases

c = Cases("k1_double_angle")
from fractions import Fraction as F
c.mark('cross', F(1, 2))
c.mark('opposite', F(-1, 2))
c.skip('constraint')
c.skip('trace')
c.damage('cross', 'missing factor two', lambda s: s.update(result=[1, 1]), '1')
c.transplant('cross', 'var x,y in R\ngiven x^2+y^2=1\nfind m = max 2x*y\nanswer m')
c.finish()
