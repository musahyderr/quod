"""K1 replay and refusal controls for root-order."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from k1_review_case import Cases

c = Cases("k1_root_order")
for name, value in [('peak', 1), ('yes', 'true'), ('eq', 'false'), ('bits', '[false, true, false]'),
                    ('sortedq', 'true'), ('order', 'false')]:
    c.mark(name, value)
c.skip('missing')
c.skip('guard')
c.damage('peak', 'a root below the largest', lambda s: s.update(result=[-2, -2]), '-2')
c.damage('bits', 'wrong position', lambda s: s.update(result=['TRUE', 'FALSE', 'FALSE']), '[true, false, false]')
c.damage('eq', 'smaller root', lambda s: s.update(result='TRUE'), 'true')
c.transplant('yes', 'answer any(8=k for k in realroots(k^2-10k+9,k))')
c.finish()
