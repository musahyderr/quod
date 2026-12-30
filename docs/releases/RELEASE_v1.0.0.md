# Quod language v1.0.0

Tag `language-v1.0.0` (proposed), 30 Dec 2026. Builds on language-v0.5.0.

## Measured
- Blind tests, each with translations and outputs frozen before the key: v3 45 right / 0 wrong of 60, v4 36 / 0 of 60,
  break test 16 / 0 of 40, v5 73 / 0 of 100, **v6 76 / 0 of 100** (87/100 by ChatGPT's categories; all 15 traps refused;
  Quod's D88 exposed an error in the key, confirmed by ChatGPT). About 360 blind questions, 0 wrong answers.
- Gates at this version: full suite, development exam papers (126 independently confirmed / 104 sampled / 80 elimination / 48 engine
  only / 17 abstained), soundness 309 right / 236 refused / **0 wrong** of 545, adversarial, K1, certify, MCP, security.

## New since v0.5.0
- `divisors(n)` by factoring (large n in milliseconds).
- `max < c` / `min > c` decided when the extreme value equals c, by an exact point that satisfies every condition.
- Conditions implied by polynomial equations (factor split, and equations whose sides cancel), so searches over all
  of R finish.
- Defined functions remembered for their arguments when nothing else can change them (recursions such as a(n)).

## Known limits (none of them gives a wrong answer; they give a refusal)
- **Translation is by hand and not checked by the engine.** Quod proves the translated question; a wrong
  restatement would give a certified wrong answer. Not seen in the blind tests so far. Hand restatements are marked
  `note restated by hand`; ChatGPT reviewed the 50 of v5 and v6 and found no translation error, but several notes left out
  conditions or the reason for a search bound. Translator rule 7 now asks for the whole
  reduction in the note.
- **Trust:** many answers are proved by the engine only, or tested rather than proved; the label says which. The
  independent final check does not cover deep recursions, witness comparisons or factor-split conditions.
- **Language:** no functions as values, no statements over all functions, no sets as answers. `s(s - 7)` is a call
  of s, not a product; `i` is the imaginary unit outside a loop.
- **Mathematics:** nested integrals with variable limits; limits of sums or products of n terms; least values over
  unbounded domains that cannot be shown to be reached; claims tight at a point.
- **Speed and precision:** large enumerations (8! with real work per item) and integrals with kinks are slow or
  coarse.
- **Output:** exact answers often print as enclosures (`3.16227766017 (+/- 1.7e-12)` for sqrt(10)); several labels.

## Next
v1.1 output (exact display, one trust line); v1.2 solver (least values on unbounded domains); v1.3 language (sets as
answers, functions as values). A blind test after each.
