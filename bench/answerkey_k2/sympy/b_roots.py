from common import *
S3 = mp.sqrt(3)
# Q3
p = T(9) - T(17)**2
r = [t for t in roots(p, -1, 1) if abs(1+ev(T(17),t)) > 1e-30 and abs(ev(T(17),t)) > 1e-30]
out(3, len(r), [mp.nstr(t,5) for t in r if abs(abs(t)-1)<1e-3])
# Q5
Pp = P((x**4-5*x**2+3)**2*(x**5-5*x**3+4*x+1)).diff()
s = Pp.sqf_part()
out(5, s.count_roots(R(-103,50), 2) - (1 if s.eval(2)==0 else 0), s.eval(R(-103,50))==0)
# Q11
p = (10**18*(T(23)-1) + P(7*x**3-4*x+1)).sqf_part()
out(11, p.count_roots(R(-97,100), 1))
# Q17
u = x**3-3*x+2
p = P((1+u)**32-16*(1+u**2)**16+32*(1-u)**16-17).sqf_part()
out(17, p.count_roots(-2,2) - (1 if p.eval(2)==0 else 0), 'deg', p.degree())
# Q23
a, b = P(1), P(x-2)
for n in range(2, 49):
    a, b = b, P(x-2*n)*b - n*(n-1)*a
p = (b - 49*a).sqf_part()
hi = R(6780031103, 10**8)
out(23, p.count_roots(R(1,10), hi), 'all real', p.count_roots(), p.degree(), [mp.nstr(t,14) for t in roots(p, 66, 75)], p.eval(0))
# Q34
p = (T(15)+T(9)-T(6)-1).sqf_part()
rr = roots(p, -S3/2, S3/2)
out(34, len(rr), [mp.nstr(t,20) for t in rr], 'ends', ev(p,-S3/2), ev(p,S3/2))
# Q40
u = x**3-3*x+1
p = P(u**18 - 2*(1000*u-1)**2).sqf_part()
out(40, p.count_roots(-2,2), p.degree())
# Q45
F = P((x**5-5*x**3+5*x-1)**2*(x**6-6*x**4+9*x**2-2)*(x-1))
rr = roots(F, -2, 2)
pts = sorted(set([mp.mpf(-2), mp.mpf(2)] + rr))
seq = []  # alternate point / open interval membership
for i, t in enumerate(pts):
    seq.append(True if any(abs(t-z)<1e-30 for z in rr) else ev(F,t) > 0)
    if i+1 < len(pts): seq.append(ev(F,(t+pts[i+1])/2) > 0)
out(45, sum(1 for i, v in enumerate(seq) if v and (i == 0 or not seq[i-1])), len(rr), [mp.nstr(t,6) for t in rr])
# Q16
pp, q = P(x**4-6*x**2+1), P(x**3-3*x+1)
cands = []
for e in (pp-q, pp*q-1):
    cands += roots(e, -5, 5)
good = []
for t in sorted(cands):
    a_, b_ = ev(pp,t), ev(q,t)
    if a_ > 1e-30 and b_ > 1e-30 and abs(a_-1) > 1e-30 and abs(b_-1) > 1e-30 and not any(abs(t-g)<1e-30 for g in good): good.append(t)
out(16, len(good), [mp.nstr(t,8) for t in good])
# Q21: 2 sin^2 9x = cos 12x, cos9x != 0
f = lambda t: mp.sin(18*t)*mp.tan(9*t)-mp.cos(12*t)
p = P(1) - T(18) - T(12)   # in c = cos x : 2 sin^2 9x - cos 12x
rr = [c for c in roots(p, -1, 1) if abs(ev(T(9),c)) > 1e-30]
out(21, len(rr), max(abs(f(mp.acos(c))) for c in rr))
# Q32
p = T(6) - P(x)
rr = [c for c in roots(p, -1, 1) if abs(ev(T(12),c)-1) > 1e-30]
out(32, len(rr), [mp.nstr(c,8) for c in rr])
# Q43
pw = P(x**4-4*x**2+3); A = P(x**3-3*x+2); B = P(x**3-4*x+1)
cands = roots(pw-1, -4, 4) + roots(B*B - A, -4, 4) + roots(A, -4, 4)
good = []
for t in cands:
    a_, pv, bv = ev(A,t), ev(pw,t), ev(B,t)
    if a_ > -1e-30 and pv > 1e-30 and (abs(pv-1) < 1e-30 or abs(mp.sqrt(max(a_,0))-bv) < 1e-20) and not any(abs(t-g)<1e-20 for g in good): good.append(t)
out(43, len(good), [mp.nstr(t,10) for t in sorted(good)])
# Q50
p_, q_, r_ = P(x**4-5*x**2+4), P(x**3-4*x), P(2*x**3+x**2-5*x-2)
good = []
for e in (p_*r_-q_*q_, p_*r_+q_*q_):
    for t in roots(e, -5, 5):
        if min(abs(ev(p_,t)), abs(ev(q_,t)), abs(ev(r_,t))) > 1e-30 and not any(abs(t-g)<1e-30 for g in good): good.append(t)
out(50, mp.nstr(mp.fsum(good), 20), len(good), [mp.nstr(t,8) for t in sorted(good)])
# Q7
y = x**3-3*x+1; a_ = x**2-2*x-1; b_ = x**4+2*x**3-3*x**2-2*x+8
good = []
for t in roots(P((y**2-a_)**2-b_), -4, 4):
    inner = mp.sqrt(ev(P(b_),t)); v = ev(P(a_),t)+inner
    if v >= 0 and abs(mp.sqrt(v)-ev(P(y),t)) < 1e-30: good.append(t)
out(7, mp.nstr(mp.fsum(good), 20), [mp.nstr(t,14) for t in good])
# Q25
A, B, C = P(x**3-7*x+6), P(x**3-4*x), P(x**2-4)
good = []
for sa in (1,-1):
    for sb in (1,-1):
        e = (C*C - sa*A - sb*B)**2 - 4*sa*sb*A*B
        for t in roots(e, -6, 6):
            v = mp.sqrt(abs(ev(A,t)))+mp.sqrt(abs(ev(B,t)))-abs(ev(C,t))
            if abs(v) < 1e-18 and not any(abs(t-g)<1e-18 for g in good): good.append(t)
out(25, len(good), [mp.nstr(t,8) for t in sorted(good)])
# Q37
a_, b_, c_ = 1+T(13), 1-T(9), P(1+2*x)
good = []
for t in roots((c_*c_-a_-b_)**2 - 4*a_*b_, -1, 1):
    v = mp.sqrt(max(ev(a_,t),0))+mp.sqrt(max(ev(b_,t),0))-ev(c_,t)
    if abs(v) < 1e-18: good.append(t)
out(37, len(good), [mp.nstr(t,12) for t in good])
# Q49
ks = [7,13,19,31,37,52]
from fractions import Fraction as Fr
cand = {Fr(0), Fr(1,2)}
for i in ks:
    for j in ks:
        for d in (i+j, abs(i-j)):
            if d: cand |= {Fr(m,d) for m in range(0, d//2+1)}
nd = lambda t: min(t % 1, 1 - t % 1)
best = max(cand, key=lambda t: min(nd(k*t) for k in ks))
out(49, min(nd(k*best) for k in ks), 'at', best)
