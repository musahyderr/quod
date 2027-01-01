"""K1 replay and refusal controls for floor-cells."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from k1_review_case import Cases

c = Cases("k1_floor_cells")
for name, v in dict(half=0, right=2, strict=2, negative=-3, narrow=-2, closed=3).items():
    c.mark(name, v)
for name in ('empty', 'shifted', 'extra', 'scoped'):
    c.skip(name)
c.damage('right', 'close open endpoint', lambda s: s.update(result=3), '3')
c.damage('strict', 'invent case list', lambda s: s['inputs'][1].append(2))
c.transplant('right', 'var x in [0,3]\nfind m = max floor(x)\nanswer m')
c.finish()
