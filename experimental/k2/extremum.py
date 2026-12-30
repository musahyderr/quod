"""K2 closed-interval polynomial optimizer certificate check. No solver imports."""
import hashlib,json,math,re,sys
from pathlib import Path
from fractions import Fraction as F
sys.path.insert(0,str(Path(__file__).resolve().parent))
from k2 import Parser,require,rational,polynomial,plus,times,bounded,unique,reject,Rejected,read,RESERVED


def bound(coeff,a,b):
    # Expand p(a+(b-a)t) directly by Horner multiplication. The convex hull of
    # its Bernstein coefficients encloses the values throughout this box.
    local=[0]
    for c in reversed(coeff):
        local=plus(times(local,[a,b-a]),[c])
    degree=len(local)-1
    controls=[bounded(sum(local[j]*F(math.comb(i,j),math.comb(degree,j)) for j in range(i+1)))
              for i in range(degree+1)]
    if all(x<=y for x,y in zip(controls,controls[1:])):
        return controls[0]
    if all(x>=y for x,y in zip(controls,controls[1:])):
        return controls[-1]
    return min(controls)


def verify(raw,r):
    require(len(raw)<=8192 and type(r) is dict)
    require(set(r)=={'format','source','kind','cuts','witness','interval'})
    require(r['format']=='flk-extremum/1' and r['source']==hashlib.sha256(raw).hexdigest())
    title,domain,goal,result,end=raw.decode('ascii').splitlines()
    require(re.fullmatch(r'question [a-zA-Z0-9_]+',title) and end=='end')
    m=re.fullmatch(r'var ([a-z]) in \[(-?[0-9]{1,8}), *(-?[0-9]{1,8})\]',domain)
    g=re.fullmatch(r'find ([a-z]) = (min|max) (.+)',goal)
    require(m and g and g[1]!=m[1] and not ({m[1],g[1]} & RESERVED))
    require(result=='answer '+g[1] and r['kind']==g[2])
    p=Parser(g[3])
    tree=p.expr()
    require(not p.stream)
    a,b=F(m[2]),F(m[3])
    require(a<b)
    coeff=polynomial(tree,m[1],a,b,False)
    require(len(coeff)<=17)
    require(type(r['cuts']) is list and 2<=len(r['cuts'])<=130)
    cuts=[rational(t) for t in r['cuts']]
    require(cuts[0]==a and cuts[-1]==b and all(u<v for u,v in zip(cuts,cuts[1:])))
    require(all(max(x.numerator.bit_length(),x.denominator.bit_length())<=168 for x in cuts))
    x=rational(r['witness'])
    require(a<=x<=b and max(x.numerator.bit_length(),x.denominator.bit_length())<=168)
    require(type(r['interval']) is list and len(r['interval'])==2)
    l,h=map(rational,r['interval'])
    require(l<=h)
    if g[2]=='max':
        coeff=[-t for t in coeff]
        l,h=-h,-l
    actual=0
    for c in reversed(coeff):
        actual=bounded(actual*x+c)
    require(actual==h,'false witness')
    for u,v in zip(cuts,cuts[1:]):
        require(bound(coeff,u,v)>=l,'insufficient uniform bound')
    return dict(verdict='EXACT' if l==h else 'ENCLOSED',kind=g[2],interval=r['interval'],
                witness=r['witness'],pieces=len(cuts)-1,source=r['source'])


if __name__=='__main__':
    try:
        raw=read(sys.argv[1],8192).encode('ascii')
        print(json.dumps(verify(raw,json.loads(read(sys.argv[2],65536),object_pairs_hook=unique,parse_constant=reject))))
    except (Rejected,ArithmeticError,ValueError,KeyError,TypeError,IndexError,RecursionError,OSError) as exc:
        print(json.dumps(dict(verdict='NO_ACCEPT',detail=str(exc)[:120])))
        sys.exit(1)
