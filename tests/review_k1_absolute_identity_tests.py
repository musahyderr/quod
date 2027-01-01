"""K1 replay and refusal controls for absolute-identity."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from k1_review_case import Cases

c = Cases("k1_absolute_identity")
c.mark('ray', 0)
c.mark('opposite', 'false')
c.mark('same', 'true')
c.skip('interval')
c.skip('higher')
c.damage('opposite', 'compare one side only', lambda s: s.update(result='TRUE'), 'true')
c.transplant('ray', 'answer cases(identity(abs(x-4)=3-x,x),1,0)')
c.finish()
