"""K1 replay and refusal controls for multiplicity."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from k1_review_case import Cases

c = Cases("k1_multiplicity")
for name, expected in [('triple', '[5, 0]'), ('endpoint', '[3, 0]'), ('mix', '[2, 3, 2]'), ('nonreal', '[0, 0]')]:
    c.mark(name, expected)
c.skip('zero')
c.skip('scalar')
c.damage('triple', 'distinct count substituted', lambda s: s.update(result=[2, 0]), '[2, 0]')
c.damage('endpoint', 'drop repeated endpoint', lambda s: s.update(result=[0, 0]), '[0, 0]')
c.damage('mix', 'remove component', lambda s: s['inputs'][1].pop())
c.transplant('triple', 'answer [countroots((x-1)^3*(x+2)^2,x),0]')
from quod import k1runner, k1values
for interval, expected, wrong in [([-5, 5], 5, 2), ([1, 5], 3, 0)]:
    # (x-1)^3 (x+2)^2 = x^5+x^4-5x^3-x^2+8x-4
    query = ['sturm_mult', [-4, 8, -1, -5, 1, 1], *interval, '[]']
    for value, status in [(expected, 'ACCEPT'), (wrong, 'REJECT')]:
        try:
            cert = k1values.certificate(query, value)
            good = k1runner.replay(cert['query'], cert['proof']) == status
        except Exception:
            good = False
        c.check(str(interval) + ' ' + status, good)
c.finish()
