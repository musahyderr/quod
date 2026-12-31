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

## Partial Boolean expressions (T13)

**Decided (31 Dec 2026): every operand of and/or must be defined.**

A comparison involving an undefined value cannot establish its own truth.
When evaluation actually clips a domain outside a successful binder, this
patch refuses the result, even if another operand might determine it.
Ordered cases keep the confirmed rule above.

Three choices remain for general and/or. Require all operands to be defined,
evaluate left to right until the result is known, or allow any defined false
conjunct or true disjunct to decide the result regardless of order. The first
is the most conservative for a proof. This patch does not change which
operands the evaluator visits or decide the general policy.

## Unused givens (T01, U21)

**Decided (31 Dec 2026): an answer that refers to no find needs a verified feasible point.**

When variables and givens are present and the answer refers to no find
result, require a feasible point. Replay the original conditions and the
declared real bounds at that point. Without a verified point, refuse without
claiming inconsistency. A pick includes its option expressions. A named count
of zero, empty solution list or false existential can still answer a question
about the empty set.

This is a syntactic rule about free references, including through lets and
definitions. It cannot establish that a referenced result matters mathematically.
For example, 0*c + 42 still refers to c. Other choices are to reject unrelated
answers even for consistent data, to allow unrelated constants regardless of
the data, or to require an explicit feasibility assertion in the language.
