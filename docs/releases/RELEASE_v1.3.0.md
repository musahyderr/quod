# Quod language v1.3.0, 30 December 2026

## Solution sets as answers
- `find s = set x` (0d8605c, quod/realset.py): the exact solution set of conditions in one real unknown, joined by
  and/or/not, whose sides are rational functions of x, possibly inside abs. Answers read like a textbook:
  `2 < x <= 7`, `x < -1 or x > 3`, `no real x`, `every real x`, with exact ends (`1 - 2*sqrt(2)`) or a proved
  enclosure for a root of higher degree. A zero denominator excludes its point. Other forms are refused.
- Independent re-check (12f514a, quod/setcheck.py): SymPy solves the set again and the printed answer is compared
  piece by piece, exact ends by minimal polynomials. Shares no code with the solver; SymPy is optional.

## Evidence
- tests/realset_tests.py: 16 exact sets, all independently confirmed; a deliberately wrong set is caught;
  40 random rational inequalities checked at 2400 random points (38 also confirmed by SymPy, 2 left unsolved by it,
  none contradicted).
- The inequality questions of translator tests T1 and T2 (not blind) now match the keys, confirmed independently.
- Three-way answer-key test K1 (blind): AI alone 16/17 mistakes caught, AI with SymPy 16/17, AI with Quod 17/17,
  no false alarms in any setup. The model alone was already strong; Quod was slower (translation) and differed on
  one inconsistent question. See docs/BENCHMARKS.md.
- Soundness 311 right / 234 refused / 0 wrong; development exam papers unchanged; all gates pass.

## Not in this release
Functions as values (planned for v1.3 in docs/ROADMAP.md) is moved to a later version.
