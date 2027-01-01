"""K1 replay and refusal controls for two-harmonics."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from k1_review_case import Cases

c = Cases("k1_two_harmonics")
from fractions import Fraction as F
for name in ('whole', 'half'):
    c.mark(name, F('1.760172593046086'))
c.skip('clip')
c.skip('phase')
c.damage('whole', 'loose global bound as exact', lambda s: s.update(result=[2, 2]), '2')
c.damage('half', 'wrong sign', lambda s: s.update(result=[-2, -1]), '-1.5 (+/- 0.5)')
c.transplant('whole', 'var x in R\nfind m = max sin(x)+sin(3x)\nanswer m')
c.finish()
