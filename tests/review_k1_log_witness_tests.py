"""K1 replay and refusal controls for log-witness."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from k1_review_case import Cases

c = Cases("k1_log_witness")
from fractions import Fraction as F
for name, expected in [('small', F(5, 2)), ('large', 4), ('bound', -1)]:
    c.mark(name, expected)
c.skip('negative')
c.check('keep engine refusal', c.rows['negative']['status'] == 'INCONCLUSIVE')
c.skip('allq')
c.skip('filtered')
c.damage('small', 'lose the partial witness', lambda s: s.update(result=[2, 2]), '2')
c.transplant('small', 'var x in [0,5/2]\ngiven any(ln(x-j)>0 for j in 2..3)\nfind m = max x\nanswer m')
c.finish()
