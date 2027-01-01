"""K1 replay and refusal controls for integral-equation."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from k1_review_case import Cases

c = Cases("k1_integral_equation")
c.mark('q1', 3)
c.skip('shift')
c.skip('translated')
c.check('no TESTED promotion', c.rows['translated']['level'] == 'TESTED')
c.mark('clipped', 3)
c.skip('nonunique')
c.skip('pole')
c.damage('clipped', 'lower endpoint forgotten', lambda s: s.update(result=[1, 1]), '1')
c.transplant('q1', 'var a in (0,10]\ngiven integral(2x,x,1,a)=9\nfind v = value a\nanswer v')
c.finish()
