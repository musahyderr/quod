"""K1 replay and refusal controls for contact."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from k1_review_case import Cases

c = Cases("k1_contact")
c.mark('bump', 1)
for name in ('valley', 'root', 'logq', 'absq'):
    c.mark(name, 0)
for name in ('far', 'hole', 'openq', 'lone'):
    c.skip(name)
c.damage('bump', 'wrong height', lambda s: s.update(result=[0, 0]), '0')
c.damage('absq', 'nonzero proxy', lambda s: s['inputs'][1].__setitem__(0, 1))
c.transplant('valley', 'var x in R\nfind m = min (x^2+1)*exp(-x^2)\nanswer m')
c.finish()
