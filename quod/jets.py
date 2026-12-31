"""Bounded exact arithmetic for polynomial derivatives at one integer point."""
from fractions import Fraction as F
from math import factorial
from .finite_math import need, checked, literal

def _integer(e):
    value = literal(e)
    need(value.denominator == 1)
    return int(value)


def parameters(e):
    need(e[:2] == ('call','deriv') and len(e[2]) == 4)
    tree, name, at, order = e[2]
    need(name[0]=='name' and name[1] not in ('pi','inf','i','e','true','false'))
    n = _integer(order)
    need(2 <= n <= 64)
    return tree, name[1], _integer(at), n


def coefficients(tree, name, at, n):
    # Work modulo z^(n+1) at x=at+z. Shared subtrees use a per-query cache.
    memo = {}
    def mul(a,b):
        out = [0]*min(len(a)+len(b)-1,n+1)
        for i,x in enumerate(a):
            for j in range(min(len(b),len(out)-i)):
                out[i+j] = checked(out[i+j]+x*b[j])
        return out

    def visit(e):
        if e in memo:
            return memo[e]
        if e[0]=='num':
            out = [_integer(e)]
        elif e[0]=='name':
            need(e[1]==name)
            out = [at,1]
        elif e[0]=='neg':
            out = [-v for v in visit(e[1])]
        else:
            need(e[0]=='bin' and e[1] in ('+','-','*','^'))
            _,op,l,r = e
            a = visit(l)
            if op == '^':
                need(r[0]=='num' and 1 <= r[1] <= 128)
                power,out = _integer(r),[1]
                while power:
                    if power & 1:
                        out = mul(out,a)
                    power >>= 1
                    if power:
                        a = mul(a,a)
            else:
                b = visit(r)
                if op == '*':
                    out = mul(a,b)
                else:
                    out = a + [0]*max(0,len(b)-len(a))
                    for j,x in enumerate(b):
                        out[j] = checked(out[j]+(x if op=='+' else -x))
        memo[e] = out
        return out
    return visit(tree)


def solve(args):
    c = coefficients(*args)
    n = args[-1]
    return checked(F(factorial(n)*c[n] if len(c)>n else 0))
