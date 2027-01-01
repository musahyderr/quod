"""K1 replay and refusal controls for named-polynomial."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from k1_review_case import Cases

c = Cases("k1_named_polynomial")
c.mark('both', -6)
c.mark('right', 5)
for name in ('impossible', 'unused', 'singular'):
    c.skip(name)
c.damage('both', 'drop equation', lambda s: s['inputs'][0][-1].pop())
c.damage('right', 'wrong constant', lambda s: (s.update(result=[4, 4]), s['inputs'][1].__setitem__(0, 4)), '4')
c.transplant('both', 'var t in [0,1]\ns := t^2 - 5t\ngiven s = -6\nfind v = value s\nanswer v')
c.finish()
