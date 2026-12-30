# Known issues

Quod is **beta**. An outside review of release v1.0.2 (commit c991dec, December 2026) found questions where Quod
gives a wrong answer with a proof label (EXACT, BOUNDED, EXHAUSTIVE, or "independently confirmed"). Until each is
fixed, do not treat a Quod label as a proof on its own: check the formal question and, where it matters, the answer.

Each issue gets a failing test before it is fixed. Fixed issues name the release that fixed them.

## Wrong answers with a proof label

| Area | Example of the problem | Status |
|---|---|---|
| Unsearched far range | `x^2 = 10^40` answered "no solution" | fixed in the next release |
| Decimal display of algebraic roots | `x^3 = 2`: the printed error bar can miss the root | fixed in the next release |
| Area of a region | a very thin strip in a huge box gets a large area | fixed in the next release |
| Area with an undefined coefficient | the undefined part is dropped | fixed in the next release |
| Periodic infinite sums | divergent residue classes could cancel before the convergence check | fixed after v1.0.3 |
| Infinite sums | sine and cosine tail bounds ignored undefined arguments | fixed after v1.0.3 |
| Infinite sums | other ways of hiding undefined terms remain under review | open |
| Identity guards | folding 0/x in a simple comparison erased an excluded point | fixed after v1.0.3 |
| Polynomial integration in closed_form | a zero numerator or factor hid an undefined integrand | fixed after v1.0.3 |
| Undefined parts of an expression | an integral, identity, derivative or condition can ignore a point with no value | open |
| Rational elimination | inverting a quotient or raising it to power zero could lose its poles | fixed after v1.0.3 |
| Poles | other composed expressions can remove a pole | open |
| Periodic shortcuts | `floor`, `cases`, `sgn` can give a false period, so a maximum is missed | open |
| Domains and endpoints | a witness outside a finite domain, or an open rational endpoint, can be accepted | open |
| Linear systems | a possibly singular matrix can lead to a wrong claim | open |
| Value uniqueness | two different values close together can pass as one value | open |
| "No solution" vs undefined target | an undefined target can be reported as "no solution" | open |
| Complex vectors | a nonzero complex vector can get length 0 | open |
| AI interface (MCP) | an integer assumption can be dropped from a verdict | open |

## Other issues

- Some interval results can be labelled EXACT.
- The integer guard and the probability guard use a tolerance.
- The translator brief asks for a dummy `answer 0` on unsupported questions; that answer can be confirmed.
- The benchmark scorer and the test runner accept some intervals that miss the true value, so "0 wrong" is weaker
  than it looks. A stricter scorer is planned.
- macOS: since v1.0.3 a watchdog checks worker memory every 20 ms, so a fast allocation can overshoot the limit
  briefly. Windows (job object) and Linux (`prlimit`) limits are enforced by the system.
- Quod is not isolated enough to run as a public online service.
