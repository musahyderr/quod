# Kernel v1 limits

One-page scope and confidence statement for K1, 26 December 2026

|Part|Confidence|Evidence and remaining risk|
|---|---|---|
|1. Rule library|High for the stated restricted lemmas|Standard exact identities and inequalities with explicit hypotheses. No formal proof of the implementation or independent human audit.|
|2. Format|Moderate|Approved-query mismatch, duplicate keys, invalid number types, bad references and the four v3 mutations were tested. C18 export replayed. Independent translation review and new claim_given export checks remain pending.|
|3. Replay|High for the recorded tests, moderate for general use|83 accepted, 50 rejected and 3 open as expected. Additional 3,624 bounded tests. The implementer authored the fixtures too. These counts measure regression behaviour only.|
|4. Published examples|High for the tested inputs|Recomputed root counts, rational enclosures and cyclotomic checks. No new mathematical result, general Mahler solver or verification of prior exclusion receipts.|

**Unverified boundaries**

- The kernel trusts the caller's approved formal query. It cannot certify a translation, an OCR transcription, the identity of a user, the provenance of a file, or an explanation generated later. Correctness of the Python runtime, code and underlying lemmas is assumed.
- Values use rationals, supported series at rational arguments, or one real quadratic field at a time. No general algebraic simplification, arbitrary ranges for trig, complex analysis, dependent-interval refinement, open enclosures, branch inference or general theorem invocation. Syntactic equality of expressions can reject equivalent rewrites.
- Claims use a single all/some quantifier on nonempty bounded closed real boxes with polynomial comparisons. The claim_given profile permits polynomial conjunctions and can certify vacuity. No general guarded implications, nested quantifiers, undefined predicates, empty boxes or infinite induction. IVT and derivative certificates apply to polynomials only. Polynomial factor multiplication does not certify irreducibility. CRT counts conjunctions, not unions.
- Sets support finite rational outer endpoints, polynomial quotients and listed sine/cosine predicates only. No arbitrary piecewise functions, unrestricted periodic input, unbounded rays or infinite discrete output. Parameter partitions count real roots of degree-at-most-two equations in x with polynomial coefficients in a single real parameter. No constraints on x or general quantifier elimination.
- Measure and outside count require monic reciprocal even degree with distinct real trace roots away from ±2. No nonreal trace pairs, repeated trace roots or general complex isolation. The separate [[Published degree 22 diagnostic]] tests the nonreal-trace refusal. Several exterior roots within the accepted class, the empty exterior product and other unsupported classes remain untested. No unpublished data or suspended cases were used.
- This is a local checker, not a hardened server. Use a separate process with CPU, memory and wall-time limits. Built-in ceilings include 1,000,000 combined text characters, 1,000 proof lines, nesting below 100, input polynomial degree ≤128, series order ≤4,096, at most 12 box axes and exponent ≤512. Additional expression, series, chart, phase and grid budgets apply. Large integer costs, platform parsing limits, adversarial resource exhaustion, other Python versions and other operating systems have not been exhaustively tested.
- No Quod source inspection, public release, prior-receipt conversion or new theorem search occurred. Independence here is separation from the original implementation. Both systems could still share the same mistaken mathematical convention.

## Finite enumeration

K1 permits up to eight sources per fold and 100,000 visited generator items
in total, including prefixes of nested loops. The work budget is 2,000,000
units. It charges term visits, ranges, arrangement sizes, position scans,
trial divisors and binomial work. Individual ranges and arrangements are
capped at 100,000 items. Arrangement lengths and positive integer exponents
are capped at 256. Arithmetic checks cap numerator and denominator sizes at
4,096 bits. The separate replay process may stop earlier.

The source adapter covers direct finite expressions, a single direct named
expression and single finite integer searches. Options, promises, ambiguous
binders, arbitrary user functions, general real arithmetic and indirect
compositions are outside this profile. The finite rule relies on the Python
standard library, including itertools for arrangement generation. The engine
also uses itertools. No solver code, candidate list or pruning decisions enter
the kernel.
