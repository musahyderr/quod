"""K1 replay and refusal controls for poly-identities."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from k1_review_case import Cases

c = Cases("k1_poly_identities")
for name in ('shift', 'restricted', 'roots'):
    c.mark(name, 'false')
c.mark('exact', 'true')
c.mark('branch', 0)
for name in ('pole', 'root', 'masked', 'wrongbranch'):
    c.skip(name)
c.damage('shift', 'pretend equality', lambda s: s.update(result='TRUE'), 'true')
c.damage('roots', 'lose final point', lambda s: s['inputs'][0][1][2][0].__setitem__(2, 2))
c.transplant('restricted', 'answer identity(x+1/10^30,x,x,2,3)')
c.finish()
