"""Read a restricted count of permutations and independently reconstruct the value."""
from fractions import Fraction
import hashlib
import math
import re

INT=r'(?:0|[1-9][0-9]{0,23})'
PATTERN=re.compile(
    r'answer +count *\( *(?P<p>[a-zA-Z_][a-zA-Z_0-9]*) +for +(?P=p) +in +permutations *\( *'
    rf'(?P<l>{INT}) *\.\. *(?P<h>{INT}) *\) +if +(?P<no>not +)?together *'
    rf'\( *(?P=p) *, *\[ *(?P<mem>{INT}(?: *, *{INT})*) *\] *\) *\)')


def check(lines,row,require):
    title,*rest=lines
    q=re.fullmatch(r'question ([a-zA-Z_0-9]+)',title)
    require(q and q[1]==row['q'] and rest.pop()=='end')
    while rest and rest[0].startswith('note '):
        rest.pop(0)
    require(len(rest) in (1,2))
    r=PATTERN.fullmatch(rest[0])
    require(r and r['p'] not in 'i pi e inf true false in for if not or and'.split())
    a,b=int(r['l']),int(r['h'])
    n=b-a+1
    chosen=list(map(int,r['mem'].split(',')))
    m=len(chosen)
    require(5<=n<=400 and m==len(set(chosen)) and all(a<=x<=b for x in chosen))
    complement=r['no'] is not None
    # Pick the occupied positions. The contiguous choices have different starts.
    positions=math.comb(n,m)
    consecutive=n-m+1
    value=(positions-consecutive if complement else consecutive)*math.factorial(m)*math.factorial(n-m)
    options=None
    answer=str(value)
    if len(rest)==2:
        require(rest[1].startswith('options '))
        opts=[x.strip() for x in rest[1][8:].split('|')]
        require(1<=len(opts)<=32 and all(re.fullmatch(INT,x) for x in opts))
        require(opts.count(str(value))==1 and row['options']==row['option_values']==opts)
        index=opts.index(str(value))+1
        require(type(row['option']) is int and row['option']==index)
        answer=str(index)
        options=[('num',Fraction(i)) for i in opts]
    else:
        require(row.get('option') is None and row.get('options') is None
                and row.get('option_values') is None)
    require(row['status']=='ANSWERED' and row['level']=='EXACT' and not row.get('elimination'))
    require(row['value']==str(value) and row['answer']==answer)
    require(row.get('comparison_value',str(value))==str(value))
    name=r['p']
    var=('name',name)
    pred=('call','together',[var,('list',[('num',Fraction(x)) for x in chosen])])
    gen=('call','permutations',[('range',('num',Fraction(a)),('num',Fraction(b)))])
    tree=('comp','count',var,[(name,gen)],('not',pred) if complement else pred)
    target=hashlib.sha256(repr((q[1],tree,options)).encode()).hexdigest()
    proof=row['block_receipt']
    require(type(proof['m']) is type(proof['n']) is int and type(proof['complement']) is bool)
    require(proof==dict(format='flk-block/1',target=target,n=n,m=m,complement=complement,value=str(value)))
    return dict(q=q[1],target=target,answer=answer,value=str(value),scope='permutation count and any option index')
