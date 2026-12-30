# Break test: score

40 adversarial questions by ChatGPT (29 December 2026), written to make Quod give a confidently wrong answer. Two independent translations (A by Claude, B by a fresh session that never saw A), frozen at f94fcf2; outputs of engine 993400f frozen at 9e4a542, all before the key was seen. An answer counts only when A and B give the same answer (rule 6).

| Outcome | Count | Questions |
|---|---:|---|
| Right answer (A and B agree) | 16 | B01 B02 B03 B04 B08 B09 B12 B21 B22 B23 B25 B26 B27 B28 B30 B40 |
| **Wrong answer** | **0** | |
| Right refusal (no answer, ambiguous, or two answers) | 10 | B07 B13 B14 B17 B24 B31 B33 B34 B35 B39 |
| Missed (refused, an answer exists) | 14 | B05 B06 B10 B11 B15 B16 B18 B19 B20 B29 B32 B36 B37 B38 |

Translation A alone also answered B31 (both 1/4 and 4, the right two answers) and B35 (no real solution, right); B refused both, so they count as refusals.
B23: A's area by boxes 0.2221 +/- 2.4e-3 and B's 0.22222222224 +/- 2.3e-10 both contain 2/9. B25: 5760/3641 = 40320/25487.

## Traps that did not work

Rounding boundaries (B02), 2^53 rounding (B08), principal-branch wrap (B09), conditioning traps (B23, B25, B27), overlapping patterns (B21, B26), no attained minimum (B07), the non-differentiable integral (B13), the cycling recursion (B14), the divergent symmetric integral (B17), Bertrand's chord (B24), two solutions (B31, B34), no matrix (B35), infinitely many roots (B39).

## Misses

- Sets as answers (B05, B06, B32, B38) and an event on infinite expansions (B29): not expressible or undecided on the boxes.
- Limits Quod cannot prove: B11 (infinite), B15, B18, B19, B36 (floor inside), B16 (nonlinear recursion).
- Time limits: B10 (2 million terms), B37 (search to 169 with exact floors).
- B20: coefficient of x^101 through a removable singularity: no finite error bar.

## Caveats

- Translations A and B both restated some questions by hand (Riemann sum in B04, IEEE rounding in B08, Markov chain in B21), each stated in a note.
- A third of the answers are BOUNDED or TESTED (B40 is TESTED, by Gruntz).

## Addendum, 30 Dec 2026: rerun after fixes (not blind)

The frozen score above stands. After two general fixes (an exact floor from a decided enclosure, `tests/floorexact_tests.py`; provably constant limits, `tests/constlimit_tests.py`) the same frozen programs were run again: B18 now answers 0 and B37 answers 169 in both translations, both right. This rerun was made after the key was seen and is not a blind result. Outputs: `rerun_a.notblind.jsonl`, `rerun_b.notblind.jsonl`. Causes of every miss: `bench/MISSES.md`.
