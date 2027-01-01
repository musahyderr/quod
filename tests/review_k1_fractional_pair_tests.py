"""K1 replay and refusal controls for fractional-pair."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from k1_review_case import Cases

c = Cases("k1_fractional_pair")
c.mark('neg', '[-2, 1/2]')
c.mark('pos', '[2, 1/3]')
c.mark('whole', '[-3, 0]')
c.skip('bad')
c.damage('neg', 'truncate toward zero', lambda s: s.update(result=[-1, '-1/2']), '[-1, -1/2]')
c.transplant('pos', 'answer [floor(7/3),frac(8/3)]')
c.finish()
