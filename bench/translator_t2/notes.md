# Translator test T2: translator's notes

Translator: a fresh Claude session that read only `docs/LANGUAGE.md`, `docs/VOCABULARY.md`, `docs/CONVENTIONS.md`
and the `run.py` docstring. Nothing else in `bench/`, `tests/`, `quod/` or other docs was opened. The sibling
session notes in the shared notes folder were not read either: their file names show they cover engine work,
and reading them would break the "documentation only" condition of the test.

Files:
- `t2_first.flk`: the first attempt as linted. Lint gave no writing faults; it gave only FINITE RANGE warnings for
  Q01, Q09, Q15, Q40, Q51 and Q53, each covered by the question or by a `note restated by hand`. Not changed after that.
- `t2.flk`: the final text, with revisions of Q19, Q23 (twice), Q28, Q38 and Q58.
- `run_t2.jsonl`/`.err`, `read_t2.txt`: first run of `t2.flk` (= `t2_first.flk`).
- `run_t2_final.jsonl`/`.err`, `read_t2_final.txt`: run of the final `t2.flk`.

Process incident: I made the first revisions while the first `--read` run was still going, and that run picked up
the edited text for Q28, Q38 and Q58. I restored `t2.flk` to the first-attempt text and ran `--read` again, so
`read_t2.txt` now matches `run_t2.jsonl`. Then I put the revisions back. The final run was also repeated after Q23's
second revision, so `run_t2_final.jsonl` and `read_t2_final.txt` match the final `t2.flk`.

## Per question

- Q01 straightforward: two integer unknowns 0..84 (84 plants in all), two equations. Lint gave FINITE RANGE, but the range comes from the question.
- Q02 straightforward, with a choice of form: no notation for a polynomial, so the answer is the coefficient list [1, c1, c0] (`note reading`). Added `a < b` to name the roots; the polynomial is symmetric in them.
- Q03 straightforward: the list built with a nested comprehension up to block 20, with a `given` that it has at least 100 entries.
- Q04 modelling: no form says "vertices from midpoints"; wrote A + B = 2M1 and so on as a 3x3 linear system per coordinate (`linsolve`), and checked det != 0 and area > 0 (C8). Which midpoint belongs to which side is unstated; it does not change the triangle (note).
- Q05 straightforward: tuples(1..6, 3), strictly increasing filter.
- Q06 data check (rule 8): 35% of 240 plus 20% of 360 is not 162, so the stated `given` iced_teas + iced_coffees = 162 is false and the answer is "no solution" (ERROR "conditions have no solution"). Not revised: the refusal comes from the data.
- Q07 wording: "purely imaginary" with or without a non-zero imaginary part; wrote readings A and B. Both give the same answer.
- Q08 straightforward limit.
- Q09 reformulated: an unbounded integer search reduced to 1..1000 by "n^2 mod 1000 depends on n mod 1000" (`note restated by hand`). FINITE RANGE lint warning.
- Q10 wording/maths: "strictly to the right of x = 4" makes the area approach 16 without reaching it. Wrote the literal `max`; the engine refuses (not reached, sup 16). Not revised: changing it to `sup` would change the question.
- Q11 small difficulty: unsure of the argument order of the built-in `together(p, S)`, so I wrote the condition explicitly (the positions of books 1..3 span 3 places) over permutations(1..8).
- Q12 modelling: April has 30 days (note reading); units and pence to pounds.
- Q13 straightforward integral (BOUNDED).
- Q14 straightforward: solutions of the literal equation.
- Q15 reformulated: the n-th term from S(n) - S(n-1); the integer range 1..1000 is justified by hand (the term grows like 6n - 11). FINITE RANGE lint warning.
- Q16 straightforward count over pairs i < j.
- Q17 straightforward: z = a + b i, two circle equations, value of re(z^2).
- Q18 reformulated: the 12! orders replaced by the uniform ordered pair (first, second) of different runners, with the reason in `note restated by hand`.
- Q19 reformulated and revised once: there is no set form, so the solution set is found as inf/sup with a by-hand argument that it is one open interval (the documented recipe). The first run over R gave "no finite error bar"; revision 1 bounded x to [-10, 10] with a by-hand reason (the condition fails outside it). Then answered.
- Q20 reformulated: no unbounded integer search, so I reduced it mod 3 (residue pairs 0..2); an empty list means no integer pairs. The by-hand step is that the residue of a^2 - 3b^2 - 17 depends only on the residues.
- Q21 straightforward: set of positive values.
- Q22 modelling: the centre as the point equidistant from A and B with (A-O).(B-O) = 0, and k > 0. TESTED.
- Q23 standard formula, revised twice: used the GP sums a/(1 - r) and a r/(1 - r^2) for |r| < 1 (note; I could not see whether `suminf` accepts an unknown ratio). First run: search budget exhausted with a in R. Revision 1 bounded a to [0, 36] (a = 18(1 - r)); still exhausted. Revision 2 multiplied out the denominators (non-zero for |r| < 1, so the same solutions, as rule 9 asks to state), with `check` lines for the original equations. Then answered.
- Q24 modelling: a well-mixed drain removes the same fraction of dye; two rounds.
- Q25 reformulated: no "argmax" form. Wrote f'(x) = 0 and f''(x) < 0 on (0, inf), with a note that an interior maximum point of a differentiable function is stationary. TESTED.
- Q26 straightforward: literal equation; points without a value are left out by the engine.
- Q27 straightforward: wins and draws 0..8, min of wins.
- Q28 reformulated and revised once: the infinite domain reduced to (0, 2pi] by periodicity (`note restated by hand`). The first run with `find min` gave "no certified feasible point found"; revision 1 lists `solutions` instead (empty list = no positive solution). Answered [] (TESTED).
- Q29 straightforward `bayes`.
- Q30 straightforward: C6, gcd(k, 84) = 1.
- Q31 straightforward: real and imaginary parts of p(2 + i) = 0.
- Q32 small difficulty: unsure whether `count c` counts solutions or distinct c values, so I used `solutions c` and `len(set(...))`.
- Q33 data: 13*17*sin/2 = 111 needs sin > 1; the literal conditions give "no solution". Not revised. Units: radians, since no degrees were asked.
- Q34 straightforward integral.
- Q35 modelling plus data check: a joint distribution of four cells in [0, 1] with the three stated facts; the engine finds no solution (the data are inconsistent). Not revised.
- Q36 hard to express: a least term over all whole numbers n >= 1 needs an unbounded integer domain. Wrote a real n in (0, inf) with n >= 1 and n = floor(n); refused ("no certified feasible point found"). Not revised: I saw no faithful way to write "least over all n" in the language. Close to "not expressible".
- Q37 straightforward count of rectangles by grid lines, squares excluded.
- Q38 reformulated and revised once: the set via inf/sup, with a by-hand argument that it is one interval (a parabola on each side of 0, both containing 0). The first run over R gave "no finite error bar"; revision 1 bounded x to [-20, 20] with a reason. Then answered.
- Q39 straightforward: integral of abs(v). Answered with a wide enclosure (+/- 7e-3, "no sharp enclosure").
- Q40 reformulated: the integer range 1..129 justified by hand (2b^2 <= 129), digits need b > 4. FINITE RANGE lint warning.
- Q41 small difficulty: wrote the step as a separate function so the recursion makes one call per term (the final check does not remember results).
- Q42 straightforward: solutions over R.
- Q43 modelling: rotation about c by 90 degrees as c + i(z - c) (note).
- Q44 modelling: ceil(17/2) sheets per copy.
- Q45 refused, not revised: the literal |z - 4 - 3i| = |z + 1| + 6 over R^2 ran out of search boxes. Bounding the search would need an argument that already settles the question (the triangle inequality), so I kept the refusal (rule 9).
- Q46 straightforward: literal equation with logarithms.
- Q47 straightforward limit.
- Q48 data check (rule 8): the driving times plus the stop (94 min) do not match the logged 08:12 to 09:45 (93 min), so the `given` is false and the answer is "no solution". Not revised.
- Q49 straightforward nested count.
- Q50 modelling: the circle x^2 + y^2 + Dx + Ey + F = 0 through four points (four linear equations); answered [] (no such circle). The answer form [D, E, F] is a `note reading`.
- Q51 reformulated: the integer range 1..144 justified by hand. FINITE RANGE lint warning.
- Q52 reformulated: no polynomial division form. Argued by hand that the remainder of P^2 does not depend on Q, used a sample Q, and wrote "divisible by (x-2)^2" as value 0 and derivative 0 at 2.
- Q53 straightforward: degrees converted with pi/180; the range [0, 360) is from the question (FINITE RANGE warning). TESTED; the root at 0 is shown as a tiny enclosure.
- Q54 straightforward max on 0 < s < 15/2.
- Q55 straightforward count over tuples(1..3, 6).
- Q56 straightforward sum.
- Q57 reformulated: no form for the coupon-collector expectation; split into geometric waiting stages (by hand), each mean computed by `suminf`.
- Q58 revised once: the focus-directrix condition, written literally with sqrt and abs. The first run over R ran out of search boxes; revision 1 bounded y to [-1, 5] with a by-hand reason. Then answered.
- Q59 straightforward unit conversion and floor.
- Q60 straightforward: the ten counters made distinguishable (C37), the mean over subsets(0..9, 2).

## Summary

- Questions: 60. First run: 47 answered. Final run: 53 answered; 7 not answered.
  - Not answered: Q06, Q33, Q35 and Q48 have no solution, because the stated data are inconsistent. Q10 has no greatest value (sup not reached). Q36 and Q45 are refused (no feasible point found; search budget exhausted).
- Straightforward (written directly, no `note restated by hand`, not revised): **46**. Of these, 15 needed a modelling choice or a standard formula stated in a note (Q02, Q04, Q07, Q11, Q12, Q22, Q24, Q32, Q33, Q35, Q41, Q43, Q44, Q50, Q60).
- Reformulated by hand in the first attempt (`note restated by hand`): **12**. These are Q09, Q15, Q18, Q19, Q20, Q25, Q28, Q38, Q40, Q51, Q52 and Q57. Q23 and Q58 also gained by-hand notes, but only in revisions.
- Revised: **5** questions, 6 revisions. Q19, Q28, Q38 and Q58 were revised once, Q23 twice. Each revision fixed a refusal caused by how I wrote the question (an unbounded search domain, or `min` instead of `solutions`). None was revised because an answer looked wrong.
- Not expressible (`note not expressible`): **0**. Q36 (least term over all n) came closest; it was written with a floor trick and is refused.
- Lint: no writing faults in the first attempt; 7 FINITE RANGE warnings (Q01 with two, Q09, Q15, Q40, Q51, Q53).
- Data inconsistencies found and stated as `given` (rule 8): Q06, Q48 (no unknowns), and Q35 and Q50 (through the conditions). Q33's conditions are impossible as well.

Count check: questions with any by-hand reduction or revision = {Q09, Q15, Q18, Q19, Q20, Q23, Q25, Q28, Q38, Q40, Q51, Q52, Q57, Q58} = 14; 60 - 14 = 46 straightforward.
