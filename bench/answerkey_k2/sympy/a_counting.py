from itertools import combinations, product
from collections import Counter, defaultdict
from functools import lru_cache
from math import comb, gcd, factorial
from common import out

# Q1
def q1():
    c = 0
    for g in combinations(range(32), 7):
        s = set(g)
        if any((e+1) % 32 in s for e in g) or sum(g) % 13 != 6: continue
        if sum(1 for e in g if (e+4) % 32 in s) == 2: c += 1
    out(1, c)
q1()
# Q6
d = [15,15,15,14,14,13,13,13,11,11,10,10,9,4,4,3,2,2]
eg = all(sum(d[:k]) <= k*(k-1)+sum(min(v,k) for v in d[k:]) for k in range(1,19))
out(6, 'graphical', eg, sum(d) % 2, sum(comb(v,2) for v in d))
# Q8
c = 0
for a in range(-600, 601):
    for b in range(-600, 601):
        if 0 < 2*a*a+3*a*b+5*b*b <= 125000 and -a < 2*b <= 5*a and (3*a-5*b-4) % 17 == 0 and gcd(a,b) == 1: c += 1
out(8, c)
# Q12: cycle containing smallest remaining element
def q12():
    n = 23
    def count(sizes_left, k, ev):
        @lru_cache(None)
        def f(m, k, ev):
            if m == 0: return int(k == 0 and ev == 0)
            if k <= 0: return 0
            return sum(comb(m-1, L-1)*factorial(L-1)*f(m-L, k-1, ev-(L % 2 == 0)) for L in range(2, 9) if L <= m and ev-(L % 2 == 0) >= 0)
        return f(sizes_left, k, ev)
    total = count(23, 5, 2)
    same = sum(comb(21, L-2)*factorial(L-1)*count(23-L, 4, 2-(L % 2 == 0)) for L in range(2, 9))
    out(12, total-same)
q12()
# Q18
def q18():
    seen = set(); 
    for g in product(range(1,5), repeat=8):
        if sum(g) != 16 or g.count(3) != 2: continue
        s = ''.join('1'+'0'*k for k in g)
        rots = [s[i:]+s[:i] for i in range(24)]
        if len(set(rots)) < 24: continue
        seen.add(min(rots + [r[::-1] for r in rots]))
    out(18, len(seen))
q18()
# Q20
sols = [m for m in range(1, 143*17*3+5) if any(m % 143 == s % 143 for s in (136,-136)) and any(m % 221 == s % 221 for s in (110,-110)) and any(m % 187 == s % 187 for s in (161,-161))]
out(20, sols[:4], 'lcm', 11*13*17)
# Q24 meet in the middle
def q24():
    def seqs(first_nonzero):
        s = [(v,) for v in range(1 if first_nonzero else 0, 10)]
        for _ in range(4):
            s = [t+(v,) for t in s for v in range(10) if abs(v-t[-1]) >= 2]
        return s
    A = defaultdict(Counter)
    for t in seqs(True):
        m = 0
        for v in t: m |= 1 << v
        A[(sum(t), int(''.join(map(str,t)))*10**5 % 37, t[-1])][m] += 1
    tot = 0
    for t in seqs(False):
        m = 0
        for v in t: m |= 1 << v
        s = 44-sum(t); r = -int(''.join(map(str,t))) % 37
        for last in range(10):
            if abs(last-t[0]) < 2: continue
            for mm, n in A.get((s, r, last), {}).items():
                if bin(mm | m).count('1') == 7: tot += n
    out(24, tot)
q24()
# Q30
def q30():
    @lru_cache(None)
    def f(last, k, s, sq, odd):
        if k == 8: return int(s == 148 and sq == 7 and odd == 4)
        r = 0
        for a in range(last+2 if k else 1, 38):
            if s+a > 148 or odd+(a & 1) > 4: 
                continue
            r += f(a, k+1, s+a, (sq+a*a) % 11, odd+(a & 1))
        return r
    out(30, f(-1, 0, 0, 0, 0))
q30()
# Q36
c = 0
for b in range(1, 1701):
    for a in range(1, b):
        if 41*b <= 112*a and 98*a < 37*b and (a+b) % 9 == 0 and (a % 5 == 0 or b % 7 == 0) and gcd(a,b) == 1: c += 1
out(36, c)
# Q39
t = 225-(137+171+163-96-108-103)
out(39, 'triple', t, 'regions', 137-96-103+t, 171-96-108+t, 163-108-103+t, 96-t,108-t,103-t)
# Q41
st = Counter({(0,0,0,0):1})
for i in range(42):
    nx = Counter()
    for (h, lo, hi, m), n in st.items():
        for e in (1,-1):
            k = h+e
            if k < -3 or k > 5: continue
            a, b = lo+(k == -3), hi+(k == 5)
            if a > 1 or b > 2: continue
            nx[(k, a, b, (m+k) % 7)] += n
    st = nx
out(41, st[(0,1,2,4)])
# Q46 does a solution exist?
def q46():
    out(46, 'newton e3', (24**3-3*24*486+2*2448)//6)
    vals = range(-14, 15)
    from itertools import combinations_with_replacement as cw
    H = defaultdict(list)
    for t in cw(vals, 6):
        k = (sum(t), sum(v*v for v in t), sum(v**3 for v in t), sum(v**4 for v in t))
        H[k].append(t)
    for k, l in H.items():
        o = (24-k[0], 486-k[1], 2448-k[2], 39996-k[3])
        if o in H:
            out(46, 'witness', l[0]+H[o][0]); return
    out(46, 'NO integer solution')
q46()
# Q48
rows = [r for r in product(range(4), repeat=4) if sum(r) == 6]
rs = set(rows); c = 0
for a, b, cc in product(rows, repeat=3):
    d_ = tuple(6-a[i]-b[i]-cc[i] for i in range(4))
    if d_ not in rs: continue
    M = (a,b,cc,d_)
    if len(set(M)) < 4 or sum(M[i][i] for i in range(4)) != 6 or sum(M[i][3-i] for i in range(4)) != 6: continue
    if sum(r.count(0) for r in M) == 4: c += 1
out(48, c)
