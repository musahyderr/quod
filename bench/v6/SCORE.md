# Blind test v6: score

100 questions by ChatGPT (D01-D100), four batches of 25. Engine: language-v0.5.0 (main at 7c95a6b and after; no
engine change during the test). Protocol: ChatGPT's key SHA-256 committed first (7c95a6b); each batch's translation
committed and pushed before its run (fe93603, b9d6b75, 2503c5a, 423995e), each batch's outputs before the key
(83626e0, 2541469, 2e73936, 89d13b9). The raw key (`KEY.txt`, LF, final newline) matches the committed SHA-256
f23dc814...df8116c byte for byte.

## Result

| | Count | Questions |
|---|---|---|
| Right answers | 76 | |
| **Wrong answers** | **0** | |
| Traps refused with the reason found | 11 | D05 D11 D17 D29 D40 D46 D54 D67 D79 D86 D94 |
| Traps refused at a time or search limit (reason not found) | 3 | D23 D60 D72 |
| Trap refused only through my translation error | 1 | D34 (`s(s - 7)` read as a call of s) |
| Missed (refused although an answer exists) | 9 | D24 D27 D51 D64 D70 D73 D91 D92 D95 |

All 15 traps refused, none answered. By ChatGPT's categories: standard 56/60, hard 20/25, traps 11/15 with a justified
refusal. Overall 87/100 counting only justified trap refusals (v5: 83/100). 0 wrong of 76 answers bounds the
wrong-answer rate below about 4% (95%, rule of three).

**Key error, D88.** The key says 7/144 (0.0486). Quod answered 0.0347222222222 (+/- 2.3e-14). The exact rational
partial sum of the first 200000 terms is 0.03472222222222218 and every further term is positive with a tail below
1/(3 * 200000^3) < 4.2e-17, so the true value lies in [0.0347222222222, 0.0347222222223] and 7/144 is excluded.
Scored as right; to be confirmed with ChatGPT. (Quod's value agrees with 5/144 numerically; that is not a proof
of equality and is not claimed.)

## Misses by cause

- **Translation errors (mine):** D91, a sanity `check` I wrote with a wrong small value (the engine refused, as a
  failed check should); and D34 above, which happened to be a trap.
- **Not expressible:** D92 (a statement over all continuous functions).
- **Execution limits:** D27 (timeout, 8! permutations with a quadratic record count), D51 (search budget: two
  equations over R whose squares cancel only on paper), D70 (time limit: the recursion a(n) is not memoised).
- **Solver limits:** D73 and D95 (least value over an unbounded domain not proved to be reached).
- **Unsupported mathematics:** D24 (limit of a sum with n terms), D64 (claim undecided at its tight points, as v5 C54).

Scored mechanically against the key (`run_*.jsonl`); a real answer counts as right when it lies within its printed
error bar plus 1e-6 of the key's value.

## Addendum: D88 confirmed by ChatGPT

ChatGPT confirmed that the key's 7/144 was wrong and gave an exact derivation: partial fractions
1/(n(n+1)(n+3)(n+4)) = (1/12)/n - (1/6)/(n+1) + (1/6)/(n+3) - (1/12)/(n+4), two telescoping sums, S = 25/144 - 20/144
= 5/144. Checked here with exact rationals (the decomposition for n = 1..199 and the final sum). Quod's answer
0.0347222222222 (+/- 2.3e-14) contains 5/144. The score above is unchanged.

## Addendum: fixes after the key (not blind)

The score above is frozen. Two general fixes (02aef25), tested on my own examples first, all gates unchanged; rerun
of the original translations, **not blind**: D70 now 415 (defined functions remembered for their arguments; was a
time limit) and D51 now sqrt(10) (an equation whose squares cancel is added in expanded, linear form; was the search
budget). Both match the key. Answers that rest on deep recursion are engine-only: the independent final check has no
such memory and gives up on them.
