"""K1 replay and refusal controls for disjoint-rays."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from k1_review_case import Cases

c = Cases("k1_disjoint_rays")
c.mark('left', 7)
c.mark('right', 2)
c.skip('openq')
c.skip('hole')
c.damage('left', 'accept a gap point', lambda s: s.update(result=[6, 6]), '6')
c.transplant('right', 'var x in [0,4]\ngiven x<2 or x>5\nfind m = max x\nanswer m')
c.finish()
