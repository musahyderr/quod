"""Independent black-box checks against verify(). No imports from the engine.
Usage: python -I -B tests/review_k1_r2_math_tests.py [kernel.py]
"""
from collections import Counter, defaultdict
from fractions import Fraction as F
from itertools import product
from pathlib import Path
from random import Random
import hashlib
import json
import runpy
import sys

kernel = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[1] / 'kernel/k1/kernel.py'
print('Kernel SHA-256', hashlib.sha256(kernel.read_bytes()).hexdigest())
verify = runpy.run_path(str(kernel))['verify']
counts = defaultdict(Counter)
bad = []
rng = Random(81295)


def token(x):
    if isinstance(x, F):
        return x.numerator if x.denominator == 1 else str(x)
    if isinstance(x, (tuple, list)):
        return [token(v) for v in x]
    return x


def step(q, result, evidence=()):
    return json.dumps(dict(rule=q[0], inputs=[token(q), token(evidence)], result=token(result)))


def test(p, q, result, ok=True, ev=(), proof=None):
    script = step(q, result, ev) if proof is None else proof
    status, reason = verify(json.dumps(token(q)), script)
    counts[p]['valid' if ok else 'negative'] += 1
    counts[p][status] += 1
    if (status == 'ACCEPT') != ok:
        bad.append((p, q, result, status, reason))
        if len(bad) <= 8:
            print('FAIL', p, str(q)[:160], result, status, reason)


def point(p, q, value, ev=()):
    test(p, q, [value, value], ev=ev)
    for sign in (-1, 1):
        x = value + F(sign, 10**40)
        test(p, q, [x, x], False, ev)


def boolean(x):
    return 'TRUE' if x else 'FALSE'


# 53. Simpson's rule is exact through degree three, independent of primitives.
for a, b in product(range(-3, 4), repeat=2):
    p = [F(rng.randint(-5, 5), j+1) for j in range(4)]
    def f(x):
        return sum(c*x**i for i, c in enumerate(p))
    value = F(b-a, 6)*(f(a)+4*f(F(a+b, 2))+f(b))
    point(53, ['polyint', 3, [[a, b, p], [1, -1, [4, 1]]]], value-5)
point(53, ['polyint', 0, [[0, 1, [0]*64+[1]]]], F(1, 65))
for blocks in [[], [[0, 1, []]], [[0, 1, [1]*66]], [[0, 1, [0]]]*9, [[0, 1, ['1/0']]]]:
    test(53, ['polyint', 0, blocks], [0, 100], False)

# 56. Construct a full-rank system around a known exact solution, then permute rows.
for n in range(1, 9):
    for j in range(6):
        x = [F(rng.randint(-8, 8), i+1) for i in range(n)]
        def dot(v):
            return sum(a*b for a, b in zip(v, x))
        rows = []
        for i in range(n):
            v = [rng.randint(-3, 3) for _ in range(i)] + [(-1)**i*(i+1)] + [0]*(n-i-1)
            rows.append([-dot(v), *v])
        rng.shuffle(rows)
        v = list(range(1, n+1))
        obj = [2, *v]
        point(56, ['linear', obj, rows + [rows[0]]], 2+dot(v))
        for extra in [[1]+[0]*n, rows[0][:-1]]:
            test(56, ['linear', obj, rows+[extra]], [-1000, 1000], False)
        test(56, ['linear', obj, rows[1:]+[[0]*(n+1)]], [-1000, 1000], False)

# 57. Rational points on the unit circle give exact supporting values.
for mode, op, u, v in product(['min','max','inf','sup'], ['=','<','<='], range(-3,4), range(-2,3)):
    q = ['disk', mode, op, u*u-v*v, 2*u*v]
    z = (u*u+v*v)*(-1 if mode in ('min','inf') else 1)
    if op == '<' and mode in ('min','max'):
        test(57, q, [z, z], False)
    else:
        point(57, q, z)
test(57, ['disk','min','=',1,1], ['-3/2','-7/5'])
test(57, ['disk','max','=',1,1], [-3,-1], False)

# 59. Enumerate actual unit peaks in a finite range instead of computing the first.
flags = ['[]','[)','(]','()']
def inside(x, a, b, f):
    return (a < x or a == x and f[0]=='[') and (x < b or x == b and f[1]==']')
for fn, outer, f in product(['sin','cos'], ['plain','abs','square'], flags):
    peaks = [F(k,2) for k in range(-12,13) if k % (4 if outer=='plain' else 2) == int(fn=='sin')]
    for l in range(-9, 10):
        for h in range(l, 10):
            a,b = F(l,4), F(h,4)
            t = any(inside(z,a,b,f) for z in peaks)
            q = ['peak',fn,outer,a,b,f]
            test(59,q,[1,1],t)
            if t:
                test(59,q,[0,0],False)

# 60. All knots lie on the half-integer grid in [-2,2]. Include zero net growth.
for ws in product([-2,0,1,2], repeat=3):
    terms = [[ws[0],-2,1],[ws[1],1,2],[ws[2],2,-3]]
    for box,mode in product([[],[-1,2],[1,1]],['min','max']):
        q = ['abs_ext',mode,box,-1,terms]
        lo,hi = box or [-4,4]
        values = [-1+sum(w*abs(a*F(j,2)+b) for w,a,b in terms) for j in range(2*lo,2*hi+1)]
        if not box and (2*ws[0]+ws[1]+2*ws[2])*(1 if mode=='min' else -1)<0:
            test(60,q,[-100,100],False)
        else:
            point(60,q,(min if mode=='min' else max)(values))
test(60,['abs_ext','min',[],0,[[1,0,5]]],[5,5],False)

# 61, 91, 92. Construct the subproofs explicitly in source order.
s = ['sturm',[1,-2,1],0,1,'[]']
m = ['sturm_mult',s[1],0,1,'[]']
z = ['cube','value',-8]
i = ['polyint',0,[[1,0,[3]]]]
j = ['jet',[[2,3,['^',['x'],2]]]]
g = ['geometric',[[1,1,[['1/2',0,1]]]]]
components = [s,m,z,i,j,g]
answers = [1,2,[-2,-2],[-3,-3],[2,2],[1,1]]
scripts = [step(q,v) for q,v in zip(components,answers)]
for kind,v in [('exact',3),('bound',[3,3]),('floor',3)]:
    sub = [kind,3]
    proof = json.dumps(dict(rule='point',inputs=[3],result=[3,3]))+'\n'+step(sub,v,[1])
    q,vs,es = ['vector',components+[sub]],answers+[v],scripts+[proof]
    test(61,q,vs,ev=es)
    for broken in [es[:-1],es+[proof],es[::-1],[es[1],*es[1:]],es[:-1]+[proof.replace('[1]', '[-1]')]]:
        test(61,q,vs,False,broken)
    for broken in [vs[:-1],vs+[v],vs[::-1]]:
        test(61,q,broken,False,es)
    for k in range(len(vs)):
        forged = vs[:]
        forged[k] = 99
        test(61,q,forged,False,es)
for n in [0,1,2,8,9]:
    test(61,['vector',[m]*n],[2]*n,2<=n<=8,[step(m,2)]*n)

# 62, 91. Roots -2,0,1 with known multiplicities and additional nonreal roots.
def times(a,b):
    out=[0]*(len(a)+len(b)-1)
    for i,x in enumerate(a):
        for j,y in enumerate(b):
            out[i+j]+=x*y
    return out
for powers in product([0,1,2,3], repeat=3):
    p=[-1,0,-1]
    roots=[]
    for a,k in zip([-2,0,1],powers):
        for j in range(k):
            p=times(p,[-a,1])
            roots.append(a)
    distinct=sorted(set(roots))
    for a,b in [(-2,1),(-3,-2),(0,1),(-2,0),(-4,3),(1,5)]:
        for f in flags:
            n=sum(inside(x,a,b,f) for x in roots)
            q=['sturm_mult',p,a,b,f]
            test(91,q,n)
            test(91,q,n+1,False)
    if not distinct:
        test(62,['root_order',p,'max',[]],[-10,10],False)
        continue
    point(62,['root_order',p,'max',[]],max(distinct))
    for xs in [distinct,roots,distinct[::-1],[],distinct+[5]]:
        q=['root_order',p,'equals',xs]
        test(62,q,boolean(xs==distinct))
        test(62,q,boolean(xs!=distinct),False)
    for x in [-10,-2,-1,0,1,2,20]:
        for mode,t in [('largest',x==max(distinct)),('any',x in distinct)]:
            q=['root_order',p,mode,[x]]
            test(62,q,boolean(t))
            test(62,q,boolean(not t),False)
        q=['root_order',p,'list',[x]]
        v=[boolean(x==y) for y in distinct]
        test(62,q,v)
        test(62,q,v[:-1],False)
for p in [[0],[],[1,0],['1/2',2]]:
    test(62,['root_order',p,'max',[]],[-100,100],False)
    test(91,['sturm_mult',p,0,1,'[]'],0,False)
test(62,['root_order',[-2,0,1],'max',[]],['7/5','3/2'])
test(62,['root_order',[-2,0,1],'max',[]],['-3/2','-7/5'],False)
test(91,['sturm_mult',[1],0,1,'[]'],0)
test(91,['sturm_mult',[0,1],0,0,'[]'],1,False)
test(91,['sturm_mult',[0,1],0,1,'[]'],'1/1',False)

# 63, 64, 67, 80. Full charts, built directly from known rational roots.
def ext(mode, num, guards=(), den=(1,)):
    return ['extremum', mode, num, den, list(guards)]
closed=['>=',[0,1]]
positive=['>',[0,1]]
le1=['<=',[-1,1]]
lt1=['<',[-1,1]]
base=ext('min',[0,0,1])
ev=[0,[-10,0,10]]
openmin=ext('min',[0,0,1],[positive])
impossible=ext('min',[0,0,1],[positive,['<=',[0,1]]])
pole=ext('min',[0,0,1],[closed],[0,1])
singleton=ext('min',[0,1],[['=',[0,0,1]]])
zero_den=ext('min',[0],[closed],[0])
neg_den=ext('min',[0,0,-1],[],[-1])
at_infinity=ext('min',[1],[],[1,0,1])
for sub,good in [(base,True),(openmin,False),(impossible,False),(pole,False),(zero_den,False),
                 (singleton,True),(neg_den,True),(at_infinity,False)]:
    test(63,['compare_ext',sub,'single',[['=',0]]],'TRUE',good,ev)
    test(64,['integer',sub],0,good,ev)
    test(67,['contact','7/3',sub],['7/3','7/3'],good,ev)
ops=[['<',0],['<=',0],['=',0],['!=',0],['>=',0],['>',0],['literal','2/3']]
v=['FALSE','TRUE','TRUE','FALSE','TRUE','FALSE','2/3']
q=['compare_ext',base,'list',ops]
test(63,q,v,ev=ev)
for x in [v[:-1],v[::-1],v+['TRUE'],v[:-1]+['7/8']]:
    test(63,q,x,False,ev)
test(63,['compare_ext',base,'single',ops],'TRUE',False,ev)
test(63,['compare_ext',base,'single',[['literal','2/3']]],'4/6',True,ev)
test(63,['compare_ext',base,'list',[['=',0]]*17],['TRUE']*17,False,ev)
test(63,['compare_ext',base,'single',[['=',1]]],'TRUE',False,[1,[-10,-1,0,1,10]])
for v,integer_value in [(0,True),(3,True),('3/1',False),('1/2',False),(True,False)]:
    test(64,['integer',['finite',v]],v,integer_value)
test(64,['integer',['finite','1/2']],1,False)
test(64,['integer',['finite',['true']]],1,False)
test(64,['integer',ext('value',[2])],2,True,[2,[-10,10]])
test(64,['integer',ext('inf',[1],[],[1,0,1])],0,True,[0,[-10,10]])
test(64,['integer',ext('min',[0,0,1])],0,False,[0,[-10,10]])
for h in [-11,0,1,F(4,5)]:
    point(67,['contact',h,base],h,ev)
test(67,['contact',4,ext('inf',[0,1],[positive])],[4,4],False,ev)
test(67,['contact',4,ext('min',[1])],[4,4],False,[1,[-10,10]])
# One arm approaches 1 but does not attain it. The other attains its constant.
for sign,mode in [(1,'max'),(-1,'min')]:
    arm=ext(mode,[0,sign],[closed,lt1])
    for other in [0,1,2]:
        tie=ext(mode,[sign*other])
        for winner in (0,1,-1,2):
            charts=[[sign,[-10,0,1,10]],[sign*other,[-10,10]]]
            q=['split_ext',mode,[arm,tie]]
            test(80,q,[sign*other]*2,winner==1 and other>=1,[winner,charts])
        test(80,q,[sign*other]*2,False,[1,charts[:1]])
        test(80,['split_ext',mode,[arm]],[sign*other]*2,False,[1,charts])
both=ext('max',[0,1],[closed,lt1])
test(80,['split_ext','max',[both,both]],[1,1],False,[0,[[1,[-10,0,1,10]]]*2])
test(80,['split_ext','min',[singleton,at_infinity]],[0,0],True,[0,[ev,ev]])
test(80,['split_ext','min',[singleton,impossible]],[0,0],False,[0,[ev,ev]])
test(80,['split_ext','min',[singleton,base]],[1,1],False,[0,[ev,ev]])

# 65. x=b^j, so log_b x=j even below base 1. All six relations, both signs.
from operator import lt,le,eq,ne,ge,gt
for b in [F(2),F(1,2),F(3,2),F(4,7)]:
    for j,cut in product(range(-9,10),range(-8,9)):
        for op,fn in [('<',lt),('<=',le),('=',eq),('!=',ne),('>=',ge),('>',gt)]:
            q=['finite',['logcmp',op,b**j,b,cut]]
            t=fn(j,cut)
            test(65,q,boolean(t))
            test(65,q,boolean(not t),False)
for x,b,k in [(0,2,0),(-1,2,0),(1,1,0),(1,-2,0),(1,0,0),(1,2,'1/1'),(1,2,9)]:
    for v in ['TRUE','FALSE']:
        test(65,['finite',['logcmp','=',x,b,k]],v,False)
logtest=['logcmp','>', ['var',0],2,0]
for rng0,expected in [([-3,2],1),([-3,0],None),([2,3],2)]:
    f=['finite',['fold','find_count',[['range',*rng0]],logtest,['var',0]]]
    test(65,f,expected or 0,expected is not None)
    test(65,['integer',f],expected or 0,expected is not None)
test(65,['finite',['logcmp','=', ['var',-1],2,0]],'TRUE',False)

# 66. u=x^2-1. The derivative of u^3/3 + u is 2x^5 - 4x^3 + 4x.
for x in [F(-2),F(-1),F(-1,3),F(0),F(1),F(2)]:
    for low in [-9,2]:
        u=x*x-1
        point(66,['ftc',low,[-1,0,1],x,['poly',[1,0,1]]],2*x**5-4*x**3+4*x)
        point(66,['ftc',low,[-1,0,1],x,['abs',[0,1]]],2*x*abs(u))
        q=['ftc',low,[-1,0,1],x,['cut',0,[3],[-2]]]
        if u==0:
            test(66,q,[-100,100],False)
        else:
            point(66,q,2*x*(3 if u<0 else -2))
point(66,['ftc',2,[4],1,['poly',[5,6]]],0)
test(66,['ftc',0,[0,-1],-1,['exp',[0,1]]],[-3,-2])
test(66,['ftc',0,[0,-1],-1,['exp',[0,1]]],[2,3],False)
test(66,['ftc',0,[0,1],0,['exp',[65]]],[0,10**40],False)
test(66,['ftc',0,[0,1],1,['cut',0,['1/0'],[2]]],[2,2],False)
# An empty coefficient sum is mechanically evaluated as the zero polynomial.
test(66,['ftc',0,[],1,['poly',[]]],[0,0])

# 71. Diagonal must be strictly inside every box, even when only a limit is used.
for n in range(2,9):
    box=[[0,'inf']]*n
    for op,mode in [('=','max'),('<=','max'),('=','sup'),('<=','sup'),('<','sup')]:
        point(71,['means',mode,op,F(3*n,2),box],F(3,2)**n)
    for clipped in [[-1,3],[0,1],[1,2],[2,5]]:
        test(71,['means','max','=',n,box[:-1]+[clipped]],[1,1],False)
    test(71,['means','max','<',n,box],[1,1],False)
point(71,['means','min','=','9/4',[[0,2],[1,'inf']]],3)
test(71,['means','min','=',2,[[0,3],[0,3]]],[2,3],False)
test(71,['means','max','=',0,[[0,3],[0,3]]],[0,0],False)

# 75. a:b=14:15 gives |cos|=3/5, |sin|=4/5 and absolute peak 128/5.
for sa,sb,sign,scale in product([-1,1],[-1,1],[-1,1],[1,F(2,7),F(1,1000)]):
    q=['harmonic','max' if sign>0 else 'min',sa*14*scale,sb*15*scale]
    peak=F(sign*128,5)*scale
    eps=F(1,10**22)
    test(75,q,[peak-eps,peak+eps])
    test(75,q,[peak-2*eps,peak-eps],False)
    test(75,q,[peak+eps,peak+2*eps],False)
    test(75,q,[-peak-eps,-peak+eps],False)
test(75,['harmonic','max',1,0],[1,1],False)

# 76. 3 < pi < 22/7 and 2 < e < 3.
for k in [-2,-1,F(-1,2),1,2]:
    test(76,['unbounded_range','atan','sup',k],['3/2','11/7'])
    test(76,['unbounded_range','atan','sup',k],[0,'3/2'],False)
    point(76,['unbounded_range','exp','inf',k],0)
    test(76,['unbounded_range','exp','min',k],[0,0],False)
    if k<0:
        test(76,['unbounded_range','xexp','max',k],[F(-1,3)/k,F(-1,2)/k])
        test(76,['unbounded_range','xexp','max',k],[0,F(-1,3)/k],False)
    else:
        test(76,['unbounded_range','xexp','max',k],[0,10],False)
for fn,kind in [('atan','sup'),('exp','inf'),('xexp','max')]:
    test(76,['unbounded_range',fn,kind,0],[0,10],False)

# 92. Test exact rational cubes and direct derivatives at their nonzero arguments.
for a,d in product(range(-7,8),[1,3,5]):
    t=F(a,d)
    point(92,['cube','value',t**3],t)
    if a:
        point(92,['cube','deriv',t**3],F(1)/(3*t*t))
    else:
        test(92,['cube','deriv',0],[-10,10],False)
test(92,['cube','value',-2],['-4/3','-5/4'])
test(92,['cube','value',-2],['5/4','4/3'],False)
test(92,['cube','value',8],[3,1],False)

print('Patch  Positive  Negative  ACCEPT  OPEN  REJECT')
for n,row in sorted(counts.items()):
    print(n,*(row[k] for k in ('valid','negative','ACCEPT','OPEN','REJECT')))
print('Total',sum(c['valid']+c['negative'] for c in counts.values()),'unexpected',len(bad))
sys.exit(int(bool(bad)))
