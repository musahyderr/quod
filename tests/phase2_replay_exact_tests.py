"""Recheck both replay paths against direct sums, including fractional fallbacks."""
from fractions import Fraction as F
from pathlib import Path
import sys, json, copy, random, hashlib

root=Path.cwd()
sys.path.insert(0,str(root))
from quod import program,plan,sum_replay
sys.path.insert(0,str(root/'experimental/k2'))
import k2

digest=hashlib.sha256()

def check(expr,expected):
    src=f'question example\nanswer {expr}\nend\n'
    shared,(q,)=program.parse_program(src)
    row=plan.run_question(q,shared)
    receipt=row['finite_receipt']
    assert row['answer']==str(expected),src
    assert sum_replay.verify(q,shared,receipt,row['answer'])
    result,=k2.replay(src,json.dumps(row))
    assert result['answer']==str(expected)
    del row['time']
    digest.update(json.dumps([row,result],sort_keys=True).encode())
    bad=copy.deepcopy(row)
    step=bad['finite_receipt']['steps'][0]
    if step[0]=='newton':
        step[1][-1]=str(F(step[1][-1])+1)
    else:
        assert step[0]=='shift'
        step[2]=str(F(step[2])+1)
    assert not sum_replay.verify(q,shared,bad['finite_receipt'],row['answer'])
    try:
        k2.replay(src,json.dumps(bad))
    except k2.Rejected:
        return
    raise AssertionError(src)

rng=random.Random(27031)
for i in range(48):
    d=i%12+1
    l=rng.randint(-100,10)
    b=rng.randint(1,9)
    den=rng.choice([1,2,17])
    check(f'sum((k+{b})^{d}/{den} for k in {l}..1111)',
          F(sum((j+b)**d for j in range(l,1112)),den))
    h=i%32+1
    a=rng.choice([1,2,3])
    check(f'sum(1/(({a}*k+1)*({a}*k+{1+a*h})) for k in 1..1111)',
          sum(F(1,(a*j+1)*(a*(j+h)+1)) for j in range(1,1112)))
check('sum(k^3 for k in 1..1000)/sum(k for k in 1..999)',F(500500**2,499500))
check('sum(k*(k-1)/2 for k in 1..1000)',F(1000*999*1001,6))
check('sum((k+1)^3 for k in 100000000000000000000..100000000000000001000)',
      sum((10**20+j+1)**3 for j in range(1001)))
for parse in (sum_replay.number,k2.rational):
    for bad in ('01','-0','+1','1/1','2/4',str(1<<4096)):
        try:
            parse(bad)
        except (ValueError,k2.Rejected):
            continue
        raise AssertionError(bad)
print('PASS 99 exact results, 99 mutations per checker, 12 malformed/oversized numbers',digest.hexdigest())
