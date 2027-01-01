"""K1 replay and refusal controls for area-equation."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from k1_review_case import Cases

c = Cases("k1_area_equation")
c.mark('tri', 4)
c.mark('narrow', 2)
c.skip('clip')
c.skip('signed')
c.damage('tri', 'forget triangle factor', lambda s: s.update(result=[2, 2]), '2')
c.transplant('tri', 'var c in [0,10]\ngiven area2(y <= c*x,x,0,2,y,0,20)=2\nfind v = value c\nanswer v')
c.finish()
