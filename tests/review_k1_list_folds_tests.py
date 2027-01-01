"""K1 replay and refusal controls for list-folds."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from k1_review_case import Cases

c = Cases("k1_list_folds")
from fractions import Fraction

c.mark('both', 34)
c.mark('fractions', Fraction(-1, 5))
c.mark('repeated', 3)
for name in ('unused', 'hole', 'override'):
    c.skip(name)
c.damage('both', 'replace result', lambda s: s.update(result=35), '35')
c.damage('repeated', 'fake entries', lambda s: s['inputs'][1].append(1))
c.transplant('both', 'L := [1,2,3,5]\nanswer prod(L)+sum(L)')
c.finish()
