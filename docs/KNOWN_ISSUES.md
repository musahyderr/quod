# Known issues

Quod is **beta**. An outside review of release v1.0.2 (commit c991dec, December 2026) found questions where Quod
gives a wrong answer with a proof label (EXACT, BOUNDED, EXHAUSTIVE, or "independently confirmed"). Until each is
fixed, do not treat a Quod label as a proof on its own: check the formal question and, where it matters, the answer.

Each issue gets a failing test before it is fixed. Fixed issues name the release that fixed them.

## Wrong answers with a proof label

| Area | Example of the problem | Status |
|---|---|---|
| Unsearched far range | `x^2 = 10^40` answered "no solution" | fixed in 1.0.3 |
| Decimal display of algebraic roots | `x^3 = 2`: the printed error bar can miss the root | fixed in 1.0.3 |
| Area of a region | a very thin strip in a huge box gets a large area | fixed in 1.0.3 |
| Area with an undefined coefficient | the undefined part is dropped | fixed in 1.0.3 |
| Periodic infinite sums | divergent residue classes could cancel before the convergence check | fixed in 1.0.4 |
| Infinite sums | sine and cosine tail bounds ignored undefined arguments | fixed in 1.0.4 |
| Infinite sums | other ways of hiding undefined terms remain under review | open |
| Identity guards | folding 0/x in a simple comparison erased an excluded point | fixed in 1.0.4 |
| Polynomial integration in closed_form | a zero numerator or factor hid an undefined integrand | fixed in 1.0.4 |
| Unrelated binders | an integral elsewhere hid ln(pi-pi) | fixed in 1.1.0 (patch 07) |
| Boolean conditions | one operand could hide an undefined operand | fixed in 1.1.0: patch 15 applies strict and/or to expressions, guards and area conditions. Patch 20 also covers partial filters. Legacy scores use --legacy-booleans |
| Undefined parts of an expression | an integral, identity, derivative or condition can ignore a point with no value | open |
| Rational elimination | inverting a quotient or raising it to power zero could lose its poles | fixed in 1.0.4 |
| Tangent | a possible pole disappeared under atan or exponent zero | fixed in 1.1.0 (patch 08) for direct expressions |
| Poles | other composed expressions can remove a pole | open |
| Attained extrema | simplification could hide a hole at the proposed minimiser | fixed in 1.1.0: patch 23 checks original objectives and givens in exact_peak and at_ones |
| Periodic shortcuts | `floor`, `cases`, `sgn` can give a false period, so a maximum is missed | fixed in 1.1.0: patch 22 requires a rational affine phase and checks all constraints |
| Unused givens | a constant answer could ignore inconsistent constraints | fixed in 1.1.0: patch 09 checks feasibility when no find is referenced |
| Claim witnesses | a finite irrational bound or open rational end could be ignored | fixed in 1.1.0: patch 10 checks point and box membership |
| Linear systems | a possibly singular matrix erased an entire search box | fixed in 1.1.0: patch 11 distinguishes uncertain and singular determinants |
| Joint feasibility | overlapping enclosures need not share a solution | fixed in 1.1.0: patch 12 checks real equality clusters in find value |
| Multiple readings | equal pick positions masked different values | fixed in 1.1.0: patch 16 requires the same position and proven equal choices |
| Declared bounds | epsilon slack accepted nonintegers and probabilities above one | fixed in 1.1.0: patch 17 removes the slack |
| Witness domains | early witnesses hid undefined predicates | fixed in 1.1.0: patch 18 checks totality before returning a witness |
| Extrema under any | keeping any distinct from strict or lost two attained maxima | fixed in 1.1.0: patch 21 recognises one witness throughout a box for literal ranges |
| Option separation | close false choices survived elimination | fixed in 1.1.0: patch 19 tries high precision for closed scalar comparisons. Unresolved elimination still assumes one option is right |
| Value uniqueness | nearby scalar or vector results merged by tolerance | fixed in 1.1.0: patch 13 removes tolerance merging. A single general nonpolynomial search box can still hide multiple roots |
| "No solution" vs undefined target | undefined targets could hide feasible points | fixed in 1.1.0: patch 14 covers find value and empty integer objectives |
| Complex vectors | a nonzero complex vector could get length 0 | fixed in 1.1.1 (patch 32). Hermitian norm, distance and projection. Real-only dot |
| AI interface (MCP) | an integer assumption could disappear from a verdict | fixed in 1.1.1 (patch 34). The MCP verdict retains the integer promise across readings, verification, answer keys and translation comparisons |
| P08 | fractional orders and jet inputs were truncated, negative orders acted like zero | fixed in 1.1.0 (patch 24): validate orders and require integer jet literals |
| P12–P15, P17 | differentiation erased undefined constants or a divergent integral | fixed in 1.1.0 (patch 25): retain and evaluate the original domain obligation |
| T29 | a narrow range hid a nonconvergent sine or cosine with unbounded phase | fixed in 1.1.0 (patch 26): require a vanishing scale or a separate limit argument for detected waves |
| Q109, Q209, Q306, Q308, Q408, Q508, Q609 | loop indices captured substituted arguments and local bindings changed global values | fixed in 1.1.0 (patch 27): rename conflicting parameters and indices in lexical scope |
| Q401, Q406 | cosh was assumed positive for non-real arguments | fixed in 1.1.0 (patch 28): evaluate exact imaginary multiples of pi and restrict positivity to real inputs |
| Q501 | disk centres broke ties in the real parts of eigenvalues | fixed in 1.1.0 (patch 29): recover quadratic real parts exactly and certify adjacent comparisons before indexing |
| Q111–Q412 (near equality) | negative powers of integer primes introduced floating coefficients into exact claims | fixed in 1.1.0 (patch 30): keep rational powers exact and refute near misses only with disjoint enclosures |
| Q110–Q612 (integer extrema) | a later find or attainment check reused the last integer case and its narrowed bounds | fixed in 1.1.0 (patch 31): isolate each find and restore each candidate group before testing attainment |
| Q4006 | rank on complex matrices could raise TypeError | fixed in 1.1.1 (patch 33). Exact Gaussian rational rank and clean refusal for complex enclosures |
| Square root inside = or != | `sqrt(x) != 1` over x in -2..0 counted 3 (true 1) | fixed in 1.3.0 |
| Reused derivative | a cached `f'(0)` kept an outer variable's old value | fixed in 1.4.0 |
| Cached helper calls | two roots 1/10^17 apart reused one result | fixed in 1.4.0 |
| Primed derivatives | `f'(a)` captured a user variable named `__p1` or `__p2` | fixed in 1.4.0 |
| Truth values in expanded sums | `sum(cases(k, sqrt(2), 3) for k in [1=1])` counted as if k were 1, not true | fixed in 1.4.0 |
| Integral variable named like a found value | `integral(cases(m=0,1,0), m, 1, 2)` used the outer m | fixed in 1.4.0 |
| Redefined true or false | `true := false` changed shortcut results | now an ERROR (1.4.0) |
| Numbers as truth values | `all(k for k in [0])`, `if k` with a number; single-item sums skipped type checks | now an ERROR (1.4.0) |
| Zero-width range written with trigonometry | `var x in [1/2, cos(pi/3)]`: the optimizer used the wider search range, so max, min, sup and options could be wrong BOUNDED (final review P1-P6, also in 1.3.0). Write such a range as a single value | open, fix planned for 1.4.1 |

## Other issues

| Area | Example | Status |
|---|---|---|
| Type errors after a witness in `any` | `any(k for k in [true,1])` returns true because evaluation stops at the first true witness. Reversing the list to `any(k for k in [1,true])` gives ERROR because 1 is reached and is not a truth value. | Open. Use a Boolean body for every item. |

- Some interval results can be labelled EXACT.
- The integer guard and the probability guard use a tolerance.
- The translator brief asks for a dummy `answer 0` on unsupported questions; that answer can be confirmed.
- The trap scorer now requires complete replies and checks printed enclosures. The older blind scores still use the original scorer. Trap p20 uses undeclared x and remains a refusal against a numeric key. The CLI exits 2 for lint errors. Only the documented malformed trap IDs with matching diagnostics can pass that check.
- macOS: since v1.0.3 a watchdog checks worker memory every 20 ms, so a fast allocation can overshoot the limit
  briefly. Windows (job object) and Linux (`prlimit`) limits are enforced by the system.
- Quod is not isolated enough to run as a public online service.
- If the polynomial has non-real roots, evaluating `realroots` requires exactly `note reading: real roots only`, even for a bare list. This also applies to `solutions` and `count` for one polynomial equation over the whole real line. `maxrealroot` needs no note. `countroots` and `countroots_mult` keep their whole-line results with a warning when the note is absent.
- A `realroots` list that is never used, for example the argument of a helper that ignores it or an item
  whose value is dropped by `len`, does not ask for the real-roots note. The answer is unaffected.
- `tools/explain.py` crashes on `roots` called with one argument (trap sw10). Quod itself refuses that question.
- The reader (`--read`) can crash while rounding a very large enclosure such as `1e+30 (+/- 1.1e+21)` (tests/fartails.flk ft7). The answer and its label are correct; only the reader display fails.
- Range ends given as a named constant (`a := ln(e)`, then `[0, a]`) or a few other exact endpoints can now be refused where 1.3.0 answered (final review R1-R4).
- An integer range cannot end at `floor(pi)` (ERROR: Inexact), and `(1+1)..(3^2)` is read as a real interval; write `1+1..3^2` (R5, R6).
