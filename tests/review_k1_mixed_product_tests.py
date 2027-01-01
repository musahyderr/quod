"""K1 replay and refusal controls for mixed-product."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from k1_review_case import Cases

c = Cases("k1_mixed_product")
c.mark('peak', 3)
c.mark('neg', 0)
c.skip('extra')
c.skip('curve')
c.damage('peak', 'miss the larger endpoint', lambda s: s.update(result=[1, 1]), '1')
c.transplant('peak', 'var n in 1..4\nvar x in (0,1]\nfind m = max n*x\nanswer m')
c.finish()
