# Misses of the blind benchmarks, by cause

Questions Quod refused although an answer exists, in benchmark v4 (18) and the break test (14). The frozen scores in `v4/SCORE.md` and `break/SCORE.md` are unchanged; this file only sorts the misses. Three causes, as ChatGPT proposed:

- **Unsupported mathematics:** the language or the engine has no sound method for it yet.
- **Translation:** the program could have been written so that Quod answers it, or a translation choice caused the refusal.
- **Execution limit:** the method exists, but a time or search budget ran out.

| Question | Topic | Cause | Note |
|---|---|---|---|
| v4 F04abc | asymptotics of a_k - a_k^2 | Unsupported mathematics | nonlinear recursion |
| v4 F11abc | convergence over a set of x | Unsupported mathematics | an answer that is a set; not expressible |
| v4 F14ac | second-order linear recursion with a condition on its limit | Unsupported mathematics | only first-order recursions are solved (quod/recur.py) |
| v4 F17abc | n times an integral with n in the integrand and the end | Unsupported mathematics | limseq cannot take such integrals |
| v4 F13c | bitangent: equal slopes at two irrational points | Unsupported mathematics | equality of two enclosures cannot be proved |
| v4 F19abc | counting over 9! permutations | Execution limit | time limit; a faster counter is possible |
| v4 F09bc | greatest a under an integral constraint | Execution limit | time limit |
| v4 F20c | a continuum of symmetric matrices | Execution limit | search budget; value constant on a curve |
| break B05, B06, B32, B38 | answers that are sets of reals | Unsupported mathematics | Quod returns values, not sets; translations stated parts of the set |
| break B29 | an event on the infinite decimal expansion | Unsupported mathematics | not expressible |
| break B11 | an infinite limit | Unsupported mathematics | limseq refuses infinite limits |
| break B15, B19 | limits of sums and integrals with n in the range or the integrand | Unsupported mathematics | as v4 F17 |
| break B16 | asymptotics of a nonlinear recursion | Unsupported mathematics | as v4 F04 |
| break B36 | floor inside a limit | Unsupported mathematics | limseq with floor |
| break B20 | a series coefficient through a removable singularity | Unsupported mathematics | no finite error bar for coeffs at a filled point |
| break B18 | a limit of a function that is exactly 0 near the point | Unsupported mathematics, fixed later | provably constant limits (tests/constlimit_tests.py); the rerun is not blind |
| break B37 | first n where two floors differ | Execution limit, fixed later | a floor computed from an enclosure lost its exactness (tests/floorexact_tests.py); the rerun is not blind |
| break B10 | counting over 2 million integers | Execution limit | time limit; a periodic count would be instant |

**Totals (32 misses):** unsupported mathematics 24 (of which B18 now fixed), execution limits 8 (of which B37 now fixed), translation 0.

No miss came from a translation error: both translators wrote faithful programs that the engine could not finish or had no method for. The translation risk ChatGPT describes (a program that answers a different question) shows up as wrong answers, not as misses; none occurred in v3, v4 or the break test.
