"""K1 replay and refusal controls for split-extrema."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from k1_review_case import Cases

c = Cases("k1_split_extrema")
from fractions import Fraction as F
for name, val in [('stepq', F(1, 2)), ('isolated', 4), ('signq', -1), ('interior', 4)]:
    c.mark(name, val)
c.skip('limit')
c.skip('pole')
c.damage('isolated', 'open branch cannot attain', lambda s: s['inputs'][1].__setitem__(0, 0))
c.damage('signq', 'drop the singleton', lambda s: s['inputs'][1][1].pop(0))
c.damage('stepq', 'suboptimal value', lambda s: s.update(result=[0, 0]), '0')
c.transplant('stepq', 'var x in [0,2]\nfind m = max cases(x<1/2,x,0)\nanswer m')
c.finish()
