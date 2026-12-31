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
| Unrelated binders | an integral elsewhere hid ln(pi-pi) | fixed in patch 07, pending release |
| Boolean conditions | one operand could hide an undefined operand | patch 15 applies strict and/or to expressions, guards and area conditions. Patch 20 also covers partial filters. Legacy scores use --legacy-booleans |
| Undefined parts of an expression | an integral, identity, derivative or condition can ignore a point with no value | open |
| Rational elimination | inverting a quotient or raising it to power zero could lose its poles | fixed in 1.0.4 |
| Tangent | a possible pole disappeared under atan or exponent zero | fixed in patch 08 for direct expressions, pending release |
| Poles | other composed expressions can remove a pole | open |
| Attained extrema | simplification could hide a hole at the proposed minimiser | patch 23 checks original objectives and givens in exact_peak and at_ones, pending release |
| Periodic shortcuts | `floor`, `cases`, `sgn` can give a false period, so a maximum is missed | patch 22 requires a rational affine phase and checks all constraints, pending release |
| Unused givens | a constant answer could ignore inconsistent constraints | patch 09 checks feasibility when no find is referenced, pending release |
| Claim witnesses | a finite irrational bound or open rational end could be ignored | patch 10 checks point and box membership, pending release |
| Linear systems | a possibly singular matrix erased an entire search box | patch 11 distinguishes uncertain and singular determinants, pending release |
| Joint feasibility | overlapping enclosures need not share a solution | patch 12 checks real equality clusters in find value, pending release |
| Multiple readings | equal pick positions masked different values | patch 16 requires the same position and proven equal choices, pending release |
| Declared bounds | epsilon slack accepted nonintegers and probabilities above one | patch 17 removes the slack, pending release |
| Witness domains | early witnesses hid undefined predicates | patch 18 checks totality before returning a witness, pending release |
| Extrema under any | keeping any distinct from strict or lost two attained maxima | patch 21 recognises one witness throughout a box for literal ranges |
| Option separation | close false choices survived elimination | patch 19 tries high precision for closed scalar comparisons. Unresolved elimination still assumes one option is right |
| Value uniqueness | nearby scalar or vector results merged by tolerance | patch 13 removes tolerance merging. A single general nonpolynomial search box can still hide multiple roots |
| "No solution" vs undefined target | undefined targets could hide feasible points | patch 14 covers find value and empty integer objectives, pending release |
| Complex vectors | a nonzero complex vector can get length 0 | open |
| AI interface (MCP) | an integer assumption can be dropped from a verdict | open |
| P08 | fractional orders and jet inputs were truncated, negative orders acted like zero | validate orders and require integer jet literals (patch 24, pending release) |
| P12–P15, P17 | differentiation erased undefined constants or a divergent integral | retain and evaluate the original domain obligation (patch 25, pending release) |
| T29 | a narrow range hid a nonconvergent sine or cosine with unbounded phase | require a vanishing scale or a separate limit argument for detected waves (patch 26, pending release) |
| Q109, Q209, Q306, Q308, Q408, Q508, Q609 | loop indices captured substituted arguments and local bindings changed global values | rename conflicting parameters and indices in lexical scope (patch 27, pending release) |
| Q401, Q406 | cosh was assumed positive for non-real arguments | evaluate exact imaginary multiples of pi and restrict positivity to real inputs (patch 28, pending release) |
| Q501 | disk centres broke ties in the real parts of eigenvalues | recover quadratic real parts exactly and certify adjacent comparisons before indexing (patch 29, pending release) |
| Q111–Q412 (near equality) | negative powers of integer primes introduced floating coefficients into exact claims | keep rational powers exact and refute near misses only with disjoint enclosures (patch 30, pending release) |
| Q110–Q612 (integer extrema) | a later find or attainment check reused the last integer case and its narrowed bounds | isolate each find and restore each candidate group before testing attainment (patch 31, pending release) |

## Other issues

- Some interval results can be labelled EXACT.
- The integer guard and the probability guard use a tolerance.
- The translator brief asks for a dummy `answer 0` on unsupported questions; that answer can be confirmed.
- The trap scorer now requires complete replies and checks printed enclosures. The older blind scores still use the original scorer. Trap p20 uses undeclared x and remains a refusal against a numeric key. The CLI exits 2 for lint errors. Only the documented malformed trap IDs with matching diagnostics can pass that check.
- macOS: since v1.0.3 a watchdog checks worker memory every 20 ms, so a fast allocation can overshoot the limit
  briefly. Windows (job object) and Linux (`prlimit`) limits are enforced by the system.
- Quod is not isolated enough to run as a public online service.
