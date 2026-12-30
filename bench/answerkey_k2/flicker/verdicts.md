started 05:51, finished 06:22, waiting for the lock about 10 min

| Q | verdict | right answer if wrong | one-line reason (engine verdict and level, or own reasoning) |
|---|---|---|---|
| 1 | correct | | 14369, EXHAUSTIVE (restated as subsets of 0..25 by gaps) |
| 2 | correct | | corner values cos 13t give 0.918420867533, BOUNDED; the direct max, BOUNDED 0.918420867687 ± 2.4e-10, agrees within its width; that the corner is the global max is own reasoning (slopes) |
| 3 | wrong | 17 | literal equation: 17, TESTED; t = pi/2 has base 1 and is excluded |
| 4 | correct | | `>`, EXHAUSTIVE with exact rational bounds for pi |
| 5 | wrong | 9 | countroots of P': 9, EXACT |
| 6 | wrong | impossible | Erdős–Gallai fails at k = 8 (slack -1), EXHAUSTIVE; the criterion is own reasoning |
| 7 | correct | | sum 0.249103866507 over 3 solutions, TESTED |
| 8 | correct | | 1385, EXHAUSTIVE |
| 9 | wrong | > | BOUNDED: the fraction exceeds e^(-3/2), independently confirmed |
| 10 | correct | | sup 12455/1849, not attained, EXHAUSTIVE (piecewise-increasing restatement) |
| 11 | wrong | 17 | countroots: 17, EXHAUSTIVE |
| 12 | correct | | 91916981616020520960, EXHAUSTIVE |
| 13 | correct | | Gram determinant -232585/4 < 0, so impossible, EXACT |
| 14 | correct | | `<`, BOUNDED, independently confirmed |
| 15 | correct | | min 0.001817673252, BOUNDED (x = cos t) |
| 16 | wrong | 3 | literal: 3, TESTED; polynomial roots of p=q and pq=1 with filters: 3, BOUNDED |
| 17 | correct | | 5, EXACT |
| 18 | wrong | 85 | 85 classes, EXHAUSTIVE |
| 19 | correct | | 0.000000034730, BOUNDED |
| 20 | correct | | no m in one period, so impossible, EXHAUSTIVE, independently confirmed |
| 21 | correct | | 6, TESTED |
| 22 | correct | | `>`, BOUNDED |
| 23 | correct | | 32, EXHAUSTIVE (Laguerre closed form, checked against the recurrence) |
| 24 | unsure | | digit DP hit the time limit (INCONCLUSIVE); cannot check by hand |
| 25 | wrong | 7 | 7 solutions (about -4.295, -3.099, -2.951, -0.296, 1.197, 2, 4.662), TESTED |
| 26 | wrong | impossible | the degree-6 fit of 7 points gives p(7) = 140342, not 140343, EXHAUSTIVE |
| 27 | correct | | 4.234410853310, BOUNDED |
| 28 | correct | | 217829161456738, EXHAUSTIVE (exact bisection) |
| 29 | wrong | < | trace of the inverse circulant matrix is < 27, EXHAUSTIVE |
| 30 | correct | | 4559, EXACT (counting recursion) |
| 31 | wrong | 0.999998450280 | maximisers ±0.999998450280, TESTED; F(x) - F(-x) = 2x/G > 0, so the positive one (own reasoning for the sign) |
| 32 | correct | | 12 distinct roots, 7 excluded by T12 = 1, leaving 5, BOUNDED (literal form timed out) |
| 33 | correct | | a Hankel principal minor is negative, so impossible, EXHAUSTIVE |
| 34 | wrong | 9 | 8 interior roots (EXHAUSTIVE) plus the left end; both ends are roots (own reasoning), right end excluded |
| 35 | correct | | `<`, BOUNDED, independently confirmed |
| 36 | wrong | 233 | 233, EXHAUSTIVE |
| 37 | correct | | 3, TESTED in the t = arccos x form (literal form timed out) |
| 38 | wrong | 0.445738355775 | critical point 0.445738355775 ± 4.5e-13, BOUNDED; the proposed value is the unperturbed cos(6 pi/17); choice of peak is own reasoning |
| 39 | correct | | an atom is negative, so impossible, EXACT, independently confirmed |
| 40 | wrong | 9 | countroots: 9, EXACT |
| 41 | correct | | 312171192, EXACT (walk recursion) |
| 42 | wrong | < | exact bisection of alpha to width 2^-260: alpha^97 < N, EXACT |
| 43 | correct | | restated with p > 0: 6, TESTED (literal form gave 8 by also accepting p = 0, which the question excludes) |
| 44 | correct | | value at the right end 1.00003558233 ± 5e-12, BOUNDED; 12th decimal and that the end is the max are own reasoning |
| 45 | wrong | 5 | points minus positive intervals = 5, BOUNDED |
| 46 | wrong | impossible | a^4 - a^2 is divisible by 12 but 39996 - 486 is not (checked by engine; the argument is own reasoning) |
| 47 | correct | | `>`, EXHAUSTIVE with exact series bounds, independently confirmed |
| 48 | wrong | 336 | 336, EXHAUSTIVE |
| 49 | wrong | 22/59 | 22/59, EXHAUSTIVE (all breakpoints) |
| 50 | correct | | sum 0.333082980375, BOUNDED |

Summary: 29 correct, 20 wrong, 1 unsure.
