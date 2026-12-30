import mpmath as mp
mp.mp.dps = 80
T = lambda n,x: mp.cos(n*mp.acos(x))
# Q11: independent sign-change scan in theta, x = cos(theta)
def f(t):
    c = mp.cos(t); return mp.mpf(10)**18*(mp.cos(23*t)-1) + 7*c**3-4*c+1
a = mp.acos(mp.mpf('-0.97')); n = 2000
g = [a*i/n for i in range(n+1)]
# add points close to each tangency of cos(23t)=1
for k in range(12):
    t0 = 2*mp.pi*k/23
    g += [t0 + s*mp.mpf(10)**(-e) for e in range(6,14) for s in (1,-1)] + [t0]
    g += [t0 + mp.mpf(j)*mp.mpf(10)**-11 for j in range(-300,301)]
g = sorted({t for t in g if 0 <= t <= a})
v = [f(t) for t in g]
print('Q11 sign changes', sum(1 for i in range(len(v)-1) if v[i]*v[i+1] < 0), 'exact zeros', sum(1 for z in v if z == 0), flush=True)
# Q38: Newton on the derivative
F = lambda x: T(17,x) - mp.mpf(10)**-8*(x-mp.mpf('0.41'))**2
r = mp.findroot(lambda x: mp.diff(F,x), mp.cos(6*mp.pi/17*1))
for k in range(1,9):
    s = mp.findroot(lambda x: mp.diff(F,x), mp.cos(2*mp.pi*k/17))
    print('Q38', k, mp.nstr(s,20), mp.nstr(F(s),30))
