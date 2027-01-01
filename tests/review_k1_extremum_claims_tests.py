"""K1 replay and refusal controls for extremum-claims."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from k1_review_case import Cases

c = Cases("k1_extremum_claims")
for name, expected in [('eq', '[true, true, true, true, false, false, false]'), ('near', 'false'),
                       ('edge', '[1, false]'), ('rev', 'true')]:
    c.mark(name, expected)
c.skip('missing')
c.skip('expr')
c.damage('eq', 'truncated results', lambda s: s.update(result=['TRUE']), '[true]')
c.damage('near', 'false equality', lambda s: s.update(result='TRUE'), 'true')
c.damage('edge', 'constant changed', lambda s: s.update(result=[2, 'FALSE']), '[2, false]')
c.damage('rev', 'wrong exact extremum', lambda s: s['inputs'][1].__setitem__(0, 17))
c.transplant('near', 'var x in R\nfind m = min x^2-2x+4\nanswer m=3')
c.finish()
