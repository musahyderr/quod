"""K1 replay and refusal controls for linear-systems."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from k1_review_case import Cases

c = Cases("k1_linear_systems")
from fractions import Fraction as F

c.mark('vectors', 1)
c.mark('three', -5)
c.mark('pivot', F(17, 6))
for name in ('short', 'conflict', 'nonlinear', 'bounds'):
    c.skip(name)
c.damage('vectors', 'wrong solution', lambda s: s.update(result=[0, 0]), '0')
c.damage('pivot', 'drop redundant row', lambda s: s['inputs'][0][2].pop())
c.damage('three', 'propose solution instead of proof', lambda s: s['inputs'][1].append([1, 2, 3]))
c.transplant('vectors', 'var s,t in R\ngiven [s,t] = [0,1]\nfind v = value s\nanswer v')
from quod import k1runner, k1values
for reason, matrix in [
    ('no second pivot', [[-1, 1, 0], [-2, 2, 0]]),
    ('inconsistent last row', [[-1, 1, 0], [-1, 0, 1], [-3, 1, 1]]),
    ('jagged', [[-1, 1], [-1, 0, 1]]),
]:
    try:
        cert = k1values.certificate(['linear', [0, 1, 0], matrix], [1, 1])
        c.check(reason, k1runner.replay(cert['query'], cert['proof']) == 'REJECT')
    except Exception:
        c.check(reason, False)
from quod import k1bind, program
shape = 'question shape\nvar x,y in R\ngiven [x]=1\ngiven [y]=2\nfind v = value x\nanswer v\nend'
shared, (q,) = program.parse_program(shape, 'shape.flk')
try:
    k1bind.approved(q, shared, '1')
    c.check('scalar is not a singleton vector', False)
except k1bind.Unsupported:
    c.check('scalar is not a singleton vector', True)
c.finish()
