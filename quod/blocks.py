"""Exact count for a designated set of consecutive permutation positions."""
from fractions import Fraction
from hashlib import sha256
from math import factorial,comb
from copy import copy
from . import program
from .sum_replay import need, literal, shape


def reduce(q, shared):
    # All optional conditions must be absent except a literal option table.
    bare = copy(q)
    bare.options = None
    shape(bare,shared)
    opts = []
    if q.options is not None:
        need(1 <= len(q.options) <= 32)
        for x in q.options:
            z=literal(x)
            need(z.denominator==1)
            opts.append(int(z))
    t=q.answer
    need(t[:2]==('comp','count') and len(t[3])==1 and t[4])
    name,items=t[3][0]
    need(type(name) is str and name not in ('i','e','pi','true','false','inf'))
    need(t[2]==('name',name) and items[:2]==('call','permutations') and len(items[2])==1)
    domain=items[2][0]
    need(domain[0]=='range' and len(domain)==3)
    l,h=map(lambda x:int(literal(x)),domain[1:])
    n=h-l+1
    need(5<=n<=400)
    pred=t[4]
    complement=pred[0]=='not'
    if complement:
        pred=pred[1]
    need(pred[:2]==('call','together') and len(pred[2])==2)
    var,members=pred[2]
    need(var==t[2] and members[0]=='list')
    subset=[int(literal(x)) for x in members[1]]
    m=len(subset)
    need(m and len(set(subset))==m and all(l<=x<=h for x in subset))
    ways=factorial(m)*factorial(n-m+1)
    value=factorial(n)-ways if complement else ways
    # Check the same count by choosing all positions, with no overlap correction:
    # each block has exactly one leftmost position.
    locations=n-m+1
    good=comb(n,m)-locations if complement else locations
    need(value==good*factorial(m)*factorial(n-m))
    target=sha256(repr((q.qid,t,q.options)).encode()).hexdigest()
    proof=dict(format='flk-block/1',target=target,n=n,m=m,complement=complement,value=str(value))
    new=copy(q)
    new.answer=('num',Fraction(value))
    row=program.run_question(new,shared)
    if row['status']=='ANSWERED':
        need(row['value']==str(value) and not row.get('elimination'))
        if opts:
            need(opts.count(value)==1 and row['option']==opts.index(value)+1)
            row['option_values']=[str(x) for x in opts]  # exact integer options, as K2 requires
        row.update(block_receipt=proof,plan={'terms':factorial(n),'work_units':n,'rules':['block']})
    else:
        need(row['status'] in ('INCONCLUSIVE','NO_OPTION'))
    row.update(confirmed='engine-only',confirmation_scope='permutation reduction',
               final='not re-checked: reduced permutation count')
    return row
