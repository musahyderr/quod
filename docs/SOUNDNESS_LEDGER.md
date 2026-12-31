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
| 12 | ChatGPT's code review (S02), 30 Dec 2026, in released v1.0.2 | `x^2 = 10^40` was "no solution", proved; `x^2 = 10^36` had 0 solutions and `(x - 1)*(x^2 - 10^36) = 0` the value 1 (TESTED) | the search of an unbounded unknown reaches about e^40 = 2.4e17; a tail beyond that which could not be ruled out only lowered the level to TESTED, and an empty search was then taken as proof | ft1 to ft5 | not measured (no development exam papers here) |
| 13 | found while fixing 12 | `(x - 1)*(x - 10^15) = 0` and `(x - 10^15)*(x + 10^15) = 0` lost their large roots: count 1 and 0 (TESTED) | at 10^15 a root cannot be told from its neighbours; a cut-short fine search kept an arbitrary box, and the "pole, not a root" test compared it with the cluster's midpoint | ft8 (now refused) | not measured |
| 14 | outside review of c991dec (T11), 30 Dec 2026, in released v1.0.2 | `x^3 = 2` set: `x = 1.25992104989 (+/- 3.4e-13)`, EXACT, independently confirmed; the printed interval misses the root (as for every irrational non-quadratic endpoint) | the centre was rounded to 12 digits, but the radius was half the isolating interval, smaller than the rounding error | realset_tests: printed interval encloses the root (6 cases) | not measured |
| 15 | outside review of c991dec (S01-S20), 30 Dec 2026, in released v1.0.2 | `area2(x < 3, x, 1/3, 1/3 + 1/10^30, y, 0, 10^18)` about 111, BOUNDED (true 1e-12); an undefined coefficient (`0*y*ln(0)`) dropped, area 1/2; reversed bounds gave area -1 | area2 subdivided the outer box of rounded endpoints and counted it as inside; constant parts were not checked for a value | review_area_tests (S01-S20) | not measured |
| 16 | review of v1.0.3 | R03, `suminf(1-2*mod(k,2)+1/2^k,k,0)` gave 2 EXACT although partial sums approach 2 and 3 along different subsequences | the engine combined terms before checking convergence. Now it sums each residue class separately | review_regroup_tests (R01–03, R11, R15 and variants) | not measured |
| 17 | review of v1.0.3 | R04 and R10, `identity(cases(0/x=0,1,2),1,x)` gave true EXACT even at a pole | comparison folding skipped the domain check. Now check both operands on the range and descend only into the selected branch | review_partial_identity_tests (R04, R10, R14 and variants) | not measured |
| 18 | review of v1.0.3 | R05 and R06, `closed_form(0,integral(0*ln(0),x,0,1))` gave true EXACT | folding first erased a domain error. Now polynomial recognition must succeed on the unfurled integrand | review_integrand_tests (R05, R06, R12 and variants) | not measured |
| 19 | review of v1.0.3 | R07–R09, a minimum of 0 for `(1/(1/y))^2` with x=y | inversion and nonpositive powers lost a denominator. Only discard one that is provably nonzero on the domain | review_pole_tests (R07–09, R13 and variants) | not measured |
| 20 | review of v1.0.3 | T12, a BOUNDED sum even though `sin(1/(k-100))` is undefined at 100 | bounding sine by 1 skipped its argument. Check definedness on the integer range from the start of the series | review_series_domain_tests (T12 and variants) | not measured |
| 21 | release gate review of v1.0.4 | a missing reply could pass and an interval missing 1 by more than its radius scored right | require the whole corpus in order, verify printed radii against exact or enclosed keys and separate matches from proof claims | review_gate_tests | 310 matches on v1.0.4, 311 on both saved v1.0.3 runs |
| 22 | T13 | an unrelated integral allowed ln(pi-pi)<1 to be called true | count domain probes only during the binder that handled them, check integral limits separately and skip caching clipped values | review_binder_scope_tests | see patch report |
| 23 | T14, U20 | atan(tan(pi/2)) had a finite enclosure and tan(pi/2)^0 gave 1 | record a possible domain violation before returning the entire line | review_tangent_tests | see patch report |
| 24 | T01, U21 | a constant was independently confirmed on impossible data | require and replay a feasible point when no find is referenced, including unused counts | review_unused_tests | see patch report |
| 25 | T02, T03 | 1 witnessed x = 1 on [sqrt(2),2] and 1/3 witnessed equality on (1/3,1] | separate search from membership and retain exact rational open ends | review_endpoints_tests | see patch report |
| 26 | T04, T05 | a singular endpoint of linsolve erased feasible witnesses and counterexamples | return uncertainty when equality of the determinant to zero is undecided | review_matrixbox_tests | see patch report |
| 27 | T06 | nearby inconsistent equations produced a BOUNDED value | verify a common root before accepting a real solution cluster | review_common_root_tests | see patch report |
| 28 | T07 | distinct nearby results merged into one BOUNDED value | compare exact entries, separate disjoint images and require a reason to merge overlapping ones | review_value_unique_tests | see patch report |
| 29 | T09 | a target outside its domain erased feasible solutions | separate value evaluation from exclusion by the givens | review_target_domain_tests | see patch report |
| 30 | T10 | partial Boolean conditions disagreed across sets, counts and direct evaluation | require every operand to be defined, including in area conditions | review_boolean_domain_tests | see patch report |
| 31 | T15 | pick answers at the same index concealed different choices | compare selected values in the engine and again on replay | review_reading_pick_tests | see patch report |
| 32 | T16, U01 | narrow nonintegers and out-of-range probabilities passed expect | use inclusion or exact identity, refuse uncertain overlap | review_integer_guard_tests | see patch report |
| 33 | T17, U08 | a witness concealed a later undefined point | check predicate domains before accepting a witness | review_claim_total_tests | see patch report |
| 34 | T28 | a false near match survived elimination | try rigorous separation before keeping an undecided option | review_option_separation_tests | see patch report |
| 35 | T10 follow-up | two filters still had pre-decision answers and o1 required refusal | require strict filter domains and the correct attained maximum for o1 | review_filter_convention_tests | see patch report |
| 36 | T10 coverage | er24 and er25 lost attainment after preserving any | prove one item holds on the full candidate box | review_any_extrema_tests | see patch report |
| 37 | P03, P04, P09, P19 | a derivative between jumps implied a false period | check structural periodicity and certify simple step extrema on the original line | review_phase_domain_tests | see patch report |
| 38 | P05, P22 | a cancelled pole made an unattained infimum look like a minimum | recheck the original objective and constraints at algebraic extremum candidates, keeping structurally identical closed endpoints (q16) | review_peak_domain_tests | see patch report |
| 39 | P08 | fractional orders and jet inputs were truncated, negative orders acted like zero | validate orders and require integer jet literals | review_derivative_order_tests | see patch report |
| 40 | P12–P15, P17 | differentiation erased undefined constants or a divergent integral | retain and evaluate the original domain obligation | review_derivative_domain_tests | see patch report |
| 41 | T29 | a narrow range hid a nonconvergent sine or cosine with unbounded phase | require a vanishing scale or a separate limit argument for detected waves | review_oscillation_tests | see patch report |
| 42 | Q109, Q209, Q306, Q308, Q408, Q508, Q609 | loop indices captured substituted arguments and local bindings changed global values | rename conflicting parameters and indices in lexical scope | review_lexical_names_tests | see patch report |
| 43 | Q401, Q406 | cosh was assumed positive for non-real arguments | evaluate exact imaginary multiples of pi and restrict positivity to real inputs | review_imaginary_cosh_tests | see patch report |
| 44 | Q501 | disk centres broke ties in the real parts of eigenvalues | recover quadratic real parts exactly and certify adjacent comparisons before indexing | review_eigen_order_tests | see patch report |
| 45 | Q111–Q412 (near equality) | negative powers of integer primes introduced floating coefficients into exact claims | keep rational powers exact and refute near misses only with disjoint enclosures | review_exact_claims_tests | see patch report |
| 46 | Q110–Q612 (integer extrema) | a later find or attainment check reused the last integer case and its narrowed bounds | isolate each find and restore each candidate group before testing attainment | review_find_scope_tests | see patch report |
| 47 | Complex vectors | bilinear squares could cancel and projection used the wrong complex coefficient | sum squared moduli, conjugate the direction in projection and reserve dot for real vectors | review_complex_vectors_tests | see patch report |
| 48 | Q4006 | rank sent a complex minor to real interval conversion and raised TypeError | compute twice the rank via real and imaginary rational blocks or refuse nonexact complex entries | review_complex_rank_tests | see patch report |
| 49 | D11 (MCP integer promise) | an integer selected from an enclosure could be presented as proved when MCP or alternative readings dropped its basis | keep the basis on readings and MCP responses, label the promise and withhold unconditional grading and comparison | review_mcp_integer_tests | see patch report |

Caught before any commit (v0.2, step 4): the new areas by sections gave a false error bar where the boundary has a corner, `y <= abs(x - 1)`; Taylor's formula was used across it. The comparison of the paper answers found it (23 Jan shift 1, Q25: "no solution", right is 77). Tests ar7 and the suite `areas`.

Blind exam of phase 2c (150 question-runs, engine 15772be): no wrong answer at any level.

Found while wiring the core 203a6d4 (nothing wrong was ever released): the core cancels common factors, so `(k/k)/2^k` from k = 0 got the certified value 2 although the term has no value there.
Fixed in the core itself since 19f5a9c, which looks for undefined terms before it cancels; the guard that Quod had in front of it is gone (tests ec101 to ec107, ec117 to ec121).
