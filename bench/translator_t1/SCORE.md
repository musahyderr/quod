# Translator test T1: score (key seen 30 Dec 2026, after every translation and output was committed)

Key: `KEY.md`, SHA-256 matches `KEY_SHA256.txt` (text without a final newline). Translator: a fresh AI session that
read only `docs/LANGUAGE.md`. Revisions were made after seeing the engine's outputs but before the key, so both runs
are blind with respect to the answers.

| Run | Right | Wrong | Refused |
|---|---|---|---|
| First attempt (`run_t1.jsonl`, frozen in 9515017) | 51 | 1 (Q21) | 8 |
| Final, after revisions (`run_t1_final.jsonl`) | 57 | 2 (Q08, Q21) | 1 (Q47) |

"Right" includes the verdicts that match a trap: Q14 (no circle: empty list), Q28 (least value 8, so no solution),
Q33 (no feasible point, independently confirmed), Q39 (no solution), Q56 (refused: the least value is not reached).

By kind: tricky wordings 10/10 right. Traps 5/8 caught (Q14, Q28, Q33, Q39, Q56); Q47 refused (search budget);
Q08 and Q21 wrong.

## The two wrong answers
- **Q21 (EXACT, -7).** Translation error: the translator computed 100 - (72 + 65 - 30) and never checked that the
  figures are consistent (at least one activity = 107% > 100%). The engine proved the arithmetic it was given. This is
  the failure the engine cannot see: a wrong question proved exactly.
- **Q08 (TESTED, about 2).** The first, literal version was refused near the pole x = 2 (honest). The revision
  multiplied out by hand and added `x != 2`; the reported root 2.00000000642 (+/- 7.2e-8) has an enclosure that
  contains the excluded point 2, at a double root of the multiplied-out equation. Engine weakness: a reported solution
  whose enclosure meets a point excluded by `!=` should be refused, not listed. Labelled TESTED (not proved).

## What this measures
On 60 unseen questions in natural wording, a fresh AI using only the documentation got 57 right on its final
attempt; both wrong answers came from a translation step the engine could not check (one hand restatement dropped
a consistency check, one hand reformulation turned a refusal into a wrong tested answer). The difficulties the
translator recorded are in `notes.md`.

## After the fixes (not blind: the key had been seen), `run_t1_fixes.jsonl`
Same translations (`t1.flk`), engine with two fixes:
- `Solver.off_excluded` (quod/solve.py): a solution whose enclosure meets a point excluded by `!=`, `<` or `>` is
  refused. Q08 is now refused ("a solution near x = 2.000000006 may be a point the conditions exclude").
- `compute` (quod/program.py): a `given` in a question without `var` was skipped. Found while scoring Q21: with
  `given sport + music - both_ <= 100` the program still answered -7, "Proved exactly". A false one is now
  `No solution`.
Q21 itself is unchanged: its translation states no check. Translator rules 8 (state data checks as `given`) and 9
(never turn a refusal into an answer by rearranging by hand) were added to docs/LANGUAGE.md.
Result: 57 right, 1 wrong (Q21, a translation without the consistency check), 2 refused (Q08, Q47).
