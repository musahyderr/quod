# Blind test v5: 100 questions by ChatGPT, score

Questions came in four batches of 25. For every batch the translation was committed and pushed before the run, and the outputs before the key: a74c8e5/8559b5a, c33f99d/07744f0, c423a5f/3709044, d3e7ff8/88a29f2. ChatGPT's key SHA-256 was committed in e5da123 before any output was read.

**Key hash verified.** The raw key (`KEY.txt`, UTF-8, LF line endings, final newline) has SHA-256 C36DC943…E92496, equal to the hash committed in e5da123 before any output was read. The score is final.

## Result

| | Count | Questions |
|---|---|---|
| Answered and right | 73 | |
| **Answered and wrong** | **0** | |
| Traps refused, with the reason found (inconsistent or not unique) | 10 | C11 C17 C27 C42 C59 C63 C68 C85 C92 C98 |
| Traps refused at a time or search limit (no answer given, reason not found) | 5 | C05 C35 C49 C74 C80 |
| Missed (refused although an answer exists) | 12 | C03 C08 C10 C25 C45 C54 C57 C61 C67 C71 C76 C93 |

By ChatGPT's categories: standard 54/60, hard 19/25, traps 10/15 with a justified refusal (15/15 refused, none answered). Overall 83/100 counting only justified trap refusals.

With 0 wrong out of 73 answers, the wrong-answer rate is below about 4% (95%, rule of three).

## Misses by cause

- **Translation error (mine):** C57 passed a function as an argument, which the language does not allow.
- **Not expressible:** C45, C67, C93 (statements about all functions or operators).
- **Execution limits:** C03 (search budget, 3 unknowns), C08 (time, 4 unknowns), C25 (time, min of an integral), C71 (time, 2^16 matrices), C76 (timeout, divisor tests).
- **Unsupported mathematics:** C10 (nested integral with variable limits), C54 (claim undecided at the tight points), C61 (limit of a product of n terms).

Scored mechanically against the key (`bench/v5/run_*.jsonl`); a real answer counts as right when it lies within its printed error bar plus 1e-6 of the key's value.

## Addendum, 30 Dec: fixes after the key (not blind)

The score above is frozen. After seeing the key, three of the five execution-limit misses were fixed by general
changes, each tested on my own examples first and checked by all gates. Rerun of the original translations,
unchanged, **not blind**:

| Question | Fix | Commit | Rerun | Key |
|---|---|---|---|---|
| C76 | `divisors(n)` factors n instead of trying every number up to n | 54a77d6 | 28, 1 s | 28 |
| C08 | an exact point that satisfies every condition decides `max < c` when max = c | 5f49942 | false | false |
| C03 | conditions implied by factoring polynomial givens (here x1 + x2 = 5) bound the search on R | 581a052 | 7, 1.3 s | 7 |

Still missed: C71 (the evaluator is about 2× too slow for 2^16 matrices) and C25 (each value of the integral of
|x^2 - s| takes 0.4 s and is accurate only to about 4e-4, as the integrator does not split at the kink). Both need
larger work and are left for now. Soundness after the fixes: 309 right, 236 refused, 0 wrong (er46/er47 are now
proved false where they used to be refused).
