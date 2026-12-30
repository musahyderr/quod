from common import *
def show(q, lst): out(q, [mp.nstr(t,16) for t in lst])
def crit(p, lo, hi): return [mp.mpf(lo), mp.mpf(hi)] + roots(p.diff(), mp.mpf(lo), mp.mpf(hi))
# lists for Q5, Q11
s = P((x**4-5*x**2+3)**2*(x**5-5*x**3+4*x+1)).diff().sqf_part()
show(5, roots(s, mp.mpf('-2.06'), 2))
# Q2
a, b, c = T(13), T(7), P(R(1,3)); k = R(137,100)
cands = [mp.mpf(-1), mp.mpf(1)] + roots(b-c, -1, 1) + roots((a-k*(b-c)).diff(), -1, 1) + roots((a+k*(b-c)).diff(), -1, 1)
out(2, mp.nstr(max(ev(a,t)-mpv(k)*abs(ev(b,t)-mp.mpf(1)/3) for t in cands), 18))
# Q15
t8, g = T(8), (T(9)-R(1,5))**2 + (P(x)-R(1,4))**2*R(1,300)
pieces = [g + t8**2, g, g + (t8-R(1,2))**2]
cands = [mp.mpf(-1), mp.mpf(1)] + roots(t8, -1, 1) + roots(t8-R(1,2), -1, 1)
for f in pieces: cands += roots(f.diff(), -1, 1)
def F(t):
    v = ev(t8,t); y = min(max(v,0), mp.mpf('0.5'))
    return (y-v)**2 + ev(g,t)
m = min(cands, key=F); out(15, mp.nstr(F(m),18), 'x', mp.nstr(m,12))
# Q19
num, den = P((x**3-3*x+1)**2), P(1+x**2)
d = P(R(1,10**7))*den*den - (num.diff()*den - num*den.diff())
cands = [mp.mpf(-2), mp.mpf('1.52')] + roots(d, -2, mp.mpf('1.52'))
F = lambda t: t/10**7 - ev(num,t)/ev(den,t)
m = max(cands, key=F); out(19, mp.nstr(F(m),18), 'x', mp.nstr(m,14), mp.nstr(F(m),40))
show('19 vals', [F(t) for t in sorted(cands)]); show('19 xs', sorted(cands))
# Q27
f = P(2) + T(19) + T(11)
cands = [mp.mpf(-1), mp.mpf(1)] + roots(f.diff()*10 - f, -1, 1)
F = lambda t: mp.exp(-t/10)*ev(f,t)
m = max(cands, key=F); out(27, mp.nstr(F(m),18), 'x', mp.nstr(m,12))
# Q31
gs = [P(1+100*(x-a)**2) for a in (-3,-1,1,3)]
G = gs[0]*gs[1]*gs[2]*gs[3]
w = [1000,999,999,1000]
N = P(x)
for i in range(4):
    pr = P(w[i])
    for j in range(4):
        if j != i: pr = pr*gs[j]
    N = N + pr
F = lambda t: ev(N,t)/ev(G,t)
cands = [mp.mpf(-4), mp.mpf(4)] + roots(N.diff()*G - N*G.diff(), -4, 4)
top = sorted(cands, key=F, reverse=True)[:4]
out(31, [(mp.nstr(t,18), mp.nstr(F(t),25)) for t in top])
# Q38
f = T(17) - R(1,10**8)*(P(x)-R(41,100))**2
cands = crit(f, mp.mpf('-0.96'), mp.mpf('0.96'))
top = sorted(cands, key=lambda t: ev(f,t), reverse=True)[:4]
out(38, [(mp.nstr(t,18), mp.nstr(ev(f,t),30)) for t in top])
# Q44
f = T(19) + P(31*x+7*x**2)*R(1,10**6)
cands = crit(f, mp.mpf('-0.95'), mp.mpf('0.94581725'))
top = sorted(cands, key=lambda t: ev(f,t), reverse=True)[:4]
out(44, [(mp.nstr(t,18), mp.nstr(ev(f,t),22)) for t in top])
# Q10
pts = sorted({R(m,n) for n in (17,29,43,61) for m in range(1,n+1)})
def fr(t): return t - (t.p//t.q)
def left(t):
    tot = -t*t
    for c, n in ((3,17),(-4,29),(5,43),(-2,61)):
        v = n*t; fp = fr(v)
        tot += c*(fp if fp != 0 else 1)
    return tot
def at(t): return -t*t + sum(c*fr(n*t) for c,n in ((3,17),(-4,29),(5,43),(-2,61)))
m = max(pts, key=left); mz = max([R(0)]+pts[:-1], key=at)
out(10, left(m), 'at', m, 'best attained at breakpoints', at(mz), left(m) > at(mz))
# comparisons
mp.mp.dps = 200
def cmp(q, l, r): out(q, '<' if l < r else '>' if l > r else '=', mp.nstr(l-r, 8), 'rel', mp.nstr((l-r)/r, 8))
n = 800
cmp(4, mp.mpf(16)**n/(mp.pi*mp.binomial(2*n,n)**2), n+mp.mpf(1)/4+mp.mpf(1)/(32*n)-mp.mpf(1)/(128*n**2)-mp.mpf(5)/(2048*n**3))
cmp(9, mp.mpf(57278318938786)/256703615955295, mp.exp(-mp.mpf(3)/2))
cmp(14, 9881527843552324*mp.log(2), 6234549927241963*mp.log(3))
cmp(22, mp.mpf(417124697663)/284665061781, mp.cbrt(mp.sqrt(2)+mp.sqrt(3)))
cmp(29, mp.fsum(1/(5+4*mp.cos(2*mp.pi*k/81)) for k in range(81)), mp.mpf(27))
cmp(35, mp.mpf(400897174516048314119)/137894717593360, 2**22*mp.log(2))
al = mp.findroot(lambda t: t**3-2*t**2-t-1, mp.mpf('2.55'))
cmp(42, al**97, mp.mpf(2408806486974621065081095052377853760947))
cmp(47, 998031704696258*mp.atan(mp.mpf(1)/7), 1562077382518603*mp.atan(mp.mpf(1)/11))
# Q13
from sympy import Matrix
AB,AC,AD,BC,BD,CD = 522,179,1252,1209,193,2088
ip = lambda p,q,pq: R(p+q-pq,2)
M = Matrix([[AB, ip(AB,AC,BC), ip(AB,AD,BD)],[ip(AB,AC,BC), AC, ip(AC,AD,CD)],[ip(AB,AD,BD), ip(AC,AD,CD), AD]])
out(13, 'minors', M[0,0], M[:2,:2].det(), M.det(), 'h2', M.det()/M[:2,:2].det())
# Q26
data = [(-5,63278),(-3,2062),(-1,230),(0,223),(2,677),(4,2195),(6,44281),(7,140343)]
from sympy import interpolate
p7 = interpolate(data[:7], x); out(26, p7.subs(x,7), 'p9', p7.subs(x,9), P(p7).degree(), p7)
# Q28
f = P(x**7-9*x**5+13*x**3-3*x+1); N_ = 10**14
rr = roots(f, -3, 3); mp.mp.dps = 80
pts = [-3*N_] ; tot = 0
sign = lambda k: sum(c*k**i*N_**(7-i) for i, c in enumerate(reversed([int(v) for v in f.all_coeffs()])))
bounds = [-3*N_] + [int(mp.floor(r*N_))+1 for r in rr] + [3*N_+1]
for lo, hi in zip(bounds, bounds[1:]):
    if lo < hi and sign(lo) < 0:
        assert sign(hi-1) < 0; tot += hi-lo
out(28, tot, len(rr), [sign(b) == 0 for b in bounds])
# Q33
m = [1] + [R(v,40) for v in (51,775,1353,22699,59481,732834)]
H = Matrix(4,4,lambda i,j: m[i+j])
out(33, 'minors', [H[:k,:k].det() for k in range(1,5)], 'var', m[6]-m[3]**2)
# Q48 without distinct rows, for reference
