"""Receipts checked against direct sums, with pinned and malformed controls."""
from fractions import Fraction as F
from pathlib import Path
import copy
import json
import random
import sys
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from quod import program, plan, sum_replay as check


def parsed(expr):
    s, qs = program.parse_program('question z\nanswer '+expr+'\nend\n')
    return qs[0], s


def test(expr, expected):
    q,s = parsed(expr)
    r = plan.run_question(q,s)
    assert r['answer'] == str(expected) and r['confirmed'] == 'engine-only', r
    c = json.loads(json.dumps(r['finite_receipt']))
    assert check.verify(q,s,c,r['answer'])
    assert not check.verify(q,s,c,str(expected+1))
    for field, value in [('value',str(expected+1)), ('format','?'), ('target',None),
                         ('steps', c['steps']*2), ('steps', [['fake']]),('steps', [None])]:
        assert not check.verify(q,s,dict(c,**{field:value}),r['answer'])
    return q,s,c


z='sum(1/(k*(k+1)) for k in 1..50000)'
q,s,c = test(z, F(50000,50001))
for i, value in [(1,'2'),(2,'1'),(3,'-1'),(4,True),(4,0),(4,33)]:
    bad=copy.deepcopy(c)
    bad['steps'][0][i]=value
    assert not check.verify(q,s,bad,c['value'])
for bad_body in ('1/(k*(k+1)) + 0/(k-25000)', '1/(k*(k+1))*(k-123)/(k-123)',
                 '1/(k*(k+1))+(k-1)*(k-2)*(k-3)', '1/(k*(k+1)) + 1/(k-k)'):
    bad, sh=parsed(z.replace('1/(k*(k+1))',bad_body))
    assert not check.verify(bad,sh,dict(c,target=check.shape(bad,sh)),c['value'])
for exp in (z.replace('50000','50001'),z.replace('k+1','k+2'),z+'+0'):
    assert not check.verify(*parsed(exp),c,c['value'])
for exp in ('sum(1/k for k in 1..30)', 'sum(k for k in 1..8)', 'sum(k^13 for k in 1..130)',
            'sum((1/(k-150)) for k in 1..200)', 'sum(1/((k-10)*(k-9)) for k in 1..160)'):
    q,s=parsed(exp)
    assert 'finite_receipt' not in plan.run_question(q,s)
q,s=parsed('sum(k for k in 1..150)')
with patch.object(plan,'propose',return_value=c):
    row=plan.run_question(q,s)
    assert row['answer']=='11325' and 'finite_receipt' not in row
n=1000000
test(f'sum(3*k^2+1/(k*(k+2)) for k in 1..{n}) - sum(mod(k^3,11) for k in 2..{n-1})',
     n*(n+1)*(2*n+1)//2+(F(1)+F(1,2)-F(1,n+1)-F(1,n+2))/2
     -sum((k**3%11)*((n-1-k)//11-(1-k)//11) for k in range(11)))
rng=random.Random(91832)
for _ in range(30):
    n=rng.randrange(800,1400)
    a,b,h,p=rng.randrange(1,10),rng.randrange(1,15),rng.randrange(1,10),rng.randrange(1,10)
    test(f'sum({a}/(({p}*k+{b})*({p}*k+{b+p*h})) for k in 1..{n})',
         sum(F(a,(p*k+b)*(p*k+b+p*h)) for k in range(1,n+1)))
    test(f'sum(k^{h}-{a}*k+{p} for k in -{b}..{n})',
         sum(k**h-a*k+p for k in range(-b,n+1)))
    test(f'sum(mod(k^{p}-{h}*k,{a}) for k in -{b}..{n})',
         sum((k**p-h*k)%a for k in range(-b,n+1)))
print('PASS 92 exact reductions, 90 seeded differential examples, malformed evidence, hidden poles and fallback')
