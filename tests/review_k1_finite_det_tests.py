"""K1 replay and refusal controls for finite-det."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from k1_review_case import Cases

c = Cases("k1_finite_det")
from fractions import Fraction

c.mark('binary', Fraction(3, 8))
c.mark('order', -8)
c.mark('signs', 2)
c.skip('large')
c.skip('shadow')
c.damage('order', 'transpose one row', lambda s: s.update(result=8), '8')
c.damage('binary', 'supply matrices', lambda s: s['inputs'][1].append(1))
c.transplant('signs', 'answer count(k for k in -2..2 if det([[0,1],[k,0]]) < 0)')
c.finish()
