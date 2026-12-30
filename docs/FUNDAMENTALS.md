# Fundamentals: what Quod does itself, and what the translator supplies

Roadmap phase 2, 24 December 2026. Nothing was built for this list; two wrong answers found on the way were fixed (see the end of part 2).
Evidence: `inv x` = question x in bench/inventory.flk (hand-worked value in its comment); `c`, `r`, `s` + number = test in tests/;
`24S2 Q11` = a question of the development exam papers (not published). Run times are from a warm laptop.

Status: **EXACT** native and exact. **EXHAUSTIVE / BOUNDED / TESTED** native, at that level (BOUNDED: proved error bars; TESTED: not proved).
**TRANSLATOR** supplied by hand. **MISSING** refused or absent.

## 1. Inventory

| Topic | Part | Status | Evidence | Usual hand step |
|---|---|---|---|---|
| Sequences | arithmetic, geometric | EXACT | stdlib.flk:39-40; inv seq-arith, seq-geom | none |
| | recursive, one earlier term | EXACT | inv seq-recursive-def, -long (60 terms) | none |
| | recursive, two earlier terms, long | MISSING | inv seq-fibonacci: F(30) times out; no stored terms | closed form |
| | recursive with roots, deep | MISSING | evaluate.py:749; c3 refused | closed form or fixed point |
| Sums | finite, numbers | EXHAUSTIVE | inv sum-finite, sum-telescoping; c1, c5 | none |
| | for every n (closed form) | MISSING | `identity` over n refused; inv sum-symbolic-n checks listed n only | the closed form |
| | infinite, polynomial times powers | EXACT | converge.py `closed`; 24S2 Q11 (0.02 s, was 10 to 25 s); 100 random sums in suite `soundness` | none |
| | infinite, bounded by such terms | BOUNDED | converge.py `bound`; c2 | none |
| | infinite, others (1/k^2, telescoping) | MISSING (refused since the audit) | 22S1 Q20; soundness p7, i18 | closed form |
| | infinite with factorials | MISSING (refused at once, was a time-out) | inv sum-infinite-factorial | rewriting as e |
| | infinite with an unknown | TESTED | soundness p12, p13, m8, i1, i2 | none |
| Products | finite | EXHAUSTIVE | inv product-finite; r16 | none |
| | infinite | MISSING | no such word in the vocabulary | telescoping |
| Trigonometry | values, inverse functions | BOUNDED | inv trig-exact-value, trig-inverse; c6 | principal ranges (24S2 Q7) |
| | identities | TESTED (40 points) | evaluate.py `sp_identity`; inv trig-identity | the identity itself |
| | equations | TESTED | inv trig-equation | range of n (24S2 Q9) |
| Limits | 0/0 with a symbolic derivative, inside a condition | EXACT | symdiff.py:356; inv limit-parameter | none |
| | other finite points, simple ratios at infinity | TESTED, only with a proof | converge.py `limit`; soundness n1 to n13 | squeeze between integers (28S1 Q22) |
| | infinity - infinity with roots, one-sided 1/x forms, some 1^infinity | TESTED, only with a proof (since 24 December 2026) | soundness l1 to l21; 23S2 Q12 in one of two translations | |
| | 1^infinity in general, through `linsolve` or `det`, recursions | MISSING (refused since the audit) | 22S2 Q14, 24S1 Q2, 24S2 Q6; c3 | L'Hopital or a series by hand |
| Derivatives | polynomials, rational | EXACT | inv derivative-point; c7 | none |
| | elementary functions | BOUNDED | inv derivative-second | implicit y' (24S2 Q23) |
| | piecewise (`cases`, `floor`, `frac`, `sgn`, `mod`) | between the joints as the pieces; at a joint TESTED, by definition; extreme points refused | soundness z1 to z24, j1, j2 | extreme points of `cases` |
| | at a corner, a jump, a pole, an end of the domain | refused (since 24 December 2026), also as a solution of `given` | soundness k1 to k53 | one-sided derivatives by hand |
| Integrals | finite range | BOUNDED, some 20 to 33 s | inv integral-poly, integral-trig; 23S2 Q1, 23S1 Q11 (near_limit) | symmetry, substitution |
| | infinite range | MISSING | evaluate.py:1316; inv integral-improper | substitution |
| | antiderivative | CHECK ONLY | `antiderivative(F, f, x)` proves or refutes a claimed F (v0.3) | found by hand, checked by the engine |
| | area | BOUNDED | inv ineq-real-length | reading the region (24S2 Q5, 28S2 Q1) |
| Differential equations | order 1 and 2, value at a point | TESTED | solve.py:1320; inv ode-linear | writing it as y' = f (28S1 Q14) |
| | over a range | TESTED | r52 to r62; c12 (wrong before this round) | none |
| Recurrences | terms | EXACT | inv recurrence-second | none |
| | closed form | MISSING | no such word in the vocabulary | by hand, checked for listed n |
| Polynomials | real roots | TESTED, also for rational roots | inv poly-roots-rational, -surd; 28S2 Q19 s | zeros of f' |
| | symmetric functions (Vieta) | BOUNDED | inv poly-vieta | Vieta relations |
| | coefficients | TESTED | evaluate.py `sp_coeffs`; inv poly-coeffs; 24S2 Q12 | expansion |
| | factoring | MISSING | no such word in the vocabulary | by hand |
| | contact (double root) with an unknown | MISSING | inv conic-tangent: time-out | discriminant = 0 |
| Complex numbers | arithmetic, modulus | EXACT | inv complex-power, complex-modulus | none |
| | equations | TESTED | r43 to r49; c9 (wrong before this round) | split into real and imaginary part |
| | `identity` against a real side | MISSING | type error (loud) | split |
| Counting | binomials | EXACT | inv comb-binomial | none |
| | words, sets, cases | EXHAUSTIVE | inv comb-words; c5 | smaller equivalent count (24S2 Q16, 28S1 Q21) |
| Probability | finite | EXHAUSTIVE | inv prob-finite; c10; r10 | independent choices |
| | continuous distributions | UNKNOWN | no question and no probe | - |
| Matrices | determinant, adjugate, powers, rational entries | EXACT | inv matrix-det, matrix-power, matrix-inverse | none |
| | entries with roots or sines | BOUNDED | c6; 28S2 Q17 s undecided at 33 s | short formula for A^n |
| Vectors, 3D | rational data | EXACT | inv vector-cross, geom3-skew; stdlib.flk:31 | feet and mirror images (28S1 Q12) |
| Conics | formulas, rational data | EXACT | inv conic-ecc; stdlib.flk:65 | which axis is larger (24S2 Q25) |
| | tangency | TRANSLATOR | inv conic-tangent | tangency condition |
| Inequalities | integers | EXHAUSTIVE | inv ineq-integer | parity (28S1 Q4) |
| | least and greatest value, one unknown | BOUNDED or TESTED | c11 (16 s), inv ineq-amgm-min | where the extreme lies (24S2 Q15) |
| | several unknowns under one equation | BOUNDED or TESTED (since 24 December 2026) | soundness y1 to y9, q32 to q35 | two or more equations |
| | max or min that is only approached | refused (since 24 December 2026); `sup` and `inf` give the bound | soundness x1 to x43, w7 to w14, b1 to b10 | |
| | proof for all reals | MISSING | `all` runs over listed values only | by hand |

## 2. Composition probes (tests/compose.flk, values proved by hand)

| Test | Combines | Result | Level |
|---|---|---|---|
| c1 | recursion, sum | right | EXHAUSTIVE |
| c2 | infinite series, trig | right | TESTED |
| c3 | limit, recursive sequence | **refused**: recursion too deep | - |
| c4 | polynomial root, integral | right | TESTED |
| c5 | sum, binomials | right | EXHAUSTIVE |
| c6 | determinant, trig | right | BOUNDED |
| c7 | derivative, integral | right | EXACT |
| c8 | equation, integral | right | BOUNDED |
| c9 | complex equation, sum | right | TESTED |
| c10 | probability, determinant | right | EXHAUSTIVE |
| c11 | minimum, sum | right, 15.7 s | BOUNDED |
| c12 | differential equation, integral | **first run wrong** (1.71821, claimed error 7e-11); right after the fix | TESTED |

Two wrong answers were found and fixed, both on the author's decision, each with tests that failed first:
1. A complex equation with a real right side lost all its solutions (found by an inventory probe; r43 to r51).
2. A differential-equation solution over a range used only the midpoint (found by c12; r52 to r62).

## 3. Ranked build list (nothing is built yet)

"Lost" counts first runs of tries 7 to 9 (4 marks each). `near` counts saved right answers over half the limit on a warm laptop.

| # | Item, one-line scope | Lost | Slow | Blocks composition | Size | Done when |
|---|---|---|---|---|---|---|
| 1 | **Piecewise functions**: roots and extrema of `cases`, `abs`, `min`, `max`, piece by piece, with the joints | 4 runs (24S2 Q18 both, 28S1 Q15 both) | 2 of the 4 use 11 to 21 s before giving up | yes: no derivative, so no extremum | medium | both questions right; a corner minimum, a jump and a flat piece as hand-made tests |
| 2 | **Infinite sums**: geometric, polynomial times geometric and telescoping sums exactly; factorial sums with a proved tail; sums with an unknown decided or refused, never "no solution" | 2 runs (24S2 Q11 both) | 3 near (24S2 Q11 both, 28S1 Q24 s) | yes: an unknown inside a sum | medium | the four `suminf` probes right in 1 s, the first two EXACT; 24S2 Q11 under 5 s |
| 3 | **Exact real roots of polynomials over Q**: complete list, multiplicity, and contact with an unknown | 1 run (28S2 Q9 s) | 1 time-out (conic-tangent) | yes: every root makes the rest TESTED | medium | rational roots EXACT; inv conic-tangent answered; planted near-double roots stay apart |
| 4 | **Faster integrals**: exact for polynomials, fewer evaluations for smooth functions | 0 | 6 near (22S1 Q15, 23S1 Q11, Q14, 23S2 Q1 twice, 24S1 Q6) | no, but every combination inherits the time | medium | those questions under 10 s on a warm laptop, same values, no level raised without proof |
| 5 | **Stored terms of recursions**: each term computed once, deep recursions allowed | 0 | 1 time-out (F(30)) | yes: c3 | small | F(30) and c3 right |

- Item 1 leads because it lost the most marks. Item 2 also removes a false statement, so it comes before the rest.
- **The soundness audit (24 December 2026) comes from the stop of phase 2b.** It did part of item 2 (sums of polynomials times powers, unknowns). Still open there: telescoping and factorial sums.
- Left out on purpose: finding closed forms and antiderivatives. Claims about them can be checked (LANGUAGE.md, Claims).
