"""K1 replay and refusal controls for positive-root."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from k1_review_case import Cases

c = Cases("k1_positive_root")
c.mark('direct', '[19, 20, 21, 22]')
c.mark('inverse', '[20, 21, 22]')
for name in ('minus', 'outside', 'negative'):
    c.skip(name)
c.damage('inverse', 'include the pole', lambda s: s.update(result=[19, 20, 21, 22]), '[19, 20, 21, 22]')
c.damage('direct', 'exclude zero', lambda s: s.update(result=[20, 21, 22]), '[20, 21, 22]')
c.transplant('inverse', 'var k in 19..22\ngiven sqrt(k-19)+pi>=0\nfind s = solutions k\nanswer s')
c.finish()
