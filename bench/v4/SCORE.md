# Benchmark v4: score

Questions and key by ChatGPT (29 December 2026). Translations frozen at de849b8 and outputs at 6906b01, both before the key was seen. Scored by Claude against the key. Engine at 7af5184 (after the v3 fixes).

| Outcome | Count | Questions |
|---|---:|---|
| Right answer | 36 | F01ab F02abc F03abc F05abc F06abc F07abc F08abc F10ab F12abc F13ab F15abc F16ab F18abc F20a |
| Wrong answer | 0 | |
| Right refusal (no answer or ambiguous per key) | 6 | F01c F09a F10c F14b F16c F20b (all six traps) |
| Missed (refused, an answer exists) | 18 | F04abc F09bc F11abc F13c F14ac F17abc F19abc F20c |

42 of 60 handled correctly; 0 false answers. All six no-answer or ambiguous questions were refused, though F01c (search budget) and F09a (no certified feasible point) were refused for a weaker reason than a proof.

## The eighteen misses

- **F04abc:** asymptotics of a nonlinear recursion (a_k - a_k^2); outside the Moebius method.
- **F11abc:** convergence over a set of x cannot be stated; not translated.
- **F17abc:** limits of n times an integral whose integrand and end depend on n.
- **F19abc:** counting over 9! permutations timed out.
- **F09bc:** greatest a under an integral constraint: time limit.
- **F14ac:** a second-order linear recursion with a condition on its limit.
- **F20c:** a continuum of symmetric matrices (value constant on a curve): search budget.
- **F13c:** a bitangent; equal slopes at two irrational points cannot be decided from enclosures, so the count was refused, not answered 2.

## Caveats

- 9 answers are TESTED or BOUNDED by elimination (F02bc, F05abc, F13ab, F18abc rest on enclosures or samples).
- One translator who knows the guards; each question translated once.
- Before the key I reported 39 answered; the correct count is 36.
