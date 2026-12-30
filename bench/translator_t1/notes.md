# Translator test T1: translator's notes

Translator: a fresh Claude session (Opus 5.5) that read only `docs/LANGUAGE.md` and the `run.py` docstring.
Files: `t1_first.flk` is the first attempt as linted, unchanged since. `t1.flk` is the revised program. `run_t1.jsonl`/`read_t1.txt` are the first run. `run_t1_final.jsonl`/`read_t1_final.txt` are the final run.
Lint on the first attempt reported no program errors. It gave only three FINITE RANGE warnings (Q12, Q33, Q58), each already justified in a `note restated by hand`, so the first version needed no lint fixes.
I never saw `docs/VOCABULARY.md`, so names such as `nCr`, `re`, `im`, `conj`, `log2`, `permutations`, `subsets`, `tuples`, `realroots`, `fact` and `max(list)` were guesses from the examples. All of them passed the lint.
Revisions were tried on the 8 refused questions by running only those IDs into a scratch file, at most twice per question, and then once more in the full final run.

## Per question

- Q01: straightforward (`given x + 1/x = 4`, `value`).
- Q02: reformulated: I wrote "perpendicular" by hand as a cross product with the normal (3, -4) of the given line, and the language has no line or geometry words.
- Q03: straightforward (two equations, `value` of a comprehension sum). Note on terms counting from 1.
- Q04: straightforward (probability sample space).
- Q05: straightforward. I had to choose a reading: "less than 500" means 100..499. Digits are taken with floor and mod helpers.
- Q06: straightforward (`limit`).
- Q07: straightforward.
- Q08: revised once. The first version (equation with the pole at x = 2) was refused: "a condition may have no value at the solution near x = 2". In revision 1 I multiplied out by hand with `given x != 2`, plus a `check` of the original equation. It then answered [2.00000000642] (TESTED): the excluded point 2 is a double root of the multiplied-out equation, and the numeric root next to it passed `x != 2`. I did not revise again, because it was no longer refused (the rules forbid revising over an answer). The scorer should look at this one closely.
- Q09: reformulated: I wrote "largest square tile with no cuts" by hand as the least whole number m of tiles along the 420 side with 312*m/420 whole. The search range is justified in the note.
- Q10: reformulated: I could not find how to write "solve an inequality" (a solution set) in the language. I reported it as [min x, max x], justified by convexity.
- Q11: straightforward (`nCr`). Reading: unordered choices.
- Q12: reformulated: I chose a finite search range 1..100 and argued in the note why it is enough. Reading: week k adds 3k.
- Q13: straightforward.
- Q14: straightforward, apart from guessing `solutions [h, k]` for two unknowns (not documented). It answered [] (no such circle), TESTED.
- Q15: straightforward (rates equation).
- Q16: straightforward (`prob_given`).
- Q17: straightforward (`integral`). The answer is only an enclosure (2 +/- 1.9e-4).
- Q18: reformulated: I wrote trailing zeros by hand as the count of k with 10^k dividing 125!, with the range bound justified in the note.
- Q19: revised once. The first version (discriminant condition, then inf and sup of k) was refused with "no finite error bar". The language cannot say "for every x" inside a condition, so I reduced to the discriminant by hand. Revision 1 gives the `realroots` of the discriminant, and the note says the set is the open interval between them.
- Q20: reformulated: I coded the letters as numbers and wrote "adjacent" by hand as neighbouring positions. I did not use the built-in `adjacent`, because its meaning was undocumented.
- Q21: reformulated (inclusion-exclusion by hand). The result is -7: the survey figures give a negative percentage (72 + 65 - 30 > 100), so the data look inconsistent. My program had no `expect nonnegative` guard, which would have caught this. I did not revise.
- Q22: partly not expressible: the question asks for an exact value, but `integral` gives only a proved enclosure, and producing a closed form would need me to write the answer (an antiderivative) by hand.
- Q23: straightforward (recursion with `cases`).
- Q24: reformulated: I wrote the triangle area (cross product) and the scale and unit conversion by hand.
- Q25: straightforward (`mod` of an exact power).
- Q26: reformulated (factor and remainder theorems: P(-1) = 0, P(2) = 12).
- Q27: reformulated: I coded each route by the positions of its right steps, using `subsets`.
- Q28: revised once. The first version (inf and sup of the solution set) was refused: no certified feasible point. Revision 1 restates the question as whether the least value of the left side is below 8, and answers [8 (+/- 1.1e-4), false], meaning no real solution.
- Q29: straightforward (mean over 25 equally likely pairs, `max(w)`).
- Q30: revised once. In the first version the engine raised "not a real number" because I asked for the `value` of the complex a + bi. In revision 1, a and b are found separately. I guessed the `re`, `im` and `conj` names.
- Q31: straightforward (`suminf`). Reading: the total counts the first drop.
- Q32: straightforward (ordered triples).
- Q33: straightforward (finite range justified by periodicity mod 216). The engine proved there is no feasible point (status ERROR, "no feasible point", independently confirmed). This is the engine's verdict, not a writing fault, so I did not revise. It is unclear how "no such integer" should be shown as an answer.
- Q34: straightforward (two ordered intersection points).
- Q35: straightforward (`limit`).
- Q36: straightforward (integer unknowns 1..22).
- Q37: straightforward (`area2`).
- Q38: revised twice. The first version (exponential condition over R, min and max) and revision 1 (logarithms over R) were both refused: the greatest value could not be shown to be reached. Revision 2 uses a search range [0, 4], with a hand argument that every solution lies there. It then answered [1, 3] within bounds.
- Q39: straightforward. The engine proved the conditions have no real solution (status ERROR, "the conditions have no solution"). Not a writing fault, so I did not revise.
- Q40: revised once. The first version ran out of search budget over R^2 and also asked for a complex `value`. Revision 1 uses a box [-3, 3]^2, justified by |z| = 2, and finds a and b separately.
- Q41: reformulated (inclusion-exclusion by hand).
- Q42: straightforward (`max` with one equation).
- Q43: straightforward (`log2`).
- Q44: straightforward (divisor count).
- Q45: reformulated: I wrote the reflection by hand as two conditions, the midpoint on the line and the segment perpendicular to it. `value [p, q]` (a list) worked.
- Q46: straightforward (labelled beads, ordered draws).
- Q47: revised twice and still refused. All three versions ran out of search budget (60000 boxes): first `re`/`im` over R^2, then the expanded real and imaginary parts, then the collected 2a^2 = 0, 2ab = 6. The answer is probably "no solution", but the engine could not settle it, and I had no revisions left.
- Q48: straightforward (`series`). The result is only an enclosure (0.75 +/- 1.2e-16), not an exact value.
- Q49: revised twice. In the first version (inf and sup, and whether the sup satisfies the condition) the end test was undecided. Revision 1 (max over R) was refused because the greatest value was not shown to be reached. Revision 2 uses a search range [-12, 12], justified in the note, and answers [2, 7], with the left end excluded by the note.
- Q50: reformulated: I wrote a recurrence t(n) = t(n-1) + t(n-3) by hand.
- Q51: reformulated: I took the area as the integral of the absolute difference between the two `realroots` of the intersection equation.
- Q52: straightforward (count of common multiples). Reading: noon itself is excluded and 12:21 is included.
- Q53: straightforward (`min` of |z| on the circle).
- Q54: reformulated: I wrote the expected tosses by hand as Markov-chain equations, assuming the expectation is finite.
- Q55: straightforward (the inverse as the solution of f(x) = f(1) + 1).
- Q56: straightforward, but the engine refused it: the least value is not reached on (1, 4] (inf 2). That matches the question (no minimum exists), so it is not a writing fault and I did not revise. `(1, 4]` is not an allowed domain, so I wrote `[1, 4]` with `given x > 1`.
- Q57: straightforward.
- Q58: reformulated (finite range 1..1000 justified in the note).
- Q59: straightforward.
- Q60: straightforward (`min` of the distance to (x, x^2)).

## Summary

- Straightforward: 35 (Q01 Q03 Q04 Q05 Q06 Q07 Q11 Q13 Q14 Q15 Q16 Q17 Q23 Q25 Q29 Q31 Q32 Q33 Q34 Q35 Q36 Q37 Q39 Q42 Q43 Q44 Q46 Q48 Q52 Q53 Q55 Q56 Q57 Q59 Q60). These had no hand reduction beyond stated readings; Q33 has a short range justification.
- Reformulated by hand (first version, not revised): 16 (Q02 Q09 Q10 Q12 Q18 Q20 Q21 Q24 Q26 Q27 Q41 Q45 Q50 Q51 Q54 Q58).
- Revised: 8. Q08, Q19, Q28, Q30 and Q40 were revised once. Q38, Q47 and Q49 were revised twice. Every revision except Q30's (`value` split) was a hand reformulation. Q08's answer is doubtful.
- Partly not expressible: 1 (Q22): it asks for an exact value, which the language gives only as an enclosure. Q48 has the same limit, but it asks for no exact form. Fully not expressible: 0.
- Total: 35 + 16 + 8 + 1 = 60.
- Lint errors: 0 on the first attempt.
- Final run: 56 answered, 4 not answered. Q33 and Q39 have no solution, proved by the engine. Q56 is refused because its minimum is not reached. Q47 is inconclusive (search budget).
- First run, for comparison: 49 answered, 11 not answered.
- Main difficulties:
  - No documented way to state "solve this inequality" (solution sets). I used min/max or inf/sup with convexity notes, and three of those were refused.
  - No "for every x" inside a condition (Q19).
  - `value` must be real, so a complex answer has to be split (Q30, Q40).
  - The searches over R^2 for complex equations ran out of budget (Q40, Q47).
  - The syntax of `solutions` for several unknowns is undocumented.
  - Without the vocabulary list, library names had to be guessed.
