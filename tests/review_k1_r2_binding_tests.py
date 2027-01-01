"""Fresh markings and attempted certificate transplants for trusted reductions."""
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from k1_review_case import Cases

c = Cases('k1_r2_binding')
for name, expected, rule, edited in [
    ('height', 7, 'contact', 'var x in [0,1]\nfind m = max 8-x*exp(x)\nanswer m'),
    ('branches', 1, 'split_ext', 'var x in [0,3]\nfind m = max cases(x<1,x,-1)\nanswer m'),
    ('diagonal', 6, 'means', 'var x,y in (0,2)\ngiven x*y=9\nfind m = min x+y\nanswer m'),
    ('halfwave', 1, 'peak', 'var x in (0,pi/2)\nfind m = max sin(x)\nanswer m'),
    ('fixed', -9, 'ftc', 'answer deriv(integral(t^2,t,x,-x),x,3)'),
    ('reverse', -2, 'polyint', 'answer integral(cases(t<0,t,2*t),t,-2,2)'),
    ('crossed', '[3, -2]', 'vector', 'answer [countroots((x-1)^3,x),cbrt(-8)]')
]:
    c.mark(name, expected)
    cert = c.rows[name].get('k1', {})
    c.check(name + ' dispatch', json.loads(cert.get('query', '[null]'))[0] == rule)
    c.transplant(name, edited)
c.finish()
