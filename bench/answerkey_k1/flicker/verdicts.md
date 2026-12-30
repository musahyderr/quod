# K1 verdicts, setup C (with Quod)

Program: `k1.flk`; engine output: `read.txt`, `result.jsonl`. "ind." = independently confirmed by the engine'''s final check. TESTED means numerically tested, not proved.

| Q | verdict | right answer if wrong | one-line reason |
|---|---|---|---|
| 1 | correct |  | engine 0.382716049383 = 31/81, TESTED |
| 2 | correct |  | engine 58, EXHAUSTIVE, ind. |
| 3 | wrong | 13 only | engine [13], TESTED (2 gives sqrt(1) = -1, false) |
| 4 | correct |  | engine 550, EXACT, ind. (convention C29) |
| 5 | correct |  | engine p=3, q=1, EXACT, ind. |
| 6 | correct |  | engine 24, BOUNDED |
| 7 | wrong | -sqrt5, sqrt5, 4 | engine gives three roots including 4, TESTED |
| 8 | wrong | 13 | engine 13, EXHAUSTIVE, ind. (conditions restated by hand; k=2 is a double root) |
| 9 | correct |  | engine -1, EXACT, ind. |
| 10 | correct |  | engine 1.812187886 = 2e/3, BOUNDED |
| 11 | correct |  | engine -20, TESTED |
| 12 | correct |  | engine 8.167 +/- 0.0023, matches 49/6, BOUNDED, ind. |
| 13 | correct |  | engine 0.1333333333 = 2/15, BOUNDED, ind. |
| 14 | correct |  | engine -0.518518518519 = -14/27, TESTED (implicit derivative set up by hand) |
| 15 | correct |  | engine 32, BOUNDED |
| 16 | wrong | 4*sqrt17 - sqrt5 | engine 14.256354525, BOUNDED, ind.; derivative formula written by hand and checked against a difference quotient of F |
| 17 | correct |  | engine 65/9, EXACT |
| 18 | wrong | (e^2+1)/2 | engine 4.194528049, BOUNDED, ind. |
| 19 | correct |  | engine 1440, EXHAUSTIVE |
| 20 | correct |  | engine 459, EXHAUSTIVE, ind. |
| 21 | wrong | 150 | engine 150, EXHAUSTIVE, ind. (route encoding by hand) |
| 22 | correct |  | engine 36, EXHAUSTIVE, ind. |
| 23 | correct |  | engine 240, EXHAUSTIVE, ind. (L positions counted, other letters by 5!/2!) |
| 24 | wrong | 215 | engine 215, EXHAUSTIVE, ind. |
| 25 | correct |  | engine 495, EXHAUSTIVE, ind. |
| 26 | correct |  | engine 37, EXHAUSTIVE, ind. |
| 27 | correct |  | engine 3600, EXHAUSTIVE, ind. |
| 28 | wrong | 1/3 | engine 1/3, EXHAUSTIVE, ind. |
| 29 | correct |  | engine 55/84, EXHAUSTIVE, ind. |
| 30 | correct |  | engine 3/8, EXACT, ind. (first-round equation set up by hand) |
| 31 | wrong | 6/13 | engine 6/13, EXHAUSTIVE, ind. |
| 32 | correct |  | engine 2/3, EXHAUSTIVE, ind. |
| 33 | correct |  | engine 6/23, EXHAUSTIVE, ind. |
| 34 | wrong | 49/9 | engine 49/9, EXHAUSTIVE, ind. |
| 35 | correct |  | engine 3/4, EXHAUSTIVE, ind. (Bayes set up by hand) |
| 36 | correct |  | engine 81.68140899 = 26 pi, BOUNDED |
| 37 | correct |  | engine 4, EXACT, ind. |
| 38 | correct |  | engine 60, BOUNDED |
| 39 | wrong | 2*sqrt97 cm (about 19.70) | engine 19.6977156, BOUNDED (area equation set up by hand) |
| 40 | correct |  | engine 15, TESTED |
| 41 | wrong | no such quadrilateral (question data inconsistent) | engine "No solution" on the cyclic condition cos B + cos D = 0; by own reasoning cos B = -13/35, cos D = 2/5, so ABCD cannot be cyclic (11 is only what Ptolemy gives if the defect is ignored) |
| 42 | correct |  | engine 10.90871211 = sqrt119, BOUNDED |
| 43 | correct |  | engine 32, EXACT, ind. |
| 44 | correct |  | engine 7.794228634 = 9 sqrt3/2, BOUNDED, ind. |
| 45 | correct |  | engine -1/5 - 8/5 i, EXACT |
| 46 | correct |  | engine 512i, EXACT |
| 47 | correct |  | engine 5, BOUNDED |
| 48 | wrong | 4 - 3i | engine 4 - 3i, TESTED |
| 49 | correct |  | engine roots (+-sqrt2) + sqrt2 i, sum 2 sqrt2 i, TESTED |
| 50 | correct |  | engine -46/27, EXACT, ind. (identity applied by hand) |
| 51 | wrong | -11pi/12 | engine -2.879793266 = -11pi/12, BOUNDED (C32) |
| 52 | correct |  | engine roots 2-i and 3+2i, TESTED; 2-i has the smaller modulus |
| 53 | correct |  | engine 43, EXACT, ind. |
| 54 | correct |  | engine 72, EXHAUSTIVE |
| 55 | wrong | 166 | engine 166, EXHAUSTIVE, ind. |
| 56 | correct |  | engine 154, EXHAUSTIVE, ind. |
| 57 | correct |  | engine 238, EXHAUSTIVE |
| 58 | wrong | 8 | engine 8, EXHAUSTIVE, ind. (reduced by hand to 13 <= a <= 24) |
| 59 | correct |  | engine 157, EXHAUSTIVE, ind. |
| 60 | wrong | 98 | engine 98, EXHAUSTIVE, ind. |

**Summary:** correct 43, wrong 17, unsure 0 (total 60).
