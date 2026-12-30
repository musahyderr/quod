Answer-key test K2 · 50 hard questions by ChatGPT, received 30 December 2026 (hash and proposed key to follow), verbatim

2. The 50 questions
Conventions
- All variables are real unless otherwise specified.
- Count distinct solutions, regardless of multiplicity.
- Square roots are principal square roots. Logarithms are real.
- Where a decimal answer is requested, round to 12 decimal places.
- For comparisons, answer \(<\), \(=\), or \(>\), reading from left to right.
- If the stated data cannot simultaneously hold, answer impossible.
- \(T_n\) denotes the Chebyshev polynomial defined by \(T_n(\cos t)=\cos(nt)\).
- All numerical constants in the questions are exact.
1. How many seven-element subsets \(S\) of \(\{0,1,\ldots,31\}\) satisfy all three conditions?
- No two elements are consecutive modulo 32.
- Exactly two unordered pairs of elements have cyclic distance 4.
- \(\sum_{s\in S}s\equiv6\pmod{13}\).
2. Find, as a decimal, the global maximum on \([-1,1]\) of
\[
T_{13}(x)-\frac{137}{100}
\left|T_7(x)-\frac13\right|.
\]
3. How many solutions in \([0,\pi]\) does the following equation have?
\[
\log_{1+\cos(17t)}
\bigl(1+2\cos(17t)+\cos(9t)\bigr)=2.
\]
4. With \(n=800\), compare
\[
\frac{16^n}{\pi\binom{2n}{n}^{\,2}}
\quad\text{and}\quad
n+\frac14+\frac1{32n}
-\frac1{128n^2}-\frac5{2048n^3}.
\]
5. Let
\[
P(x)=(x^4-5x^2+3)^2(x^5-5x^3+4x+1).
\]
How many distinct zeros does \(P'(x)\) have in
\[
\left[-\frac{103}{50},\,2\right)?
\]
6. A simple undirected graph on 18 vertices has degree sequence
\[
(15,15,15,14,14,13,13,13,11,11,
10,10,9,4,4,3,2,2).
\]
How many unordered pairs of distinct edges share a vertex?

7. Find the sum of all solutions in \([-4,4]\), as a decimal, of
\[
\sqrt{x^2-2x-1+
\sqrt{x^4+2x^3-3x^2-2x+8}}
=x^3-3x+1.
\]
8. How many ordered integer pairs \((a,b)\) satisfy
\[
\begin{aligned}
0&<2a^2+3ab+5b^2\le125000,\\
\gcd(|a|,|b|)&=1,\\
3a-5b&\equiv4\pmod{17},\\
-a&<2b\le5a?
\end{aligned}
\]
9. Compare
\[
\frac{57278318938786}{256703615955295}
\quad\text{and}\quad e^{-3/2}.
\]
10. Write \(\{u\}=u-\lfloor u\rfloor\). Determine the exact supremum on \(0\le x<1\) of
\[
3\{17x\}-4\{29x\}+5\{43x\}
-2\{61x\}-x^2.
\]
Also state whether the supremum is attained.

11. How many distinct real roots in \([-0.97,1]\) does the polynomial
\[
10^{18}\bigl(T_{23}(x)-1\bigr)+7x^3-4x+1
\]
have?

12. How many permutations of \(\{1,\ldots,23\}\) have exactly five cycles in their disjoint cycle decomposition, subject to all of the following?
- Every cycle has length between 2 and 8 inclusive.
- Exactly two cycles have even length.
- The elements 1 and 2 belong to different cycles.
13. Four points \(A,B,C,D\) in Euclidean three-dimensional space have squared distances
\[
\begin{array}{lll}
AB^2=522,&AC^2=179,&AD^2=1252,\\
BC^2=1209,&BD^2=193,&CD^2=2088.
\end{array}
\]
Find the squared perpendicular distance from \(D\) to the plane through \(A,B,C\).

14. Compare
\[
2^{9881527843552324}
\quad\text{and}\quad
3^{6234549927241963}.
\]
15. Find, as a decimal, the global minimum of
\[
(y-T_8(x))^2+
\left(T_9(x)-\frac15\right)^2+
\frac{(x-\frac14)^2}{300}
\]
over the rectangle
\[
-1\le x\le1,\qquad 0\le y\le\frac12.
\]
16. Put
\[
p(x)=x^4-6x^2+1,\qquad q(x)=x^3-3x+1.
\]
How many solutions in \([-5,5]\) does
\[
\frac{\ln p(x)}{\ln q(x)}
=
\frac{\ln q(x)}{\ln p(x)}
\]
have?

17. Define \(u=x^3-3x+2\). How many distinct \(x\in[-2,2)\) satisfy
\[
(1+u)^{32}-16(1+u^2)^{16}
+32(1-u)^{16}-17=0?
\]
18. A circular binary string has length 24 and contains exactly eight ones. Between every two successive ones there are between one and four zeros inclusive. Exactly two of these eight gaps contain three zeros.

Strings equivalent under rotation or reflection are identified. Exclude every string invariant under any nonidentity rotation.

How many equivalence classes remain?

19. Find, as a decimal, the global maximum on \([-2,1.52]\) of
\[
\frac{x}{10^7}
-\frac{(x^3-3x+1)^2}{1+x^2}.
\]
20. Find the least positive integer \(m\) satisfying
\[
\begin{aligned}
m&\equiv\pm136\pmod{143},\\
m&\equiv\pm110\pmod{221},\\
m&\equiv\pm161\pmod{187}.
\end{aligned}
\]
The three signs may be chosen independently.

21. How many distinct solutions in \([0,\pi]\) does
\[
\sin(18x)\tan(9x)=\cos(12x)
\]
have?

22. Compare
\[
\frac{417124697663}{284665061781}
\quad\text{and}\quad
\sqrt[3]{\sqrt2+\sqrt3}.
\]
23. Define a sequence of polynomials by
\[
P_0(x)=1,\qquad P_1(x)=x-2,
\]
and, for \(n\ge2\),
\[
P_n(x)=(x-2n)P_{n-1}(x)
-n(n-1)P_{n-2}(x).
\]
How many distinct real zeros of
\[
P_{48}(x)-49P_{47}(x)
\]
belong to \([0.1,67.80031103]\)?

24. How many ten-digit positive integers satisfy all four conditions?
- Exactly seven distinct decimal digits occur.
- Their digit sum is 44.
- Every pair of adjacent digits differs by at least 2 in absolute value.
- The integer is divisible by 37.
25. How many solutions in \([-6,6]\) does
\[
\sqrt{|x^3-7x+6|}
+\sqrt{|x^3-4x|}
=|x^2-4|
\]
have?

26. A real polynomial \(p\) of degree at most six satisfies the following data.
\(x\)	\(p(x)\)
\(-5\)	63278
\(-3\)	2062
\(-1\)	230
\(0\)	223
\(2\)	677
\(4\)	2195
\(6\)	44281
\(7\)	140343
Determine \(p(9)\).

27. Find, as a decimal, the global maximum on \([-1,1]\) of
\[
e^{-x/10}\bigl(2+T_{19}(x)+T_{11}(x)\bigr).
\]
28. Let \(N=10^{14}\) and
\[
f(x)=x^7-9x^5+13x^3-3x+1.
\]
How many integers \(k\) with
\[
-3N\le k\le3N
\]
satisfy \(f(k/N)<0\)?

29. Compare
\[
\sum_{k=0}^{80}
\frac{1}{5+4\cos(2\pi k/81)}
\quad\text{and}\quad 27.
\]
30. How many increasing integer tuples
\[
1\le a_1<a_2<\cdots<a_8\le37
\]
satisfy all of the following?
\[
\begin{aligned}
a_{i+1}-a_i&\ge2\quad(1\le i<8),\\
\sum_{i=1}^8a_i&=148,\\
\sum_{i=1}^8a_i^2&\equiv7\pmod{11},
\end{aligned}
\]
with exactly four of the \(a_i\) odd?

31. Let
\[
g_a(x)=1+100(x-a)^2
\]
and
\[
G(x)=g_{-3}(x)g_{-1}(x)g_1(x)g_3(x).
\]
Find, as a decimal, the value of \(x\in[-4,4]\) at which the following function attains its global maximum:
\[
\frac{1000}{g_{-3}(x)}
+\frac{999}{g_{-1}(x)}
+\frac{999}{g_1(x)}
+\frac{1000}{g_3(x)}
+\frac{x}{G(x)}.
\]
32. How many solutions in \([-1,1]\) does
\[
\frac{T_{18}(x)-T_6(x)}{T_{12}(x)-1}=2x
\]
have?

33. A real-valued random variable \(X\) has the following first six raw moments:
\[
\begin{aligned}
E[X]&=\frac{51}{40},&
E[X^2]&=\frac{775}{40},\\
E[X^3]&=\frac{1353}{40},&
E[X^4]&=\frac{22699}{40},\\
E[X^5]&=\frac{59481}{40},&
E[X^6]&=\frac{732834}{40}.
\end{aligned}
\]
Determine \(\operatorname{Var}(X^3)\) exactly.

34. How many distinct real roots of
\[
T_{15}(x)+T_9(x)-T_6(x)-1=0
\]
lie in
\[
\left[-\frac{\sqrt3}{2},\,\frac{\sqrt3}{2}\right)?
\]
35. Compare
\[
\frac{400897174516048314119}
{137894717593360}
\quad\text{and}\quad
2^{22}\ln2.
\]
36. How many reduced positive fractions \(a/b\) satisfy
\[
\frac{41}{112}\le\frac ab<\frac{37}{98},
\qquad b\le1700,
\]
together with
\[
a+b\equiv0\pmod9,
\]
and at least one of \(5\mid a\) or \(7\mid b\)?

37. How many solutions in \([-1,1]\) does
\[
\sqrt{1+T_{13}(x)}
+\sqrt{1-T_9(x)}
=1+2x
\]
have?

38. Find, as a decimal, the value of \(x\in[-0.96,0.96]\) at which
\[
T_{17}(x)-10^{-8}(x-0.41)^2
\]
attains its global maximum.

39. Three finite sets \(A,B,C\) satisfy
\[
\begin{aligned}
|A|&=137,&|B|&=171,&|C|&=163,\\
|A\cap B|&=96,&
|B\cap C|&=108,&
|C\cap A|&=103,
\end{aligned}
\]
and
\[
|A\cup B\cup C|=225.
\]
How many elements belong to exactly two of the sets?

40. Let \(u=x^3-3x+1\). How many distinct real roots in \([-2,2]\) does
\[
u^{18}-2(1000u-1)^2=0
\]
have?

41. A walk starts at \(h_0=0\) and consists of 42 steps, each equal to \(+1\) or \(-1\). How many such walks satisfy
\[
h_{42}=0,\qquad -3\le h_i\le5
\]
for every \(i\), visit height \(-3\) exactly once and height \(5\) exactly twice, and satisfy
\[
\sum_{i=1}^{42}h_i\equiv4\pmod7?
\]
42. Let \(\alpha\) be the unique real root greater than 2 of
\[
x^3-2x^2-x-1=0.
\]
Compare
\[
\alpha^{97}
\quad\text{and}\quad
2408806486974621065081095052377853760947.
\]
43. Put
\[
p(x)=x^4-4x^2+3.
\]
Count the solutions in \([-4,4]\) of
\[
p(x)^{\sqrt{x^3-3x+2}}
=
p(x)^{x^3-4x+1},
\]
where both powers are defined using \(a^b=e^{b\ln a}\), so that the base must be strictly positive.

44. Find, as a decimal, the global maximum on
\[
[-0.95,0.94581725]
\]
of
\[
T_{19}(x)+\frac{31x+7x^2}{10^6}.
\]
45. Let
\[
\begin{aligned}
P(x)={}&(x^5-5x^3+5x-1)^2\\
&\cdot(x^6-6x^4+9x^2-2)(x-1).
\end{aligned}
\]
How many connected components does the set
\[
\{x\in[-2,2]:P(x)\ge0\}
\]
have? A singleton counts as a connected component.

46. Twelve integers \(a_1,\ldots,a_{12}\), with repetitions permitted, satisfy
\[
\begin{aligned}
\sum_i a_i&=24,\\
\sum_i a_i^2&=486,\\
\sum_i a_i^3&=2448,\\
\sum_i a_i^4&=39996.
\end{aligned}
\]
Determine
\[
\sum_{1\le i<j<k\le12}a_i a_j a_k.
\]
47. Compare
\[
998031704696258\arctan\!\left(\frac17\right)
\]
and
\[
1562077382518603\arctan\!\left(\frac1{11}\right).
\]
The inverse tangents take their principal values in radians.

48. How many \(4\times4\) matrices with entries in \(\{0,1,2,3\}\) satisfy all the following?
- Every row and column sums to 6.
- Both main diagonals sum to 6.
- Exactly four entries are zero.
- The four rows are pairwise distinct.
Matrices are counted as arrays with fixed row and column positions.

49. Write
\[
\|t\|=\min_{m\in\mathbb Z}|t-m|.
\]
Determine exactly
\[
\max_{0\le x\le1/2}
\min\bigl\{
\|7x\|,\|13x\|,\|19x\|,
\|31x\|,\|37x\|,\|52x\|
\bigr\}.
\]
50. Define
\[
\begin{aligned}
p(x)&=x^4-5x^2+4,\\
q(x)&=x^3-4x,\\
r(x)&=2x^3+x^2-5x-2.
\end{aligned}
\]
Find, as a decimal, the sum of all distinct solutions in \([-5,5]\) of
\[
\ln\left|\frac{p(x)}{q(x)}\right|
=
\ln\left|\frac{q(x)}{r(x)}\right|.
\]
