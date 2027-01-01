"""K1 replay and refusal controls for vectors."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from k1_review_case import Cases

c = Cases("k1_vectors")
c.mark('counts', '[2, 0, 1]')
c.mark('pairs', c.rows['pairs']['answer'])
c.mark('mixed', c.rows['mixed']['answer'])
from quod.k1scalar import printed
for name, values in [('pairs', [2, 2]), ('mixed', [2, -2, 2, 3])]:
    parts = c.rows[name]['answer'][1:-1].split(', ')
    c.check(name + ' values', all(printed(p)[0] <= v <= printed(p)[1]
                                  for v, p in zip(values, parts, strict=True)))
c.skip('nested')
c.skip('partial')
c.damage('counts', 'swapped proofs', lambda s: s['inputs'][1].reverse())
c.damage('mixed', 'missing last proof', lambda s: s['inputs'][1].pop())
c.damage('pairs', 'extra proof', lambda s: s['inputs'][1].append(s['inputs'][1][0]))
c.damage('counts', 'unsupported replacement', lambda s: s['result'].__setitem__(1, 1), '[2, 1, 1]')
c.transplant('counts', 'answer [countroots(x^2+1,x),countroots(x^2-1,x),countroots(x^2-1,x,1,2)]')
c.finish()
