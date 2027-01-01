"""K1 replay and refusal controls for waves."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from k1_review_case import Cases

c = Cases("k1_waves")
from fractions import Fraction as F

c.mark('combine', 5)
c.mark('scaled', -1)
c.mark('shift', F(14142135623731, 10**13))
for name in ('mixed', 'constant', 'clipped', 'partial'):
    c.skip(name)
c.damage('scaled', 'lose sign', lambda s: s.update(result=[1, 1]), '1')
c.damage('combine', 'change amplitude', lambda s: s['inputs'][0].__setitem__(3, 6))
c.transplant('combine', 'var x in [0,1]\nfind m = max 3*sin(x)+4*cos(x)\nanswer m')
# Even if another rule later handles two frequencies, a single
# phase may never stand for both. Check this translator directly.
from quod import k1bind, k1disk, program
source = 'question double\nvar x in R\nfind m = max sin(x)+sin(2*x)\nanswer m\nend'
shared, (q,) = program.parse_program(source, 'waves.flk')
try:
    k1disk.wave(q, shared)
except AttributeError:
    c.check('single-phase rule exists', False)
except k1bind.Unsupported:
    c.check('mixed phases refused by the single-phase rule', True)
else:
    c.check('mixed phases refused by the single-phase rule', False)
c.finish()
