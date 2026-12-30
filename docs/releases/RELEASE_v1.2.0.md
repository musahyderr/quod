# Quod language v1.2.0, 30 December 2026

## Solver
- **Tail bounds instead of a blanket TESTED label** (4dfe98d): least and greatest values on unbounded domains are
  BOUNDED when the far parts are bounded.
- **Elimination** (fix A, 6ee81b9): an equation such as `x*y = 1` or `x + y = 6` first removes an unknown, keeping
  its domain (quod/eliminate.py).
- **Exact quadratic optimum** (fix C, 1d9e624): a degree-2 target over all of R^n with a definite Q is answered
  exactly (quod/quadopt.py).

## Soundness (found by the translator tests)
- A solution whose enclosure meets a point excluded by `!=`, `<` or `>` is refused (T1 Q08).
- A `given` in a question without `var` was never evaluated; a false one is now "no solution" (T1 Q21).

## Translators
- Rule 8: check that the data is consistent and state the check as a `given`.
- Rule 9: never turn a refusal into an answer by rearranging by hand.
- A section on writing common forms; both rules are also in the MCP language help (11984 characters).

## Evidence
- Feature tests (ChatGPT's 30 extreme values, not blind): 12 right, all TESTED at v1.1 -> 17 right, all proved, 0 wrong.
- Translator test T1 (blind, fresh translator, docs only): 57 right, 2 wrong, 1 refused.
- Translator test T2 (blind, after the fixes, 15 traps): 58 right, 0 wrong, 2 refused; traps 13/15 caught.
- Soundness 311 right / 234 refused / 0 wrong; development exam papers unchanged; all gates pass.
