# Decisions on partial expressions

## Conditions in cases

The provisional rule for the identity proof and its local constant check follows
the evaluator's ordered branches. Require a value throughout the proof range
for each comparison operand used to select a branch. If the proof cannot
establish that, decline the simplification. Do not inspect a branch that a
previous condition excludes everywhere. An open endpoint lies outside the range.

For example, `cases(0/x=0,1,2)` cannot be replaced by 1 on the whole real
line. It can on (0,1). A nested case inside a branch never taken is harmless.

Other choices would require all branches to be defined, even unreachable ones,
or explicitly restrict equality to the common domain. The latter would need
to display excluded points and handle an empty domain. Treating an undefined
condition as false would silently select the default value.

**Decided (31 Dec 2026, v1.0.4): ordered selection, as described above.** This patch leaves general Boolean evaluation
unchanged. For compound guards the proof checks both simple comparisons before
combining their truth values. A future short-circuit rule would need to show
where the second comparison is actually reached.

## Partial Boolean expressions (T13, confirmed)

Every operand of and/or must be defined. A defined false conjunct or true
disjunct does not excuse an undefined operand. Ordered cases keep the rule
above. Patch 07 addresses exposed clipping. This decision also applies where
an implementation shortcut might skip an operand.

## Unused givens (T01, U21, confirmed)

When variables and givens are present and the answer refers to no find
result, require a feasible point. Replay the original conditions and the
declared real bounds at that point. Without a verified point, refuse without
claiming inconsistency. A pick includes its option expressions. A named count
of zero, empty solution list or false existential can still answer a question
about the empty set.

This is a syntactic rule about free references, including through lets and
definitions. It cannot establish that a referenced result matters mathematically.
For example, 0*c + 42 still refers to c. The confirmed rule requires a
feasible point for an unrelated answer. The current dependency check alone
cannot recognise all such algebraic cancellations.

## Target domains (T09, confirmed)

For find value, require a defined value at every solution. A surviving
candidate with an undefined target prevents a proof of a single answer.
The alternative is to restrict the givens implicitly to the target domain,
which can conceal a second root. The stricter reading is confirmed.

For extrema keep the existing restriction to points where the objective
is defined. If all feasible integer points are excluded by the objective,
report that fact without refuting the givens. Requiring the objective
to be defined everywhere would change the meaning of existing extrema.

## Witness totality (T17 and U08, confirmed)

Keep the documented total predicate rule for forall and exists. Require
a defined claim at every feasible point even after a witness is found.
A different convention would allow an existential witness or a universal
counterexample to settle truth even if another feasible point is undefined.
That would require an explicit language change. This decision concerns
find claims. The aggregate any remains existential and can use a defined
witness even when another item has no value.

## Elimination (T28, confirmed)

The assumption that exactly one option is correct applies only to a
result explicitly labelled as elimination. It does not establish equality
between the surviving choice and the requested value.

## Complex vectors (confirmed for 1.1.1)

For vectors of equal length, use the Hermitian inner product
`<a,b> = sum(conj(a[k])*b[k] for k in 0..len(a)-1)`. The first argument
is conjugated. Matrix multiplication stays linear without conjugation.

- `norm(a)` is the nonnegative square root of the sum of squared moduli.
- `dist(p,q)` equals `norm(p-q)`.
- `proj(b,a)` equals `(<a,b>/<a,a>)*a`. The direction a must be nonzero.
  For a = [1,i,1] and b = [0,1,0] the first coordinate is −i/3.
- `dot(u,v)` is real-only. For complex inputs write the intended sum
  explicitly. A component whose imaginary part is proved zero is real.
