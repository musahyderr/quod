"""Proposed zero-based bounds policy for 64, 65 and their combination."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from k1_review_case import Cases

c = Cases("k1_r2_index")
for name in ('ix', 'lx', 'ilx'):
    c.skip(name)
for name, answer in [('ixok', 10), ('lxok', 1), ('ilxok', 1)]:
    c.mark(name, answer)
for name in ('ixout', 'ixhi', 'lxout'):
    c.skip(name)
c.finish()
