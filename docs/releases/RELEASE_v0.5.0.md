# Quod language v0.5.0

Tag `language-v0.5.0`, 30 Dec 2026. 126 commits since language-v0.4.2.

## Measured
- Blind tests since v0.4.2 (frozen translations and outputs before each key): v1, v2, v3 45 right / 0 wrong of 60,
  v4 36 right / 0 wrong of 60, break test 16 right / 0 wrong of 40, **v5 73 right / 0 wrong of 100** (83/100 by ChatGPT's
  categories; all 15 traps refused).
- Gates at this tag: full suite, development exam papers (126 independently confirmed / 104 sampled / 80 elimination / 48 engine only /
  17 abstained), soundness 309 right / 236 refused / **0 wrong** of 545, adversarial, K1, certify, MCP, security: all pass.

## New
- Claims `forall` / `exists` with witnesses and K1 certificates; exact floors and ceilings by rigorous enclosures.
- Opt-in planner (`run.py --plan`), limits of first-order recursions, integer blocks.
- Comparisons `max < c` decided by an exact feasible point; implied conditions by factoring polynomial givens
  (searches over all of R); fast `divisors`.

## Fixed (wrong answers found and removed)
- Audit 81321db findings (critical X01 and the high and medium lists); claim tails on unbounded domains;
  enclosures promoted to integers (now only within 1e-4, labelled as resting on the question's promise);
  scope of outer lets.

## Known limits
- Translation is by hand and is not checked by the engine: a wrong restatement gives a certified wrong answer.
- Not expressible: functions as arguments, statements over all functions. Unsupported: nested integrals with
  variable limits, limits of products of n terms. Slow: large enumerations (v5 C71), integrals with kinks (C25).
- Exact answers often print as enclosures (`7 (+/- 6e-9)`); several trust labels.
