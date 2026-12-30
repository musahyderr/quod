# Soundness ledger

Every wrong answer found in the engine, newest last. "Paper effect" compares the 375 accepted answers of the development exam papers (not published) before and after the fix.

| # | Found by | Wrong answer | Cause | Test | Paper effect |
|---|---|---|---|---|---|
| 1 | author's probe | `area2(y <= sqrt(x - 1), ...)` = 2 (true 1) | the root's box was clipped to its domain in silence | t11 | none |
| 2 | author's probe | `min x` with `ln(2x - 1) <= 5` "reached" at 1/2 | the same, at an excluded end | o5, o7 | none |
| 3 | failing test of a new operator | `count k` with `gdc(k, 6) = 1` = 0, EXACT | every error in a condition on whole numbers counted as false | er1 to er9, er17, er22, er26, sw1 to sw20 | none |
| 4 | audit of 3 | `1/(k - 3) > 0 or k = 3` lost k = 3 | a half without a value ended the whole `or` | er11, er13 | none |
| 5 | audit of 3 | a condition that cannot be decided at a solution was dropped | `continue` in the point check | er27 | none |
| 6 | audit of 3 | `x^2 = 4`, `floor(x) = 1` had the solution 2 | conditions with floor, sgn, rank were not checked at a solution | er28, er30 to er32 | none |
| 7 | audit of 3 | a local maximum 0.0005 from the end of the domain of ln was missing | the step beside it left the domain | er23 | none |
| 8 | independent probes (errors) | `(x^2 - 9)/(x - 3) = 6` had the solution 3; `gcd(k) = 1`, `divisors(k) = 4` and conditions without a value anywhere gave a count | no look at poles; arguments not checked; no value anywhere taken for 0 | sw7, sw11, sw22, sw34 to sw36, er40, er41, er44 | none |
| 9 | training set (firewall F07) | `m > 2` with m = 2 known only as an enclosure was ANSWERED with the value "None" | an undecided truth value was printed as an answer | er46, er47 | none |
| 10 | training set (mega, errors family) | `log(k - 19) <= 3` counted k = 19 | the enclosure of k - 19 reaches past 0, and only its positive part was looked at | er48 to er51 | none |
| 11 | training set (mega, errors family) | a filter with `1/(k - k) = 1` or `divisors(k) = 2` gave the count 0 | another part of the filter was false first and hid the mistake | er53, er54 | none |

Caught before any commit (v0.2, step 4): the new areas by sections gave a false error bar where the boundary has a corner, `y <= abs(x - 1)`; Taylor's formula was used across it. The comparison of the paper answers found it (23 Jan shift 1, Q25: "no solution", right is 77). Tests ar7 and the suite `areas`.

Blind exam of phase 2c (150 question-runs, engine 15772be): no wrong answer at any level.

Found while wiring the core 203a6d4 (nothing wrong was ever released): the core cancels common factors, so `(k/k)/2^k` from k = 0 got the certified value 2 although the term has no value there.
Fixed in the core itself since 19f5a9c, which looks for undefined terms before it cancels; the guard that Quod had in front of it is gone (tests ec101 to ec107, ec117 to ec121).
