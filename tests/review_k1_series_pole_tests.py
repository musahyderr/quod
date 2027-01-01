"""K1 replay and refusal controls for series-pole."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from k1_review_case import Cases

c = Cases("k1_series_pole")
from fractions import Fraction as F
for name in ('before', 'fixed', 'prior'):
    c.mark(name, F(1, 4))
for name in ('later', 'start', 'different'):
    c.skip(name)
c.damage('before', 'wrong initial exponent', lambda s: s.update(result=['1/2', '1/2']), '1/2')
c.transplant('before', 'answer series((k-3)/(k-3)/2^k,k,3)')
c.finish()
