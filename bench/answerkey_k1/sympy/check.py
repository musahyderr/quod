"""Independent check of the K1 questions. Uses only SymPy and the standard library."""
from itertools import combinations, permutations, product
from fractions import Fraction as Fr
from math import comb, factorial, gcd
from sympy import (symbols, Symbol, solve, sqrt, Rational as R, log, exp, sin, limit, integrate,
                   diff, simplify, nsimplify, I, pi, arg, expand, Abs, N, div, divisor_count,
                   oo, Function, idiff, E, Integral, radsimp, atan2, acos, cos)

t, x, y, z, a, b, k = symbols('t x y z a b k')


def show(q, v):
    print(q, v, flush=True)


# Algebra
r = solve(t**2 - 7*t + 9, t)
show(1, radsimp(sum(1/s**2 for s in r)).simplify())
show(2, [n for n in range(10, 100) if int(str(n)[::-1]) - n == 27 and sum(int(c)**2 for c in str(n)) == 89])
show(3, (solve(sqrt(9*x - 17) - (x - 3), x), solve(x**2 - 15*x + 26, x)))
a1, d = symbols('a1 d')
s = solve([sum(a1 + (i - 1)*d for i in range(3, 10)) - 98, a1 + 10*d - 29], [a1, d])
show(4, sum(s[a1] + i*s[d] for i in range(20)))
p, q = symbols('p q')
show(5, solve([2*p + q - 7, -3*p + q + 8], [p, q]))
show(6, (solve(diff(3*x + 48/x, x), x), [(3*x + 48/x).subs(x, v) for v in solve(diff(3*x + 48/x, x), x)]))
show(7, solve(x**3 - 4*x**2 - 5*x + 20, x))
good = []
for kk in range(1, 15):
    rs = solve(x**2 - (kk + 2)*x + 2*kk, x)
    if len(set(rs)) == 2 and all(v > 0 for v in rs):
        good.append(kk)
show(8, (len(good), good))
u, v = symbols('u v')  # u=f(3), v=f(1/3)
show(9, solve([u + 2*v - 13, v + 2*u - 5], [u, v]))

# Calculus
X = Symbol('X', positive=True)
f = X**2*log(X)
show(10, simplify(E - f.subs(X, E)/diff(f, X).subs(X, E)))
show(11, limit((sin(5*x) - 5*sin(x))/x**3, x, 0))
vel = (t - 1)*(t - 4)
show(12, abs(integrate(vel, (t, 0, 1))) + abs(integrate(vel, (t, 1, 4))) + abs(integrate(vel, (t, 4, 5))))
w = Symbol('w', positive=True)  # w=e^x
show(13, integrate(1/(2 + w)**2, (w, 1, 3)))
eq = x**2 + x*y + 2*y**2 - 8
show(14, (eq.subs({x: 2, y: 1}), simplify(idiff(eq, y, x, 2).subs({x: 2, y: 1}))))
crit = [c for c in solve(diff(2*x*(12 - x**2), x), x) if c > 0]
show(15, [2*c*(12 - c**2) for c in crit])
show(16, (diff(Integral(sqrt(1 + t**2), (t, x, x**2)), x).doit().subs(x, 2)))
g = x**3 - 3*x + 5
show(17, g.subs(x, 2) + (-1/diff(g, x).subs(x, 2))*(0 - 2))
show(18, simplify(integrate(x*exp(x), (x, 0, 2))/2))

# Counting
show(19, sum(1 for c in combinations(range(7), 3) if all(j - i > 1 for i, j in zip(c, c[1:])))*factorial(3)*factorial(4))
show(20, sum(1 for n in range(1000, 10000) if str(n).count('7') == 2))


def paths(avoid):
    dp = {}
    for i in range(7):
        for j in range(6):
            if (i, j) in avoid:
                dp[i, j] = 0
            elif (i, j) == (0, 0):
                dp[i, j] = 1
            else:
                dp[i, j] = dp.get((i - 1, j), 0) + dp.get((i, j - 1), 0)
    return dp[6, 5]


show(21, paths({(2, 2), (4, 3)}))
show(22, sum(1 for c in combinations(range(10), 3) if all(j - i > 1 for i, j in zip(c, c[1:])) and (0 in c or 9 in c)))
words = set(permutations('BALLOON'))
show(23, sum(1 for s_ in words if abs([i for i, c in enumerate(s_) if c == 'L'][1] - [i for i, c in enumerate(s_) if c == 'L'][0]) == 3))
show(24, sum(1 for c in combinations(range(11), 4) if sum(i >= 6 for i in c) >= 2))


def cross(p_, q_):
    a_, b_ = p_
    c_, d_ = q_
    if len({a_, b_, c_, d_}) < 4:
        return False
    return (a_ < c_ < b_) != (a_ < d_ < b_)


diags = [(i, j) for i, j in combinations(range(12), 2) if j - i not in (1, 11)]
show(25, sum(1 for p_, q_ in combinations(diags, 2) if cross(p_, q_)))
show(26, sum(1 for c in combinations(range(1, 24), 3) if sum(c) == 24))
show(27, sum(1 for perm in permutations(range(1, 8)) if (perm.index(1) not in (0, 6))))  # Jo=0 fixed, Sam=1

# Probability
ev = [(i, j) for i in range(1, 7) for j in range(1, 7) if i*j % 2 == 0]
show(28, Fr(sum(i + j >= 9 for i, j in ev), len(ev)))
pouch = 'GGGGSSSCC'
dr = list(combinations(range(9), 3))
show(29, Fr(sum(len({pouch[i] for i in c}) == 2 for c in dr), len(dr)))
P = symbols('P')
show(30, solve(P - (R(1, 6) + R(5, 6)*R(4, 6)*P), P))
pr = list(combinations(range(13), 2))
show(31, Fr(sum(j - i >= 5 for i, j in pr), len(pr)))
sides = [(c[s_], c[1 - s_]) for c in ('SS', 'SB', 'BB') for s_ in (0, 1)]
seen = [o for f_, o in sides if f_ == 'S']
show(32, Fr(seen.count('S'), len(seen)))
pp = [Fr(1, 2), Fr(2, 3), Fr(3, 4)]
dist = {}
for o in product((0, 1), repeat=3):
    pr_ = Fr(1)
    for bit, p_ in zip(o, pp):
        pr_ *= p_ if bit else 1 - p_
    dist[sum(o)] = dist.get(sum(o), 0) + pr_
show(33, dist[1]/(1 - dist[0]))
arr = list(combinations(range(9), 5))
tot = 0
for c in arr:
    s_ = ''.join('R' if i in c else 'B' for i in range(9))
    tot += 1 + sum(s_[i] != s_[i + 1] for i in range(8))
show(34, Fr(tot, len(arr)))
pR = Fr(3, 5)*Fr(2, 6)
pB = Fr(2, 5)*Fr(1, 6)
show(35, pR/(pR + pB))

# Geometry
show(36, 2*pi*sqrt(12**2 + 5**2))
s_ = R(13 + 14 + 15, 2)
show(37, sqrt(s_*(s_ - 13)*(s_ - 14)*(s_ - 15))/s_)
leg1, leg2 = sqrt(9*25), sqrt(16*25)
show(38, leg1 + leg2 + 25)
show(39, sqrt(R(10**2 + 26**2, 2)))
show(40, solve((6 - x)**2 + (3 - x)**2 - x**2, x))
AC = 10
# cyclic check of given data, then Ptolemy
cB = R(5**2 + 7**2 - AC**2, 2*5*7)
cD = R(8**2 + 10**2 - AC**2, 2*8*10)
show(41, ('cosB', cB, 'cosD', cD, 'cyclic needs cosB=-cosD', cB == -cD, 'Ptolemy BD', Fr(5*8 + 7*10, 10)))
# Diagonals forced by the four sides of a cyclic quadrilateral
p_, q_, r_, s4 = 5, 7, 8, 10
AC2 = Fr((p_*r_ + q_*s4)*(p_*s4 + q_*r_), p_*q_ + r_*s4)
BD2 = Fr((p_*r_ + q_*s4)*(p_*q_ + r_*s4), p_*s4 + q_*r_)
show('41 forced AC^2, BD^2, AC, BD', (AC2, BD2, float(AC2)**0.5, float(BD2)**0.5))
rr = R(12*150, 360)
show(42, (rr, sqrt(144 - rr**2)))
A_, B_, C_, D_ = (0, 0), (12, 0), (12, 8), (0, 8)
E_ = (12, 4)
F_ = (12 - 4, 8)  # CF=4, FD=8
show(43, Fr(abs(E_[0]*F_[1] - E_[1]*F_[0]), 2))
side = sqrt(3**2 + 3**2)
show(44, sqrt(3)/4*side**2)

# Complex
show(45, expand(radsimp((3 - 2*I)/(1 + 2*I))))
show(46, expand((1 + I)**18))
show(47, abs(complex(-5, 4) - complex(3, -2)) - 5)
m, n_ = symbols('m n', real=True)
show(48, solve([3*m - 12, -n_ - 3], [m, n_]))
rts = solve(z**4 + 16, z)
show(49, simplify(sum(r_ for r_ in rts if N(r_.as_real_imag()[1]) > 0)))
zr = solve(z + 1/z - R(2, 3), z)
show(50, [simplify(expand(radsimp(r_**3 + 1/r_**3))) for r_ in zr])
show(51, (N(arg(expand((-sqrt(3) + I)*(1 + I))))/N(pi), R(13, 12)))
r52 = solve(z**2 - (5 + I)*z + 8 + I, z)
show(52, [(simplify(r_), N(Abs(r_))) for r_ in r52])

# Number theory
show(53, pow(7, 123, 100))
show(54, next(n for n in range(18, 2000, 18) if divisor_count(n) == 12))
show(55, sum(1 for n in range(1, 1001) if (n % 6 == 0) != (n % 15 == 0)))


def tz(n):
    c = 0
    while n:
        n //= 5
        c += n
    return c


show(56, [n for n in range(1, 300) if tz(n) == 37])
show(57, min((i + j, i, j) for i in range(14, 841, 14) for j in range(14, 841, 14)
             if gcd(i, j) == 14 and i*j//gcd(i, j) == 840))
sols = [(i, 12*i//(i - 12)) for i in range(13, 25) if 12*i % (i - 12) == 0]
show(58, (len(sols), sols))
show(59, next(n for n in range(1, 400) if n % 5 == 2 and n % 7 == 3 and n % 9 == 4))
show(60, next(n for n in range(1, 2000) if round((756*n)**(1/3))**3 == 756*n))
