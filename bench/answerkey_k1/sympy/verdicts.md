# K1 verdicts, setup B (SymPy)

| Q | verdict | right answer if wrong | one-line reason (what you checked) |
|---|---|---|---|
| 1 | correct |  | Solved the quadratic; sum of reciprocal squares is 31/81 |
| 2 | correct |  | Searched all two-digit numbers: only 58 |
| 3 | wrong | \(x=13\) only | Squaring gives x=2, 13; x=2 makes the right side -1, so it is extraneous |
| 4 | correct |  | Solved for first term and difference; S20 = 550 |
| 5 | correct |  | Solved for the linear remainder: 3x+1 |
| 6 | correct |  | Minimised 3x+48/x: 24 at x=4 |
| 7 | wrong | \(-\sqrt5,\ \sqrt5,\ 4\) | Factors as (x-4)(x^2-5)=0; the key omits x=4 |
| 8 | wrong | 13 | Roots are 2 and k; k=2 is a double root, the other 13 values work |
| 9 | correct |  | Solved the pair of equations at x=3 and 1/3: f(3)=-1 |
| 10 | correct |  | Tangent line intercept: 2e/3 |
| 11 | correct |  | SymPy limit: -20 |
| 12 | correct |  | Integrated \|v\| piecewise: 49/6 |
| 13 | correct |  | Substitution w=e^x: 2/15 |
| 14 | correct |  | Implicit second derivative at (2,1): -14/27 |
| 15 | correct |  | Maximised 2x(12-x^2): 32 |
| 16 | wrong | \(4\sqrt{17}-\sqrt5\) | Leibniz rule: the lower limit term is subtracted; the key adds it |
| 17 | correct |  | Normal line at x=2: intercept 65/9 |
| 18 | wrong | \(\frac{e^2+1}{2}\) | Integral of x e^x over [0,2] is e^2+1, then halved |
| 19 | correct |  | Gap placements times arrangements: 1440 |
| 20 | correct |  | Counted 1000..9999: 459 |
| 21 | wrong | 150 | DP over the grid; inclusion-exclusion 462-210-210+108 |
| 22 | correct |  | Enumerated triples: 36 |
| 23 | correct |  | Enumerated distinct arrangements: 240 |
| 24 | wrong | 215 | Enumerated all committees: 330-15-100 |
| 25 | correct |  | Enumerated crossing diagonal pairs: 495 |
| 26 | correct |  | Enumerated triples: 37 |
| 27 | correct |  | Enumerated seatings with Jo fixed: 3600 |
| 28 | wrong | \(\frac13\) | Enumerated: 9 of the 27 even-product outcomes have sum at least 9 |
| 29 | correct |  | Enumerated draws: 55/84 |
| 30 | correct |  | First-step equation: 3/8 |
| 31 | wrong | \(\frac6{13}\) | Enumerated pairs: 36 of 78 |
| 32 | correct |  | Enumerated card sides: 2/3 |
| 33 | correct |  | Enumerated light outcomes: 6/23 |
| 34 | wrong | \(\frac{49}{9}\) | Enumerated all 126 orders; also 1+8*5/9 |
| 35 | correct |  | Bayes: 3/4 |
| 36 | correct |  | Radius 13, circumference 26π |
| 37 | correct |  | Inradius by Heron: 4 |
| 38 | correct |  | Legs 15 and 20, hypotenuse 25: 60 |
| 39 | wrong | \(2\sqrt{97}\) cm | Equal-area line is the root mean square of 10 and 26 |
| 40 | correct |  | Radius satisfies r=3 or 15: largest 15 |
| 41 | unsure |  | Data are inconsistent: a cyclic quadrilateral with sides 5,7,8,10 has AC ≈ 10.07 (BD ≈ 10.92), not 10. Ptolemy with the stated AC=10 gives the proposed 11, but no such figure exists |
| 42 | correct |  | Cone radius 5, height √119 |
| 43 | correct |  | Coordinates: area 32 |
| 44 | correct |  | Equilateral triangle of side 3√2: 9√3/2 |
| 45 | correct |  | Division: -1/5 - 8i/5 |
| 46 | correct |  | (2i)^9 = 512i |
| 47 | correct |  | Centre distance 10 minus radius 5 |
| 48 | wrong | \(4-3i\) | z+2z̄ = 3a - bi, so a=4, b=-3 |
| 49 | correct |  | Upper-half-plane roots sum to 2√2 i |
| 50 | correct |  | Both roots give -46/27 |
| 51 | wrong | \(-\frac{11\pi}{12}\) | Arguments add to 13π/12, which reduces to -11π/12 |
| 52 | correct |  | Roots 2-i and 3+2i; 2-i is smaller |
| 53 | correct |  | Modular power: 43 |
| 54 | correct |  | Divisor counts of multiples of 18: first is 72 |
| 55 | wrong | 166 | Counted directly: 166+66-2*33 |
| 56 | correct |  | n = 150..154 give 37 zeros: largest 154 |
| 57 | correct |  | Searched pairs: 70+168 = 238 |
| 58 | wrong | 8 | Listed all pairs: (13,156) ... (24,24), 8 pairs; the key says 7 |
| 59 | correct |  | Searched: 157 |
| 60 | wrong | 98 | 756 = 2^2 * 3^3 * 7, so n = 2 * 7^2 |

**Summary: 43 correct, 16 wrong, 1 unsure** (total 60).
