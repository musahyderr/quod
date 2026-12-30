"""K2 experimental exact checker. Takes a trusted .flk file and untrusted JSONL.
Standard library only. Deliberately accepts a strict language subset. No eval.
The authoritative output is the checked scalar, never the submitter's labels.
"""
import hashlib
import json
import math
import re
import sys
from fractions import Fraction as F
from pathlib import Path


sys.path.insert(0,str(Path(__file__).resolve().parent))
import blocks


class Rejected(Exception):
    pass


def require(ok, why='out of scope or invalid proof'):
    if not ok:
        raise Rejected(why)


def bounded(x):
    if type(x) is int:
        require(x.bit_length() <= 4096, 'bit limit')
        return x
    require(max(x.numerator.bit_length(), x.denominator.bit_length()) <= 4096, 'bit limit')
    return x


def rational(s):
    require(type(s) is str and len(s) <= 2500 and re.fullmatch(r'-?[0-9]+(?:/[1-9][0-9]*)?', s))
    v = bounded(F(int(s)) if "/" not in s else F(s))
    require(str(v) == s, 'noncanonical number')
    return v


# This parser has no definitions, implicit multiplication, decimal approximation,
# filters, hints, checks, multiple readings or arbitrary function evaluation.
TOKEN = re.compile(r'\s*([a-zA-Z_][a-zA-Z_0-9]*|[0-9]+|\.\.|!=|<=|>=|[-+*/^(),=<>])')
IDENT = re.compile('[a-zA-Z_][a-zA-Z_0-9]*')
RESERVED = set('pi e i inf true false if for in or and not'.split())


PRECEDENCE = {'+':10,'-':10,'*':20,'/':20,'^':40}


class Parser:
    def __init__(self, text):
        self.stream = []
        pos = 0
        while pos < len(text):
            token = TOKEN.match(text, pos)
            require(token and len(self.stream) < 200, 'lexical limit')
            self.stream.append(token[1])
            pos = token.end()
        self.stream.reverse()

    def peek(self):
        return self.stream[-1] if self.stream else ''

    def take(self, word=None):
        require(self.stream and (word is None or self.peek() == word), 'unexpected token')
        return self.stream.pop()

    def expr(self, minimum=0):
        word = self.take()
        if word.isdigit():
            require(len(word) <= 25 and int(word).bit_length() <= 80)
            z = ('num', F(int(word)))
        elif word == '-':
            z = ('neg', self.expr(30))
        elif word == '(':
            z = self.expr()
            self.take(')')
        else:
            require(IDENT.fullmatch(word) and word not in RESERVED)
            z = ('name', word)
            if self.peek() == '(':
                self.take()
                if word in ('sum','count'):
                    arg = self.expr()
                    if self.peek() in ('<','<=','=','!=','>=','>'):
                        arg = ('cmp',[self.take()],[arg,self.expr()])
                    self.take('for')
                    name = self.take()
                    require(IDENT.fullmatch(name) and name not in RESERVED)
                    self.take('in')
                    start = self.expr()
                    self.take('..')
                    stop = self.expr()
                    z = ('comp',word,arg,[(name,('range',start,stop))],None)
                else:
                    require(word in ('mod','floor','deriv'))
                    args = [self.expr()]
                    while self.peek() == ',':
                        self.take()
                        args.append(self.expr())
                    z = ('call',word,args)
                self.take(')')
        while True:
            prec = PRECEDENCE.get(self.peek(),-1)
            if prec < minimum:
                return z
            op = self.take()
            z = ('bin', op, z, self.expr(prec + (op != '^')))


def parse(text):
    lines = [s.strip() for s in text.splitlines() if s.strip()]
    require(text.isascii() and 0 < len(lines) <= 3*512 and len(lines)%3 == 0, 'source envelope')
    seen, result = set(), []
    for i in range(0,len(lines),3):
        title,answer,end = lines[i:i+3]
        m = re.fullmatch(r'question ([a-zA-Z_0-9]+)', title)
        require(m and m[1] not in seen and end == 'end' and answer.startswith('answer '), 'question envelope')
        seen.add(m[1])
        p = Parser(answer[7:].strip())
        tree = p.expr()
        require(not p.stream, 'unused input')
        result.append((m[1],tree))
    return result


def integer(e):
    if e[0]=='neg':
        require(e[1][0]=='num')
        return -integer(e[1])
    require(e[0]=='num')
    return int(e[1])


# Polynomials are dense coefficients in increasing order. Zeros at the
# high end are removed, but all original divisors are visited first.
def trim(a):
    while len(a)>1 and not a[-1]:
        a.pop()
    require(len(a) <= 193, 'polynomial degree bound')
    for c in a:
        bounded(c)
    return a


def plus(a,b,sign=1):
    out = a+[0]*max(0,len(b)-len(a))
    for i,x in enumerate(b):
        out[i] += sign*x
    return trim(out)


def times(a,b):
    require(len(a)+len(b)<=194)
    z = [0]*(len(a)+len(b)-1)
    for i,x in enumerate(a):
        for j,y in enumerate(b):
            z[i+j] += x*y
    return trim(z)


def power(a,n):
    # Repeated multiplication, never substituting huge exponents into integers.
    require(1<=n<=128)
    require((len(a)-1)*n<=192)
    r=[1]
    for _ in range(n):
        r=times(r,a)
    return r


def nonzero(p,l,h):
    require(len(p)<=2)
    if len(p)==1:
        require(p[0]!=0,'zero divisor')
    else:
        x=-F(p[0])/p[1]
        require(x.denominator!=1 or not l<=x<=h,'pole in original range')


def algebra(t,k,l,h,division=True):
    """Formal rational numerator and denominator. Retain every domain obligation."""
    if t[0]=='num':
        return [integer(t)],[1]
    if t[0]=='name':
        require(t[1]==k)
        return [0,1],[1]
    if t[0]=='neg':
        a,b=algebra(t[1],k,l,h,division)
        return [-x for x in a],b
    require(t[0]=='bin')
    _,op,left,right=t
    a,b=algebra(left,k,l,h,division)
    if op=='/':
        require(division)
        stack=[right]
        while stack:
            f=stack.pop()
            if f[:2]==('bin','*'):
                stack.extend(f[2:])
            else:
                p,q=algebra(f,k,l,h,False)
                require(q==[1])
                nonzero(p,l,h)
                b=times(b,p)
        return a,b
    if op=='^':
        require(right[0]=='num')
        return power(a,integer(right)),power(b,integer(right))
    c,d=algebra(right,k,l,h,division)
    if op=='*':
        return times(a,c),times(b,d)
    require(op in ('+','-'))
    return plus(times(a,d),times(b,c),1 if op=='+' else -1),times(b,d)


def polynomial(t,k,l,h,division=True):
    a,b=algebra(t,k,l,h,division)
    require(len(b)==1 and b[0]!=0)
    if b == [1]:
        return [bounded(x) for x in a]
    return [bounded(F(x)/b[0]) for x in a]


def floor_total(n,m,a,b):
    """Column heights by transposing rows. Signed slopes via Euclidean division."""
    q,a=divmod(a,m)
    r,b=divmod(b,m)
    base=q*n*(n-1)//2+r*n
    height=(a*(n-1)+b)//m
    if height==0:
        return base
    # sum over y=1..height of n-ceil((m*y-b)/a)
    return base+n*height-floor_total(height,a,m,m-b+a-1)


def grid(t,k,l,h,agg,step):
    limit=0
    if agg=='count':
        require(t[0]=='cmp')
        action=t[1][0]
        t,other=t[2]
        limit=integer(other)
    else:
        require(t[0]=='call')
        action=t[1]
    if t[:2]==('call','floor'):
        require(agg=='sum' and len(t[2])==1 and t[2][0][:2]==('bin','/'))
        x,mod=t[2][0][2:]
    else:
        require(t[:2]==('call','mod'))
        x,mod=t[2]
    m=integer(mod)
    require(m>0)
    p=polynomial(x,k,l,h)
    require(len(p)<=2 and all(x.denominator==1 for x in p))
    n=h-l+1
    a=int(p[1]) if len(p)>1 else 0
    b=int(p[0])+l*a
    require(step==['grid',*map(str,(n,m,a,b,action,limit))],'wrong affine parameters')
    total=floor_total(n,m,a,b)
    if action=='floor':
        return total
    if action=='mod':
        return n*(2*b+a*(n-1))//2-m*total

    def ge(z):
        z=min(m,max(0,z))
        return floor_total(n,m,a,b+m-z)-total
    first,last=ge(limit),ge(limit+1)
    return {'>=':first,'>':last,'<':n-first,'<=':n-last,
            '=':first-last,'!=':n-first+last}[action]


def orbit(t,k,l,h,step):
    require(t[:2]==('call','mod') and l>=1)
    base,mod=t[2]
    require(base[:2]==('bin','^') and base[3]==('name',k))
    m=integer(mod)
    r=integer(base[2])
    require(1<=m<=256)
    _,start,period=step
    require(type(start) is type(period) is int and start>=0 and period>0 and start+period<=m)
    # Prove the first repeat before restricting the doubling table to the
    # reachable states. Index i represents the residue r^(l+i) mod m.
    size=start+period
    vals=[pow(r,l,m)]
    for _ in range(size):
        vals.append((r*vals[-1])%m)
    repeat=vals.pop()
    require(repeat==vals[start] and len(set(vals))==size)
    # Sum independently by binary lifting. Only the last transition wraps.
    jump=list(range(1,size))+[start]
    sums=vals
    out,v,n=0,0,h-l+1
    while n:
        if n%2:
            out+=sums[v]
            v=jump[v]
        n//=2
        if n:
            sums=[a+sums[j] for a,j in zip(sums,jump)]
            jump=[jump[j] for j in jump]
    return out


def reduce_part(t,k,l,h,step):
    require(type(step) is list and step)
    n=h-l+1
    op=step[0]
    if op=='split':
        require(len(step)==3 and t[0]=='bin' and t[1] in ('+','-'))
        x=reduce_part(t[2],k,l,h,step[1])
        y=reduce_part(t[3],k,l,h,step[2])
        return bounded(x+y if t[1]=='+' else x-y)
    if op=='residues':
        require(t[:2]==('call','mod') and len(step)==2)
        x,m=t[2]
        m=integer(m)
        require(type(step[1]) is int and 1<=m==step[1]<=256)
        p=polynomial(x,k,l,h,False)
        require(all(c.denominator==1 for c in p))
        # Evaluate one full period by Horner's rule in Z/mZ.
        coeff=[int(c)%m for c in reversed(p)]
        period=[]
        for i in range(l%m,l%m+m):
            value=0
            for c in coeff:
                value=(value*i+c)%m
            period.append(value)
        return n//m*sum(period)+sum(period[:n%m])
    if op=='newton':
        require(len(step)==2 and type(step[1]) is list and 1<=len(step[1])<=13)
        # Reconstruct the polynomial in the global variable x, coefficient by coefficient.
        p=polynomial(t,k,l,h)
        coeffs=list(map(rational,step[1]))
        # For integer monomials the jth difference is divisible by j!.
        # Preserve the rational route otherwise. Both compare all coefficients.
        if all(c.denominator==1 and c.numerator % math.factorial(j)==0
               for j,c in enumerate(coeffs)):
            basis,body,total=[1],[0],0
            for j,c in enumerate(coeffs):
                scale=c.numerator//math.factorial(j)
                body=plus(body,times([scale],basis))
                total=bounded(total+c.numerator*math.comb(n,j+1))
                basis=times(basis,[-l-j,1])
            require(body==p,'incorrect polynomial identity')
            return total
        basis,body,total=[1],[0],F(0)
        for j,c in enumerate(coeffs):
            body=plus(body,times([c],basis))
            total=bounded(total+c*math.comb(n,j+1))
            basis=[F(x)/(j+1) for x in times(basis,[-l-j,1])]
        require(body==p,'incorrect polynomial identity')
        return total
    require(op=='shift' and len(step)==5)
    p,q,c=map(rational,step[1:4])
    j=step[4]
    require(p and type(j) is int and 1<=j<=32)
    if p.denominator==q.denominator==c.denominator==1:
        p,q,c=p.numerator,q.numerator,c.numerator
    nonzero([q,p],l,h+j)
    a,b=algebra(t,k,l,h)
    require(times(a,times([q,p],[q+p*j,p]))==times(b,[c*p*j]),'incorrect difference identity')
    return bounded(sum(F(c,p*(l+i)+q)-F(c,p*(h+1+i)+q) for i in range(j)))


def derive(t,steps):
    arg,var,x,n=t[2]
    require(var[0]=='name')
    x,n=integer(x),integer(n)
    require(2<=n<=64 and steps==[['jet',str(n)]])
    p=polynomial(arg,var[1],0,0,False)
    total=0
    for j in range(len(p)-1,n-1,-1):
        total=bounded(total*x+p[j]*math.perm(j,n))
    return total


def calculate(tree,steps):
    if tree[:2]==('call','deriv'):
        return derive(tree,steps)
    cursor=iter(steps)

    def evaluate(t):
        if t[0]=='comp':
            _,agg,body,gens,guard=t
            require(guard is None)
            ((k,(_,l,h)),)=gens
            l,h=integer(l),integer(h)
            require(l<=h)
            step=next(cursor,None)
            require(type(step) is list and step)
            if step[0]=='grid':
                v=grid(body,k,l,h,agg,step)
            else:
                require(agg=='sum')
                if step[0]=='orbit':
                    v=orbit(body,k,l,h,step)
                else:
                    v=reduce_part(body,k,l,h,step)
            return bounded(F(v))
        if t[0]!='bin':
            return F(integer(t))
        a,b=evaluate(t[2]),evaluate(t[3])
        if t[1]=='+':
            return bounded(a+b)
        if t[1]=='-':
            return bounded(a-b)
        if t[1]=='*':
            return bounded(a*b)
        require(t[1]=='/' and b)
        return bounded(a/b)
    answer=evaluate(tree)
    require(not list(cursor),'unused steps')
    return answer


def check_scope(row):
    require(type(row) is dict and 'k1' not in row and 'witness' not in row)
    # A scalar/count never certifies elimination, refutation or a translation.
    require(all(row.get(k,False) is False for k in
                ('elimination','refuted','interpretation_verified')), 'inconsistent result scope')


def verify(pair,row):
    check_scope(row)
    require('finite_receipt' in row and 'block_receipt' not in row)
    q,tree=pair
    require(row['q']==q and row['status']=='ANSWERED' and row['level']=='EXACT')
    require(row.get('option') is None and row.get('options') is None
            and row.get('option_values') is None, 'options on a scalar')
    proof=row['finite_receipt']
    require(type(proof) is dict and set(proof)=={'format','target','steps','value'})
    require(proof['target']==hashlib.sha256(repr(pair).encode()).hexdigest(),'wrong query')
    steps=proof['steps']
    require(type(steps) is list and 1<=len(steps)<=8 and all(type(t) is list and t for t in steps))
    version=2 if any(t[0] in ('jet','grid','orbit') for t in steps) else 1
    require(proof['format']==f'flk-finite/{version}')
    value=str(calculate(tree,steps))
    require(value==proof['value']==row['value']==row['answer']==row.get('comparison_value',value),'wrong result')
    return dict(q=q,answer=value,target=proof['target'],scope='original scalar only')


def unique(pairs):
    out=dict(pairs)
    require(len(pairs)==len(out),'duplicate key')
    return out


def reject(_):
    raise Rejected('nonfinite JSON')


def replay(text,lines):
    require(text.isascii())
    groups,todo=[],[]
    for raw in text.splitlines():
        if raw.strip():
            todo.append(raw.strip())
        if raw.strip()=='end':
            groups.append(todo)
            todo=[]
    rows=lines.splitlines()
    require(not todo and 0<len(rows)==len(groups)<=512,'batch mismatch')
    out=[]
    seen=set()
    for source,line in zip(groups,rows):
        require(len(line)<=65536)
        row=json.loads(line,object_pairs_hook=unique,parse_constant=reject)
        require(type(row) is dict)
        if 'block_receipt' in row:
            check_scope(row)
            require('finite_receipt' not in row)
            result=blocks.check(source,row,require)
        else:
            pair,=parse('\n'.join(source))
            result=verify(pair,row)
        require(result['q'] not in seen,'duplicate input')
        seen.add(result['q'])
        out.append(result)
    return out


def read(path,limit):
    with open(path,'rb') as f:
        b=f.read(limit+1)
    require(len(b)<=limit,'file too large')
    return b.decode('utf8')


def main():
    try:
        require(len(sys.argv)==3,'usage: k2.py original.flk results.jsonl')
        rows=replay(read(sys.argv[1],1048576),read(sys.argv[2],8388608))
        print(json.dumps(dict(verdict='ACCEPT',results=rows),separators=(',',':')))
    except (Rejected,ArithmeticError,KeyError,TypeError,ValueError,IndexError,RecursionError,OSError) as e:
        print(json.dumps(dict(verdict='NO_ACCEPT',detail=str(e)[:150])))
        return 1
    return 0


if __name__=='__main__':
    sys.exit(main())
