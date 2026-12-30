"""Checks against a separately parsed original. Invoke at the root with -IB."""
import copy,hashlib,json,math,random,sys
from pathlib import Path
from fractions import Fraction as F
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
from quod import program,plan
sys.path.insert(0,str(root/'experimental/k2'))
import k2

positive=negative=0
def passing(e,expected,option=''):
    global positive
    text='question q\nanswer '+e+'\n'+option+'\nend\n'
    s,qs=program.parse_program(text)
    row=plan.run_question(qs[0],s)
    out=k2.replay(text,json.dumps(row))
    assert out[0].get('value',out[0]['answer'])==str(expected),(text,out,expected)
    positive+=1
    return text,row

def reject(text,row):
    global negative
    try:
        k2.replay(text,row if isinstance(row,str) else json.dumps(row))
    except (k2.Rejected,ValueError,TypeError,KeyError,IndexError,ArithmeticError,RecursionError):
        negative+=1
        return
    raise AssertionError((text,row))

def damage(text,row):
    key='finite_receipt' if 'finite_receipt' in row else 'block_receipt'
    r=row[key]
    for field,bad in (('answer','0/0'),('value','00'),('q','new'),('level','TESTED'),
                      ('elimination',True),('status','TIMEOUT'),('k1',{}),('option',True)):
        reject(text,dict(row,**{field:bad}))
    for patch in [dict(target=''),dict(unknown=1),dict(value='-0'),dict(format='flk-finite/9')]:
        reject(text,dict(row,**{key: dict(r,**patch)}))
    reject(text+'\n'+text,json.dumps(row)+'\n'+json.dumps(row))
    reject(text,json.dumps(row).replace('{','{"q":"q",',1))
    reject(text.replace('answer','given 1=1\nanswer'),row)
    if key=='block_receipt':
        reject(text,dict(row,option_values=['3']))
        reject(text,dict(row,block_receipt=dict(r,m=True)))
        reject(text.replace('not together','together'),row)
        return
    for steps in ([],r['steps']*2,[['newton',[]]],[['grid']],[['jet',0]]):
        reject(text,dict(row,finite_receipt=dict(r,steps=steps)))
    bad=copy.deepcopy(row)
    bad[key]['steps'][0][-1]=False
    reject(text,bad)
    wrong=str(F(row['answer'])+1)
    bad=copy.deepcopy(row)
    bad.update(value=wrong,answer=wrong,comparison_value=wrong)
    bad[key]['value']=wrong
    reject(text,bad)


rng=random.Random(24053)
for i in range(24):
    lo,hi=rng.randint(-500,-1),rng.randint(2000,2800)
    a,b,m=rng.randint(-50,50),rng.randint(-90,90),rng.randint(1,99)
    expr=f'({a}*j+({b}))'
    r=range(lo,hi+1)
    for text,exp in [
        (f'sum(floor({expr}/{m}) for j in {lo}..{hi})',sum((a*j+b)//m for j in r)),
        (f'sum(mod({expr},{m}) for j in {lo}..{hi})',sum((a*j+b)%m for j in r)),
        (f'count(mod({expr},{m})!={b} for j in {lo}..{hi})',sum((a*j+b)%m!=b for j in r)),
        (f'sum(mod(({a})^j,{m}) for j in 1..{hi})',sum(pow(a,j,m) for j in range(1,hi+1))),
        (f'sum(mod(j^3+{b},{m}) for j in {lo}..{hi})',sum((j**3+b)%m for j in r)),
        (f'sum({a}*j^3+j^2-{b} for j in {lo}..{hi})',sum(a*j**3+j**2-b for j in r)),
        (f'deriv((x+{b})^9,x,{a},4)',math.perm(9,4)*(a+b)**5)]:
        pair=passing(text,exp)
        if i==0:
            damage(*pair)
pair=passing('sum(1/(j*(j+1)) for j in 1..1200)',F(1200,1201))
damage(*pair)
for new in ['1/(j*(j+1))+0/(j-1000)','(j-20)/((j-20)*j*(j+1))',
            '1/(j*(j+1))+(j-1)*(j-2)*(j-3)*(j-4)*(j-5)',
            '1/(j*(j+1))+0/(j-j)']:
    text=pair[0].replace('1/(j*(j+1))',new)
    row=copy.deepcopy(pair[1])
    row['finite_receipt']['target']=hashlib.sha256(repr(k2.parse(text)[0]).encode()).hexdigest()
    reject(text,row)
pair=passing('count(p for p in permutations(1..6) if not together(p, [1,2]))',
             480,'options 1 | 480 | 8')
damage(*pair)
reject(pair[0].replace('1 |','480 |'),pair[1])
reject(pair[0].replace('[1,2]','[1,1]'),pair[1])
reject(pair[0],json.dumps(pair[1])+'\n{}')
print(json.dumps(dict(accepted=positive,rejected=negative,seed=24053)))
