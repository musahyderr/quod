"""K1 replay and refusal controls for poly-integral."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from k1_review_case import Cases

c = Cases("k1_poly_integral")
from fractions import Fraction as F

c.mark('unit', F(4, 3))
c.mark('reverse', F(-15, 2))
c.mark('fraction', F(1, 18))
c.mark('constant', 9)
c.mark('total', -1)
for name in ('pole', 'variable', 'transcend', 'infinite', 'collision'):
    c.skip(name)
c.damage('unit', 'coordinated forged value', lambda s: s.update(result=[1, 1]), '1')
c.damage('unit', 'error bar misses by a trillionth', lambda s: s.update(result=[0, '1333333333333/1000000000000']),
         '0.6666666666665 (+/- 0.6666666666665)')
c.damage('total', 'omit a block', lambda s: s['inputs'][0][2].pop())
c.damage('reverse', 'smuggle proposal', lambda s: s['inputs'][1].append(0))
c.transplant('fraction', 'answer integral(t/3,t,0,2/3)')
c.finish()
