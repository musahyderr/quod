"""K1 replay and refusal controls for log-cuts."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from k1_review_case import Cases

c = Cases("k1_log_cuts")
for name, expected in [('declared', 5),
                       ('base', '[1, 2]'), ('decreasing', '[1]')]:
    c.mark(name, expected)
for name, answer in [('whole', '5'), ('sub', '[20, 21, 22, 23, 24]')]:
    c.skip(name)
    c.check('C17 preserved for ' + name, c.rows[name]['answer'] == answer
            and c.rows[name]['conventions'] == ['C17'])
c.skip('rev')
c.check('retain indecision at the exact boundary', c.rows['rev']['status'] == 'INCONCLUSIVE')
from quod import k1runner, k1values
try:
    cond = ['logcmp', '<', ['var', 0], '1/2', -1]
    query = ['finite', ['fold', 'find_solutions', [['range', -2, 6]], cond, ['var', 0]]]
    proof = k1values.certificate(query, [3, 4, 5, 6])
    direct = k1runner.replay(proof['query'], proof['proof'])
except Exception:
    direct = None
c.check('decreasing base and negative exponent in K1', direct == 'ACCEPT')
c.skip('bad')
c.skip('invalid')
c.damage('base', 'include zero', lambda s: s.update(result=[0, 1, 2]), '[0, 1, 2]')
c.damage('declared', 'false count', lambda s: s.update(result=6), '6')
c.transplant('base', 'var k in -2..6\ngiven log(k,3)<=1\nfind s = solutions k\nanswer s')
c.finish()
