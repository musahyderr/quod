"""K1 replay and refusal controls for fractional-sup."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from k1_review_case import Cases

c = Cases("k1_fractional_sup")
from fractions import Fraction as F
for name, val in [('fr', 1), ('sub', 1), ('neg', 1), ('short', F(3, 4))]:
    c.mark(name, val)
c.skip('maximum')
c.skip('filtered')
c.damage('fr', 'endpoint value instead of limit', lambda s: s.update(result=[0, 0]), '0')
c.transplant('fr', 'var x in [0,1/2]\nfind m = sup frac(x)\nanswer m')
c.finish()
