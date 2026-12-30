import datetime
W = {
3:('17','exact distinct roots of T9-T17^2 in x=cos t, excluding base 0 or 1'),
5:('9','exact count of distinct roots of P\' on [-103/50, 2), and listed them'),
6:('impossible','sequence fails Erdős–Gallai, so no simple graph'),
9:('>','200-digit evaluation; difference +4.0e-24'),
11:('17','Sturm-type exact count, confirmed by a separate sign-change scan'),
16:('3','exact roots of p=q and pq=1 with p,q>0 and neither equal to 1'),
18:('85','full enumeration of gap sequences up to rotation and reflection'),
25:('7','roots from all sign cases, each substituted back'),
26:('impossible','degree-6 interpolant of seven points gives p(7)=140342, not 140343'),
29:('<','sum is 27(1-2^-81)/(1+2^-81); 200-digit value is below 27'),
31:('0.999998450280','all critical points compared; maximum is at positive x'),
34:('9','both ±√3/2 are exact roots; the right one is excluded'),
36:('233','exact integer brute force'),
38:('0.445738355775','two methods give 0.44573835577455641...'),
40:('9','exact distinct-root count of the degree-54 polynomial'),
42:('<','200-digit evaluation; difference -7.5e-21'),
45:('5','exact roots and sign analysis: four intervals and one isolated point'),
46:('impossible','Σ(a^4-a^2) must be divisible by 12 but is 39510; exhaustive search agrees'),
48:('336','full enumeration with all conditions'),
49:('22/59','exact evaluation at all breakpoints and crossings; attained at x=20/59'),
}
C = {
1:'enumerated all subsets', 2:'all critical points and kinks of both branches', 4:'200-digit evaluation',
7:'roots of squared polynomial, substituted back', 8:'exact integer brute force', 10:'exact rational one-sided limits at all breakpoints',
12:'exact cycle-type recursion, minus the same-cycle case', 13:'Gram determinant is negative', 14:'200-digit log comparison',
15:'all critical points of the three clamped-y pieces', 17:'exact distinct-root count', 19:'all critical points on the interval',
20:'no residue satisfies all congruences', 21:'exact reduction 2sin²9x=cos12x, cos9x≠0', 22:'200-digit evaluation',
23:'exact count; the next root 67.800311030437 lies just outside', 24:'exact meet-in-the-middle count', 27:'all critical points compared',
28:'roots located, exact integer signs at both ends of each block', 30:'exact dynamic programming', 32:'reduces to T6(x)=x with T12≠1',
33:'Hankel moment determinant is negative', 35:'200-digit evaluation', 37:'roots of the squared polynomial, substituted back',
39:'the A-only region would be -1', 41:'exact dynamic programming', 43:'candidates p=1, equal exponents, zero radicand, each tested',
44:'all critical points and endpoints compared', 47:'200-digit evaluation', 50:'exact roots of pr=±q², nonzero factors',
}
rows = ['| Q | verdict | right answer if wrong | one-line reason (what you checked) |', '|---|---|---|---|']
for q in range(1, 51):
    rows.append('| %d | wrong | %s | %s |' % ((q,)+W[q]) if q in W else '| %d | correct |  | %s |' % (q, C[q]))
assert set(W) | set(C) == set(range(1, 51)) and not set(W) & set(C)
now = datetime.datetime.now().strftime('%H:%M')
open('verdicts.md', 'w', encoding='utf-8').write('started 05:51, finished %s\n\n%s\n\nSummary: %d correct, %d wrong, 0 unsure.\n' % (now, '\n'.join(rows), len(C), len(W)))
print(now, len(C), len(W))
