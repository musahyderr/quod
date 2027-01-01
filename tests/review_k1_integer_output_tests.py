"""K1 replay and refusal controls for integer-output."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from k1_review_case import Cases

c = Cases("k1_integer_output")
for name, value in [('pole', 0), ('guard', 0), ('domain', 4), ('quad', 2)]:
    c.mark(name, value)
c.skip('bad')
c.skip('plain')
c.skip('rounded')
c.damage('domain', 'fraction forbidden', lambda s: s.update(result='7/2'), '7/2')
c.damage('guard', 'wrong integer', lambda s: s.update(result=1), '1')
c.damage('quad', 'wrong optimum', lambda s: s.update(result=3), '3')
c.transplant('guard', 'answer sum(1/(k-3) for k in 1..5 if k != 3)')
from quod import k1runner, k1values
try:
    bad = k1values.certificate(['integer', ['finite', '1/2']], '1/2')
    rejected = k1runner.replay(bad['query'], bad['proof']) == 'REJECT'
except Exception:
    rejected = False
c.check('kernel rejects a true non-integer result', rejected)
c.finish()
