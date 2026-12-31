# Kernel v1 contract

The certificate format of the independent checker K1.

## Trust boundary

The caller supplies a separate approved JSON query, pinned to the user's agreed reading. A producer can supply a proof but must never select the approved query. Store the question text, interpretation, revision, domain conventions and proof together at the caller. K1 checks formal mathematics only. Its trusted base is the Python interpreter, standard integer and Fraction operations, JSON decoding, this checker and the mathematical lemmas below. No solver output, library sign, sampled grid, reference answer, or unstated lemma is evidence.

Each UTF-8 JSONL object has exactly three fields `rule`, `inputs`, `result`. No blank lines, duplicate keys, decimals, booleans, nulls or comments. Use JSON integers or signed numerator fraction strings like "-3/7" with positive denominator for rationals. Indices start at 1. The final line has rule equal to the query's first word, inputs [full query, evidence], result the answer. Query equality is structural, including types, except for permutations within each claim_given polynomial as specified below. Only value proofs use preceding steps. Each is bound to earlier inputs and all must feed the conclusion. A single terminal step suffices when the checker reconstructs the entire argument.

ACCEPT means the displayed result follows for that query. REJECT means a malformed or failed certificate, with no conclusion about the opposite. OPEN means unsupported proof, rule or exhausted budget. Both non-acceptances withhold credit. A timeout, interrupted process or missing final line never awards credit. No proof author can register lemmas.

## Values and exact bounds

Queries [floor,E], [exact,E] or [bound,E] consume evidence [last line index]. E is a rational, [op,E,F] with op + - * /, [name,q] for series functions, ["pi"], ["Q",d,a,b] for a+b√d, or ["sqrt",E] for a principal square root in a single real quadratic field. Numeric answers are an integer floor, a rational or Q literal for exact, or a closed rational pair for bound.

* point [q] proves [q,q]. Binary rules + - * / take two earlier interval line indices, reconstruct the ordered expression, then require an enclosure of exact interval arithmetic. Addition and subtraction use extreme endpoints, multiplication the four corners, division the reciprocal of a zero-free interval. Any outward widening is allowed. Floor requires k ≤ lower AND upper < k+1. Exact via intervals requires both ends equal.
* series [name,q,n] uses the first n terms, n ≥ 1. Result is a containing pair. exp at q≥0 uses the Taylor sum from index zero plus a tail between zero and (first omitted term)/(1−q/(n+1)), requiring ratio <1. Negative inputs invert positive enclosures. ln at q>0 uses t=(q−1)/(q+1), twice the odd series in t with denominator 2j+1, absolute tail ≤ 2|t|^(2n+1)/((2n+1)(1−t²)). sin, cos and atan use Taylor terms from j=0 for |q|≤1. The next partial sum brackets the value by alternation, with parity for negative inputs. pi requires q=0 as placeholder, using 16 atan(1/5) − 4 atan(1/239) by Machin's identity on principal branches. Arithmetic uses rational endpoints throughout.
* field [Q literal] asserts that literal. q+ q- q* q/ consume two field indices with identical integer nonsquare d>1. Compute using (√d)²=d and divide by the conjugate norm only if nonzero. sqrt [index] supplies a field candidate whose square equals the input and whose sign is nonnegative. Compare competing terms by squared magnitudes only after separating signs. Each field result is a Q literal. Floor uses the same sign test on both differences. A rational exact answer needs zero radical part. No mixed fields.

## Integer polynomials and arithmetic

Every univariate polynomial is a nonempty list of integer coefficients in ascending order with no trailing zero except [0]. Closed real intervals use [l,h]. The following queries use [] evidence unless specified.

* [sturm,P,l,h,flags] returns the distinct real root count. Flags are "[]", "[)", "(]" or "()". Require nonzero P and l<h. Divide by gcd(P,P′), start with the square-free part and its derivative, then negative exact remainders to zero. Variation ignores zero signs. V(l)−V(h) counts (l,h]. Correct endpoints explicitly. [isolate,P] returns ordered disjoint closed rational brackets with nonroot ends and one root apiece. Check completeness against all roots inside the strict Cauchy bound 1+max |a_i/a_n|. Constants have none.
* [ivt,P,l,h] returns "EXISTS" by continuity and strict opposite endpoint signs, l<h. [monotone,P,l,h] returns "increasing" or "decreasing" if derivative has that strict sign throughout the open interval, by Sturm and a midpoint sign. These rules do not assert uniqueness for IVT or necessity of the derivative condition.
* [factor,P] returns a nonempty list of nonconstant integer factors whose product is exactly P. No irreducibility inference. [resultant,P,Q] returns the determinant of the Sylvester matrix, descending coefficients, Q-degree rows of P first. Both inputs nonconstant.
* [crt,conditions] returns [r,m] with 0≤r<m or "NONE". Each condition is [residue,positive modulus]. Merge using gcd compatibility and modular inversion modulo the reduced modulus, producing the full lcm class. [count,conditions,L,H] counts that class on inclusive integer limits L≤H by floor differences. An empty conjunction is all integers. Divisibility by m is [0,m].

## Claims

[claim,quantifier,box,terms,comparison] asks all or some over a nonempty closed rational box. Each axis is a closed pair. Each term [coefficient,exponents] uses one nonnegative integer exponent per axis. Compare the polynomial with zero via < <= = != >= >. Results are strings "TRUE" or "FALSE". A witness [ "witness", point ] proves some TRUE or all FALSE by substitution. For all TRUE or some FALSE supply ["cover",boxes]. Each subbox must lie inside, and its interval evaluation must imply the required truth on the entire box. Validate coverage by cutting each axis at every face and testing every product of singleton cuts and intervening open segments. Midpoints decide box membership only. This argument covers shared faces and degenerate axes.

### claim_given · base reason only (27 December review build)

Query [claim_given,mode,box,givens,terms,comparison]. Mode is all or some. Use the existing claim polynomial and box syntax. The givens form a nonempty ordered conjunction of [terms,comparison] atoms. Both the externally approved query and the echoed query are validated in full, even for unused conditions. Each sum may permute terms. K1 compares the sorted term lists separately by exponent vector then coefficient token text, preserving multiplicities, zero terms and exact tokens. It evaluates the approved query. Givens, coordinates, comparisons and all other fields remain structurally pinned. No combining or cancellation.

K1 constructs H from all givens followed by the goal for some or its complement for all. Complement pairs are < and >=, <= and >, = and !=. For some TRUE or all FALSE require ["witness",point] satisfying every atom of H at one rational point inside the box. For some FALSE or all TRUE require ["cover",entries] covering the entire original box. This includes excluded points. An empty feasible set entails universal truth and existential falsity only when justified by proof.

Each entry is [closedSubbox,["impossible",i]] where 1 ≤ i ≤ length(H). The enclosure of that one polynomial must exclude all signs satisfying that comparison throughout the subbox. Reuse claim interval arithmetic and full grid coverage including singleton axes. Any point satisfying H would be inside a box that refutes one of its atoms. Thus overlap is harmless. Every entry must be justified, including redundant ones. Unknown reason names such as linear are OPEN. The sum over entries of dimension times (1 + selected term count) is capped at 2,000,000 in addition to existing budgets. See [[K1 claims with polynomial givens]] for background and examples. The optional extension in the proposal is outside this profile.

## Sets and parameter partitions

[set,predicate,l,h,flags,comparison] compares the predicate to zero on the indicated finite interval l<h. Evidence [cuts,signs] includes both outer endpoints, ordered interior breaks and signs on all atoms, including excluded ends. Atom 0 is the first point, 1 the first gap, 2 the next point, and so on. Signs are +, -, 0, X (undefined). Result is the ordered list of all selected atom indices, interpreted together with the cuts. Exclude X even for !=. Flags are applied last.

* ["ratio",P,Q] retains all holes of the original fraction including common zeros. Q must be nonzero as a polynomial. Require no unlisted zero of either nonzero polynomial on any gap by Sturm. Evaluate a sample only then.
* ["cos",k] and ["sin",k] mean cos(kx), sin(kx), k positive integer. Coordinates are rational multiples of π. Rebuild every translated zero (integer phases for sine, half-integers for cosine) and every full-period seam within the domain. Require exactly those cuts plus endpoints. Reduce phase modulo two, classify each endpoint and gap from the standard signs. Continuity and the exhaustive zero list prove completeness across negative and positive translates.

[parameters,A,B,C,l,h] counts distinct real x satisfying A(t)x²+B(t)x+C(t)=0 for t in closed [l,h], l<h. Evidence [cuts] as above. Result is a count per atom, including both endpoints, or "ALL" on an identically zero equation. Certify constant signs of A,B,C,B²−4AC on gaps by absence of roots. Recompute at every cut, including loss of degree. For A≠0 the discriminant yields 0,1,2. For A=0 use the linear or constant equation. No constrained x range.

For ratios and parameters a cut can also be [u,v] strictly between adjacent cuts. It denotes the unique distinct root in that open bracket of the product of the nonconstant projection polynomials. Endpoints of the bracket must be nonroots. Sturm tests identify which factors vanish there. Every other factor has constant sign across the bracket. Brackets must be separated, with rational outer domain ends. Gaps are checked on the residual rational portions including any neighboring rational cuts by separate point checks.

## Published polynomial receipts

[mahler,P], [outside,P] and [noCyclotomic,P] are separate judgements. The last uses [] evidence, nonconstant integer P, answer "TRUE". A primitive m-th root forces φ(m)≤deg P by the cyclotomic degree theorem. φ(m)²/m is a product of p^(e−2)(p−1)² over prime powers, each ≥1 except 2¹ giving 1/2. Thus m≤2(deg P)². Check gcd(P,x^m−1)=1 throughout that finite range, reducing powers modulo P.

The first two require monic reciprocal P of even positive degree 2d. Reconstruct T with P=x^d T(x+1/x) via C₀=2,C₁=y,Cⱼ=yCⱼ₋₁−Cⱼ₋₂. Require d distinct real roots and no T(±2)=0. For |y|<2 the quadratic x²−yx+1 has two unit roots. For |y|>2 it gives one outside, of modulus r>1 with r+1/r=|y|. [outside,P] returns d minus the interior count with [] evidence. [mahler,P] supplies one signed bracket [sign,L,H] per exterior root, sign ±1 and 1<L<H. Transform endpoints by sign times r+1/r and order them. Check disjointness, nonroot ends, one T-root each and exhaustion. The answer [a,b] must contain the product of modulus intervals. This uses the monic product definition of Mahler measure. No decimal table entries are premises.

## Wire details

All arrays in the grammar above stand for JSON arrays. Rule names, operators, status tokens and labels are case-sensitive strings. Variable names in the grammar stand for their values. `atan` denotes real arctangent. The field multiplication and division rule names are `q*` and `q/`, while their expression trees use plain `*` and `/`. Every numeric step's result is a closed pair or a Q literal. A value terminal takes a one-element array containing the final numeric index. Non-value terminal rules are exactly the query tags and have no hidden references. No type coercion between JSON strings, integer tokens and booleans is permitted. Alternative fraction spellings compare by value inside arithmetic, but a query echo or expression must reproduce the approved syntax. The two output formats for rational numbers are integer JSON tokens and strings matching `-?[0-9]+/[1-9][0-9]*`.

The trig comparisons are against zero only. For phase z=kx/π, integer j, the checker adds zeros z=j (sin) or z=j+1/2 (cos) and seams z=2j. It uses the sign of sine at z or z+1/2 in π units modulo two. The box evaluator bounds positive odd powers by endpoint powers and even powers by endpoint extrema plus zero when appropriate. Exponent zero gives the constant polynomial one. Whole-cell truth requires all signs allowed by the resulting closed enclosure to imply the requested boolean. The geometric tail rules require exact ratios and the monotonicity, continuity, Sturm variation, Sylvester determinant, cyclotomic degree and CRT facts stated above. These are trusted mathematical facts without internal formal derivations.

## Finite enumeration

An approved query ['finite', expression] has one terminal with the query echo
and empty evidence. No trace, list of visited cases, claimed size, prefix proof
or subset of the domain is accepted from the producer. K1 evaluates the term
afresh. The result is a rational, a flat ordered list of rationals, or the
string TRUE or FALSE. The forms below use single quotes for exposition.

- Literals use the rational wire format. ['true'] and ['false'] are truth
  values. ['var', i] refers to slot i, zero-based from the outermost binder.
  Each new generator sees the previous slots and appends one new slot.
- ['fold', kind, sources, condition, body] visits the full nested iteration.
  Each source is a term. Integer ranges include both ends. Lists retain order
  and multiplicity. Permutations and subsets select positions without
  replacement, tuples with replacement. A missing permutation length uses
  every position. Positive divisors of |n| are generated in ascending order
  by pairing each divisor up to the integer square root with its cofactor.
  A square root contributes only once. Zero has no supported divisor list.
- Every condition must be Boolean. Count adds one for every non-Boolean item,
  including numeric zero, and for each true Boolean. Sum and product have
  identities zero and one. Empty extrema are undefined. All and any have the
  usual empty identities. A defined true witness settles any even if another
  body is undefined. Otherwise an undefined body prevents a false proof.
  Both operands of and and or must be defined. A partial filter cannot be
  silently used to drop comprehension items.
- find_count counts satisfying assignments. find_solutions preserves order
  and duplicates of the requested projection. find_value requires a nonempty
  constant image. find_min and find_max require an attained value. find_forall
  and find_exists use a Boolean body. An undefined given excludes the point.
  A predicate defined nowhere leaves the search OPEN. A partial numeric
  target cannot certify a value over the remaining assignments.
- Prefix terms use +, -, *, /, ^, neg, abs, mod, C, and, or, not, index, len,
  list, range, divisors, permutations, subsets, tuples, pos, together, adjacent.
  Positions start at zero. The checker requires unambiguous positions and
  tests for a gap-free set of positions. Adjacency is linear, with no wrap.
  ['cmp', comparisons, operands] checks every successive comparison.
  ['rootcmp', op, a, b] compares sqrt(a) with b by sign and exact squaring
  for nonnegative b. Negative a is undefined. floorsqrt and ceilsqrt use
  integer square roots and an exact square test.

The adapter resolves slot names from the original question and requires the
whole answer. It has no access to the solver's enumeration. Unsupported syntax,
a budget stop or an incomplete check cannot earn a mark.
