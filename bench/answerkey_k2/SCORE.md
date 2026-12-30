# K2 score (three-way answer-key test, hard), 30 December 2026

Secret block (SECRET.md) matches the committed SHA-256 7ab933ab... (no final newline). It lists 18 planted mistakes.

## The secret block itself has two errors
All three setups, independently, called Q34 and Q40 wrong (right answer 9 for both); the secret says the key is
correct (10 and 7). Settled exactly with SymPy (square-free part, exact real roots / Sturm count):
- Q34: T15+T9-T6-1 has 14 distinct real roots; 9 lie in [-sqrt(3)/2, sqrt(3)/2). Both ends are roots and the right
  end is excluded; 10 would count the closed interval. The right answer is 9.
- Q40: the square-free part has exactly 9 roots in [-2, 2] (neither end is a root). The right answer is 9, not 7.
So the key has 20 wrong answers (18 planted, 2 by accident), scored below against the corrected truth.

## Scores (20 wrong answers, 30 correct)
| Setup | Mistakes caught | Corrections right | False alarms | Unsure | Time |
|---|---|---|---|---|---|
| A, AI alone | 18/20 (Q36, Q48 unsure) | 18/18 (Q50 value only approximate, a false alarm) | 1 (Q50) | 8 | about 7 min |
| B, AI + SymPy | 20/20 | 20/20 | 0 | 0 | 13 min |
| C, AI + Quod | 20/20 | 20/20 | 0 | 1 (Q24, time limit; key correct) | 31 min (about 10 waiting for the lock) |

## Honest reading
- B and C tie on accuracy; SymPy was faster. Quod added a stated proof level per answer (exhaustive or exact on
  the counting questions), but several of C's wrong calls (Q3, Q25, Q31) were only numerically tested, and a few leaned
  partly on the model's own reasoning (Q31 sign, Q34 ends, Q38 peak, Q46).
- The AI alone was strong on structure and even on some 12-decimal values, but missed two counting mistakes and made
  one false alarm. Tools mattered for the big counts (Q36, Q48) in both B and C.
- The test does not show that Quod catches mistakes SymPy misses. It shows Quod matches SymPy on a hard key while
  saying how sure it is, at about twice the time.
- The setups found two errors in the answer setter's own secret key.
