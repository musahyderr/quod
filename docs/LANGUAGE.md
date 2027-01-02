# The Quod language

Use `quod_language_help` for syntax, `restate_quod` to read the program back, `lint_quod` for warnings and `check_quod` to run it.

Quod states a mathematics question precisely; the engine computes the answer and says how strong the evidence is. An AI writes the program, and the engine is the referee.

## A question

Save new programs as `.quod`. Existing `.flk` files work with the same commands.

```
question 15
f(x) := integral((t^2 - 8t + 15)/exp(t), t, 0, x^2)
pick OPT = [len(localmaxima(f)), len(localminima(f))]
options [3, 2] | [2, 2] | [2, 3] | [1, 3]
end
```

## Statements

`e`, `pi`, `inf`, `true` and `false` are reserved values. You can still bind `i`.

| Statement | Meaning |
|---|---|
| `f(x) := e` | define a function |
| `a := e` | name a value |
| `var x, y in D` | unknowns; `D` is `R`, `[a, b]`, `(a, inf)` or an integer range `m..n`; mix domains with `var s in [0, 1], h in R` |
| `bound n in L..U because not (G)` | all integers, using a finite search only after proving that G fails outside it |
| `given c` | a condition on the unknowns; `and` splits it into separate conditions |
| `derived c := e because COND` | a constant that you worked out by hand, with the condition from the question that proves it. Without a proof every answer of the question is TESTED |
| `find v = value e` | the value of `e`, which must be the same at every solution |
| `find v = solutions x` / `count x` | all solutions / how many |
| `find s = set x` | the exact solution set of one real unknown (rational, `abs`) |
| `find v = max e` (`min`) | the greatest (least) value; refused unless it is proved to be reached at a point. Over `R` or `(a, inf)` the far parts are bounded too, so the answer is proved (BOUNDED), not only tested; with an equation it is TESTED unless the best point is certified to satisfy it. An equation such as `x*y = 1` (x, y > 0) or `x + y = 6` first removes an unknown, keeping its domain. One equation between the unknowns is allowed: `given x + y = 10` |
| `find t = forall c` (`exists c`) | a claim over the unknowns and their givens: `true` or `false`, proved by a witness (a point or a box) or by deciding `c` on every piece of the domain. A claim with no value somewhere in the domain is refused; one that boxes cannot settle is undecided. Write an implication as `not (p) or q` |
| `find v = sup e` (`inf`) | the bound of the values, reached or not |
| `ode y(x): y' = e, y(x0) = v` | a differential equation of order 1 or 2 (`y(x0)`, and `y'(x0)` for order 2, at one point); then `y(t)` is a value |
| `answer e` | what is asked |
| `options a \| b \| c \| d` | multiple choice: exactly one option must match the answer |
| `pick c` | multiple choice by a condition on `OPT` |
| `integer` | numerical-answer question: an exact whole number is answered as it is; an enclosure is answered only when it lies within 1e-4 of one whole number, with `basis` saying the answer rests on the question's promise; otherwise refused |
| `note reading: ...` | a reading the translator chose; it is shown and reviewed |
| `reading A: <statement>` | the statement belongs to reading A only (see Guards) |
| `expect <bound>` | a sanity bound the answer must meet (see Guards) |
| `check c` | a condition tested after answering; `ANS` is the answer (see Guards) |

### Hints: proposed solutions

`hint x = 3/2, y = -1` proposes one solution of the conditions on `var` unknowns. A hint is untrusted: it is
used only when the engine proves that a small box around it holds exactly one solution (Krawczyk) which
satisfies every `given`. The search then skips that box. Everything else is still excluded as before, so a
wrong, partial or missing hint never changes a verdict; it can only be ignored. Values are written numbers
(`+ - * / ^`, no functions). Nothing is certified where the conditions are not smooth, at a repeated root, or
where an irrational root has more equations than unknowns. `certified` in the result counts the roots used.

## Long runs

`QUOD_CPPCHECK` and `QUOD_CKPT_INTERVAL` accept the same settings as `FLK_CPPCHECK` and `FLK_CKPT_INTERVAL`. The `QUOD_` name takes precedence. If either C++ setting is `required`, replay remains mandatory. Use `--checkpoint` or `--resume` to enable saving or resuming.

`run.py --checkpoint FILE.quod` saves long searches to `FILE.quod.*.ckpt`; `run.py --resume FILE.quod` continues
from them, with the full time limit again, so a question that timed out goes on where it stopped. A checkpoint
of another program text or engine version, or a damaged one, is refused. The files are local state and are
trusted like the engine's own files: do not resume one that somebody else gave you.

## Expressions

- **Numbers.** Exact rationals (`7/12`, `0.1`) and the constants `pi`, `e`, `i`, `inf`.
- **Operators.** `+ - * / ^`, and comparisons that chain: `0 < x <= 1`.
- **Implicit multiplication between adjacent tokens:** `2x`, `3pi`, `2(x+1)`, `(a)(b)`, `(a)b`, `2[1, 0]`.
  - `t[1]` is indexing, never a product.
  - A space never multiplies: write `x*y`.
- **Lists and vectors.** `[a, b, c]`, indexed from 0 (`v[0]`); a matrix is a list of rows.
- **Comprehensions.** `sum(e for k in 1..n if c)`; also `prod`, `count`, `list`, `set`, `all`, `any`, `max`, `min`. `sum(L)` and `prod(L)` also take a plain list.
- **Derivatives.** `f'(x)` and `f''(x)` for a defined `f`, or `deriv(e, x, a [, n])`. A derivative is given only where it certainly exists. Between their joints `cases`, `floor`, `ceil`, `frac`, `sgn` and `mod` are differentiated piece by piece. At a joint or a corner the first derivative at an exact point is taken from its definition: it is given if both one-sided slopes agree (TESTED), and refused if they differ, at jumps, at an end of the domain, and for `max` and `min` of a list. A solution of `given f'(a) = c` that lies on a joint or a corner is refused too. `localmaxima` and `localminima` find extreme points at corners, but refuse functions with `cases` or `sgn`, which may jump.
- **Special forms.** Each binds its own variable:
  - `integral(e, t, a, b)`
    An integral is an enclosure (BOUNDED), refined until its width is below 1e-9 of its size. If the answer is a comparison that this leaves undecided and it rests on an `integral`, the answer is evaluated again with that tolerance 10x smaller each round, down to 1e-13, within the question's time limit. It is decided or still refused; the level stays BOUNDED. A singular end that the engine refuses is still refused: write the singular part out by hand (for example ln(4 sin u) = ln(4u) + ln(sin(u)/u)).

**Comparisons beyond 16 digits.** Numbers such as `cbrt(7)`, `sqrt(11) + sqrt(13)`, `exp(pi*sqrt(67))`, `ln(7)`, `log(7, 2)` and `2^(5/7)` are normally enclosed to about 16 digits. If a comparison in the answer (alone, in a list, or joined by `and`, `or`, `not`) is still undecided, it is evaluated again with rigorous enclosures (quod/hiprec.py), doubling the precision up to 32768 bits within the question's time limit. Allowed are numbers, `+ - * / ^`, `sqrt`, `cbrt`, `root`, `exp`, `ln`, `log`, `log2`, `log10`, `abs`, `pi`, `e`, and lets built from these. Anything else (a variable, `sin`, a defined function) leaves the comparison undecided. Such an answer is BOUNDED. `<`, `<=`, `>`, `>=` and `!=` can be proved this way, and `=` can be proved false, but never true: `sqrt(12) + sqrt(27) = sqrt(75)` is exact algebra or a refusal, never numeric closeness.
  - `limit(e, x, a [, side])`
  - `suminf(e, k, a)`
  - `roots(e, x [, lo, hi])`
  - `localmaxima(f)` and `localminima(f)`
  - `coeffs(e, x, deg)`, or `coeffs(e, x, deg, start, step)` with exact rational start and step. EXACT if the coefficients are rational, else TESTED
  - `area2(c, x, a, b, y, c0, d0)`
  - `identity(c, x)`
  - `cases(c1, v1, ..., else)`
- **Library.** Everything else is in `quod/stdlib.flk`. The complete list of names is `docs/VOCABULARY.md`, generated from the engine.

### Choosing the root domain

Use the question's explicit wording first.
For an unqualified polynomial sum, product, root count or Vieta question, use **all complex roots with multiplicity**.
Respect explicit domains and requests for distinct solutions or elements.
`countroots` and `countroots_mult` count real roots only. The second includes repeats.
`realroots` and `complexroots` list distinct roots.

For `p(x) := x^2 + 2x + 5` use `powersums(p(x), x, 1)[0]` for the sum and `sum(unitcircle(p(x), x))` for the count.
The three counts inside, on and outside the unit circle include every root with its multiplicity.
For known degree `d`, set `a := coeffs(p(x), x, d)` and use `(-1)^d*a[0]/a[d]` for the product.
If the polynomial has non-real roots, evaluating `realroots` requires exactly `note reading: real roots only`, even for a bare list. This also applies to `solutions` and `count` for one polynomial equation over the whole real line. `maxrealroot` needs no note.
The dedicated real counts keep their answer and display “Real roots only. This polynomial also has non-real roots.” without that note.

## How the engine treats some forms

- **A quadratic over all of R^n** (`find m = min` or `max` of a polynomial of degree 2, every unknown in `R`, no condition left after removing unknowns through equations) is exact: when Q or -Q is positive definite (by its leading minors), the one critical point gives the least or greatest value exactly, since f(x) = f(x*) + (x - x*)^T Q (x - x*). A singular or indefinite quadratic is left to the search.
- **`a := e` that does not mention an unknown** is computed once per question. An integral named once is not recomputed for every candidate.
- **A defined function is remembered for its arguments** when nothing else can change its value: no name its body reads (or what it calls, or the lets it reads) is bound where it is called. A recursion such as `a(n) := 3a(n - 1) - 2a(n - 2)` then takes one call per n. A function that reads a caller's name, a loop index or an unknown is evaluated every time. The independent final check does not remember, so an answer that rests on a deep recursion is usually confirmed by the engine only.
- **Linear algebra on rational matrices** (`det`, `linsolve`, `inv`, `adj`, `rank`, `nullspace(A)`, `eigenvalues(A)`) is exact; with python-flint installed it is fast, and every library result is re-checked (`quod/linalg.py`). `eigenvalues(A)` lists every eigenvalue with its multiplicity, ordered by real then imaginary part: rational ones exactly, others as enclosures (BOUNDED). `eigenvalues` and `nullspace` are refused without python-flint.
- **A 0/0 `limit` at an exact point** is rewritten by L'Hopital's rule into an exact expression. Inside `given` it then becomes an ordinary equation in the unknowns. Other limits need a proof (TESTED): bounds that hold on a whole neighbourhood of the point, with 0/0 and infinity/infinity by the mean value theorem. Powers that cancel or grow are separated first, so `limit(sqrt(x^2 + x) - x, x, inf)` is 1/2 and `limit((1 + 1/x)^x, x, inf)` is e. Without a proof the answer is INCONCLUSIVE, never a guess: a limit through `det` of more than 4 rows, or through `linsolve` with a matrix that is not constant, is refused (a constant non-singular matrix is written out first). `limseq(e, n)` is the limit for real n, so `(-1)^n` or a recursion is refused.
- **Limits of functions made of `exp`, `ln` and powers** (`x^(1/x)`, `ln(x)^10/x^(1/100)`, `(3^x + 5^x)^(1/x)`) are found by Gruntz's algorithm.
  It needs exact numbers and no other unknown. It refuses an infinite limit, and a constant whose sign it cannot prove.
- **An extreme value compared with a number** (`find m = max ...`, then `answer m = 1/e` or `m >= 3`) is decided also when the two are equal, if that can be proved:
  one unknown and a reached value, or a sum of products of powers of positive unknowns whose least value lies where all of them are 1 (`a/b + b/c + c/a`). Else it is refused.
  One side is also decided by a point: if an exact point (the best one found, rounded to simple fractions) satisfies every `given` exactly and reaches c, then max >= c, so `m < c` is false and `m >= c` true (for min: `m > c` false, `m <= c` true). `m > c` for a max, and `m = c`, still need the proof above. Integer unknowns are not used this way.
- **Conditions implied by polynomial equations.** Before a search, `given`s that are polynomials with rational coefficients are combined: an unknown that one equation gives outright is put into the others, the results are factored, and a factor that contradicts a `given` is ruled out; a single remaining factor is added as a condition. An equation whose sides cancel to a lower degree (`h^2 + k^2 = (h - 6)^2 + (k - 2)^2`) is added in expanded form too. Only consequences of the `given`s are added, so the solutions are the same; a search over all of R can then leave out far regions. Needs python-flint.
- **`suminf`** is exact when every term is a polynomial in k times powers such as `7^k`, and has proved error bars when such terms bound it (`cos(k)/2^k`). Every other sum is refused (`1/k^2`, `1/fact(k)`, telescoping sums): write the closed form or a partial sum yourself and say so in a note. A sum that diverges has no value.
- **`integral`** has a proved error bar, also with a logarithmic or algebraic singularity (`ln(x)`, `1/sqrt(x)` at 0) and with an end `inf` or `-inf`.
  A singular point inside the range is found if it is rational. A proved divergence is refused with "the integral diverges"; there are no principal values.
  Refused too: integrals that converge only by oscillation (`sin(x)/x` up to `inf`) or through logarithms (`1/(x*ln(x)^2)`).
- **`area2`** is sharp (about 9 digits) if the condition is an `and` of comparisons that are linear in x or y, a bounded `abs`, or a conic such as `x^2 + y^2 <= r^2`.
  Then it may also stand in a `given` with an unknown. Every other condition is counted by boxes, to about 1%.
- **Integer unknowns.** Exactly one undecided candidate, with every other candidate excluded, is accepted as TESTED. Two or more undecided candidates give INCONCLUSIVE.
- **`find value` with no equations** (a continuum of solutions): if the search cannot finish, the value is checked at many sample points (TESTED). The answer is refused if it differs between points.
- **A syntax error** breaks only its own question; the rest of the paper runs.
- **`pos`, `together`, `adjacent`** are built in. Counting over 8! arrangements takes about 1 s.

## Exact root counts of a polynomial

The expression must be a polynomial in the bound variable with exact rational coefficients (a defined function, a sum, `det` or `f'(x)` may produce it). Ends and corners are exact rationals, or `inf` and `-inf`. Every answer is checked against its own certificate first; what cannot be proved is refused.

- `countroots(e, x [, lo, hi])`: different real roots in the closed `[lo, hi]`; `countroots_mult` counts a double root twice.
- `unitcircle(e, z)`: `[inside, on, outside]`, complex roots with |z| < 1, = 1, > 1, with multiplicity.
- `boxroots(e, z, x0, x1, y0, y1)`: complex roots in the open box, with multiplicity. A root on an edge is refused.
- `realroots(e, x [, width])`: the different real roots, ascending; `maxrealroot(e, x [, width])`: the largest. Unlike `roots`, which is TESTED, these are EXACT or BOUNDED. A rational root may be shown as an enclosure, but comparisons use its exact value: `any(k = 9 for k in realroots(k^2 - 10k + 9, k))` is true.
- `complexroots(e, z [, radius])`: `[re, im, r]` for each different root; `re` and `im` are known to within `r`. Ask for a small radius (`1/10^12`) if you calculate with them.
- `mahler(e, z [, tol])`: the Mahler measure.
- `cyclotomic(e, z)`: `[[[n, m], ...], k, cofactor]` with e = z^k * cofactor * (product of Phi_n^m); the cofactor is a list of coefficients, lowest degree first.
- `tracepoly(e, z)`: coefficients of T with e = z^n * T(z + 1/z), for a palindromic e of degree 2n.
- `classify(e, z)`: `["SALEM", number]`, `["PISOT", number]`, `["CYCLOTOMIC"]` or `["NEITHER"]`, for a monic e with integer coefficients.
- `powersums(e, x, k)`: `[S1, ..., Sk]`, sums of the powers of all roots.
- `series(e, k, a [, tol])`: the sum over k = a, a + 1, ..., with a proved error bar (BOUNDED). `e` is made of k, rational numbers, `+ - * / ^`, `fact`, `exp`, `ln` and `e`. It also handles `1/k^2`,
  `(-1)^k/(2k + 1)` and `1/fact(k)`, which `suminf` may refuse. Refused: a divergent sum, and a term without a value at some k from a on, also if it cancels on paper (`k/k` at 0).
  Sums with `ln(k)` converge slowly: ask for a width such as `1/10^6`.

A number carries about 16 digits, so a smaller width than that is refused.

```
question 1
note x^4 - 5x^2 + 4 has the roots -2, -1, 1, 2; two of them are positive
p(x) := x^4 - 5x^2 + 4
answer [countroots(p(x), x, 0, inf), unitcircle(p(z), z)[1]]
end

question 2
note the golden ratio is the largest root of x^2 - x - 1, and its Mahler measure
answer [maxrealroot(x^2 - x - 1, x), mahler(x^2 - x - 1, x)]
end

question 3
answer [classify(x^2 - x - 1, x)[0] = "PISOT", len(complexroots(x^5 - x - 1, x)), powersums(x^2 - x - 1, x, 4)[3]]
end

question 4
note 1 + 1/4 + 1/9 + ... = pi^2/6, and 1 - 1/3 + 1/5 - ... = pi/4
answer [series(1/k^2, k, 1), series((-1)^k/(2k + 1), k, 0)]
end
```

## Probability

Exam probability is mostly exact counting. A **sample space** `S` is a list of different, equally likely outcomes; an **event** is a list of some of them.

- `S := tuples(1..6, 2)` (two dice), `subsets(1..52, 2)` (two cards), `permutations(...)`; `A := list(w for w in S if w[0] + w[1] = 7)`.
- `prob_of(A, S)`, `prob_given(A, B, S)` = P(A | B), `indep_events(A, B, S)` (true or false), `both(A, B)`, `prob(favourable, total)`, `nCr`, `nPr`.
- Non-uniform values: `expectation(X, p)`, `variance_of(X, p)` with a list of values and a list of their probabilities.
- `binom_pmf(n, p, k)` = P(X = k), `binom_mean(n, p)`, `binom_var(n, p)`.
- A partition with priors `P` and likelihoods `L[i]` = P(E | H_i): `total_prob(P, L)`, `bayes(P, L, k)` = P(H_k | E).

No answer is given for a space with a repeated outcome, an event that is not part of the space, a probability outside [0, 1], probabilities that do not sum to 1, or a condition of probability 0.
**Not detected:** a list of different outcomes that are not equally likely (the sums `2..12` of two dice). List the elementary outcomes (the pairs) and count.

```
question 1
note two dice; the sum is 8, given that the first die is even
S := tuples(1..6, 2)
A := list(w for w in S if w[0] + w[1] = 8)
B := list(w for w in S if mod(w[0], 2) = 0)
answer prob_given(A, B, S)
expect probability
end
```

## Claims

These check a formula that you or a solution found by hand. `true` is a proof, `false` rests on a point where the two sides are certainly apart, and everything else is refused:
a refusal does not say that the claim is wrong. No sampling is used. The two sides are brought to one form by exact rules for powers, roots, `exp`, `ln` and the trigonometric functions,
and both sides must provably have a value on the whole range (`cbrt(x)` has one for every real x, `cbrt(-8)` = -2; write `cbrt(x)`, not `x^(1/3)`, where x may be negative). A range is open: `x, lo, hi` means lo < x < hi (`inf` is allowed), and `x` alone means every real x.

- `antiderivative(F, f, x [, lo, hi])`: is F' = f at every x of the range? F must have a derivative everywhere there: `ln(abs(x))` is an antiderivative of `1/x` on `0, inf` or on `-inf, 0`, and refused on `-1, 1`.
- `identity(lhs, rhs, x [, lo, hi])`: is lhs = rhs at every x of the range? `identity(x/x, 1, x)` is refused, because the left side has no value at 0.
  With a condition in the first place, `identity(cond, x, y, ...)`, it is the older check at sample points, which is TESTED.
- `substitution(u, integral(f, x, a, b), integral(g, t, c, d))`: does t = u(x) turn the first integral into the second? That is f = g(u)*u' on the whole range, u(a) = c and u(b) = d.
  Write u in the letter of either integral: with x = u(t) it turns the second into the first. u must have a derivative on the whole range; it may rise and fall.
  The answer says nothing about the value of the integrals. Where an end needs a limit of u (`x = 1/t` at infinity), a `true` is TESTED, like every limit.
- `telescope(F, term, k [, a])`: is F(k+1) - F(k) = term for every whole number k >= a (without a: k >= 1)? Then the sum of the terms from k = m to n is F(n+1) - F(m).
  `fact`, `C`, `2^k` and `(-1)^k` are covered.
- `closed_form(value, expr)`: is the number `value` exactly `expr`? `true` needs exact arithmetic or the rules above; `false` means that the proved enclosures are apart.
  Enclosures that overlap prove no equality, however narrow they are: refused, with the distance reached. `closed_form(value, expr, d)` asks for |value - expr| <= d instead, which enclosures can prove (BOUNDED).
  A value that rests on samples or on a limit is refused. An `integral` is only enclosed, unless it is one of a polynomial: to prove its value, check `antiderivative(F, f, x, a, b)` and then `closed_form` for F(b) - F(a).

```
question 1
note integration by parts gave x ln(x) - x; the second claim forgets the factor 1/2
answer [antiderivative(x*ln(x) - x, ln(x), x, 0, inf), antiderivative(exp(2x), exp(2x), x)]
end

question 2
note a triple angle; sqrt(x^2) is x only for x > 0
answer [identity(sin(3x), 3sin(x) - 4sin(x)^3, x), identity(sqrt(x^2), x, x, 0, inf), identity(sqrt(x^2), x, x, -inf, 0)]
end

question 3
note t = x^2; then x = sin(t)
answer [substitution(x^2, integral(2x*exp(x^2), x, 0, 1), integral(exp(t), t, 0, 1)), substitution(sin(t), integral(sqrt(1 - x^2), x, 0, 1), integral(cos(t)^2, t, 0, pi/2))]
end

question 4
note the sum of 1/(k(k+1)) telescopes with F = -1/k, the sum of k*k! with F = k!; so the second sum up to 10 is 11! - 1!
answer [telescope(-1/k, 1/(k*(k + 1)), k), telescope(fact(k), k*fact(k), k), sum(k*fact(k) for k in 1..10) = fact(11) - fact(1)]
end

question 5
note a nested root; 22/7 is not pi; the sum of 1/k^2 is pi^2/6 to within 10^-6, which is all that enclosures show
answer [closed_form(sqrt(3 + 2sqrt(2)), 1 + sqrt(2)), closed_form(pi, 22/7), closed_form(series(1/k^2, k, 1), pi^2/6, 1/10^6)]
end
```

## Mistakes and missing values

- **A mistake is an error of the whole question, never "false":** an unknown name or function, a wrong number of arguments, a list compared with a number, a truth value used as a number, a number used as a truth value (in `all`, `any` or a filter), `true`, `false`, `e`, `pi` or `inf` used as a binding name, an index beyond the list, `k/2` as the end of a range. Unknown names, functions and argument counts are found before anything runs.
- **A point where a condition has no value** (`1/(k - 3)` at 3, `ln(x)` for x < 0) does not satisfy it, and is left out. Both operands of `and` and `or` must have values, even when one decides the truth. A cases expression evaluates only the conditions needed in order. The aggregate any retains its separate witness rule.
- **A condition without a value at every candidate** is an error, not a count of 0. This holds for each part of a filter too, also when another part is false first.
- **`log(x)` and `ln(x)`** are natural logarithms. **`log(x, b)`** is the logarithm of x to the base b: `log(8, 2)` is 3, `log(8, 1/2)` is -3. Also `log2(x)`, `log10(x)`.
  It has a value only for x > 0, b > 0 and b != 1. With x <= 0 or b <= 0 a direct answer is an ERROR and a condition does not hold; b = 1 is refused.
- **A filter or a counted condition without a value** for one item is refused: exclude the item first (`if j != k`).
- **A solution right at a jump** (`floor`, `sgn`, `rank`) or at a pole of a condition is refused unless it can be decided exactly.

## Guards against wrong readings

The engine checks the computation, not the understanding. These statements let the question itself catch a misreading. A guard can only take an answer away. It never raises an evidence level.

### Alternative readings

```
question 2
reading A: note "between" includes both ends
reading A: n := count(k for k in 1..10)
reading B: note "between" excludes the ends
reading B: n := count(k for k in 2..9)
answer n
options 7 | 8 | 9 | 11
end
```

- Any statement can follow `reading X:`. Lines without a label are shared by every reading.
- A reading's own definition, `answer` or `options` replaces the shared one, wherever it stands. A reading's `given` is added to the shared ones.
- At least two labels are needed. For a single choice, write `note reading:`.
- **Warnings.** With no labelled alternatives, a `note reading:` citing C1, C5, C17, C29, C32, C42 triggers one warning per distinct code. If the question leaves that choice open, write `reading A:` and `reading B:`. C5 affects only the warning. Other notes can still warn about another reading or a quoted phrase interpreted without a convention. Warnings leave answers and labels unchanged.
- Every reading runs as its own question, each with its own time limit.

| Outcome | Result |
|---|---|
| every reading gives the same answer | that answer |
| exactly one reading gives an answer and every other one is **refuted** | that answer; the result names the reading |
| anything else | INCONCLUSIVE, with each reading's result listed |

A reading is refuted when it matches no option, breaks a declared bound, fails a `check`, has no solution, or does not fix the value asked for. A reading that times out or contains an error is **not** refuted, so the other one does not win by default. The level is the weakest level of all the readings.

### Contested conventions

An answered question whose program rests on a contested convention carries `conventions` and the label ends with `depends on convention Cn`:
C1 (natural numbers start at 1; cited, or the words "natural numbers" in a note), C32 (principal argument; `arg`), C17 (a `log` without a base),
C29 (terms count from 1; cited, or "terms count from 1", "index origin" in a note), and C42 where it is cited without `reading A:/B:`.
The answer and its level do not change. A choice that leaves no trace in the program is not seen.

`run.py --lint` also prints `FINITE RANGE` for an unknown's range with an end of 50 or more that the question (`--text`) does not give.


### Integer search ranges

Use `var n in L..U` when the question gives that finite domain. For all integers, prefer
`bound n in -200..200 because not (n^2 <= 200)` in place of `var n`.
Keep `given n^2 <= 200`, then `find m = max n` and `answer m` on separate lines.

The endpoints must be ordered integer literals. The condition must match a required `given` or one of its
`and` parts as written. An alternative under `or` is insufficient. Quod checks both tails using exact
polynomial signs for one integer unknown. If it cannot prove the exclusion it returns INCONCLUSIVE.
The search keeps its evidence level. K1 does not replay the exclusion.

For a bare finite range, `note range chosen by hand: n` or `note range restated by hand: n` gives
“Search range chosen by hand and not checked.” A general `note restated by hand` gives
“The search covers only the stated integer range.” A note cannot establish completeness.

### Sanity bounds

`expect probability`, `expect integer`, `expect positive`, `expect negative`, `expect nonnegative`, `expect nonzero`, `expect in [a, b]`, `expect in (a, b)`, `expect in m..n`.

- Several can be combined: `expect positive, integer`.
- `of` bounds another quantity: `expect probability of p`.
- A violation gives OUT_OF_BOUNDS and no answer. A bound that cannot be decided gives INCONCLUSIVE.

### Re-checking the answer

After answering, the engine puts the solution points it found back into the `given` lines **as written** (not the rewritten forms the solver used), and recomputes each `find` there. For `max` and `min` without equations it also looks for a sample point that beats the result.

`check c` adds a condition of your own. Use it when you restated a condition by hand: solve with the restated form, and `check` the original one.

```
question 3
var k in [-10, 10]
given 2deriv(sin(k*x), x, 0) = 4
find v = value k
answer v
check limit(2sin(k*x)/x, x, 0) = 4
end
```

The result has a `check` field:

| `check.status` | Meaning |
|---|---|
| `passed` | every condition holds; `exact` says whether all of them held in rational arithmetic. With `exact: false` a condition held only numerically: an `=`, `<=` or `>=` counts as holding when the two sides are within 1e-6, so `passed` is not a proof that they are equal |
| `undecided` | some condition could not be decided at a point; the answer stands and this is recorded. Read `status` first: a guard never raises the level, and `undecided` or `exact: false` adds no evidence |
| `none` | nothing to put back (no unknowns and no `check`) |
| `failed` | a condition is false: the status is ERROR and there is no answer |

The re-check tests the solutions that were found. It cannot see a solution that was missed, or a `given` that misstates the question.

## Evidence levels

| Level | Meaning |
|---|---|
| EXACT | exact rational or Gaussian-rational arithmetic |
| EXHAUSTIVE | every case of a finite set was checked |
| BOUNDED | the true value lies in the printed interval; this is a proof, given correctly rounded library functions |
| TESTED | rests on a numerical step: sampling, a limit, RK4, one root per cluster, a sign test |
| INCONCLUSIVE / NO_OPTION / OUT_OF_BOUNDS / ERROR | no answer is given |
| PROGRAM_ERROR | the program is written wrongly (no answer line, two answer lines, a line after `end`, an option that uses an unknown); nothing was computed. `run.py --lint FILE` finds these beforehand |
| CRASHED / TIMEOUT / OUT_OF_MEMORY | this question's own process was stopped; the other questions still ran |

A sum and a limit that can be proved (3 + 1/2):

```
question 1
s := suminf(k/2^k, k, 0) + suminf(1/2^k, k, 1)
h := limit((1 - cos(x))/x^2, x, 0)
answer s + h
end
```

A slope at a joint, a limit at infinity and a greatest value under an equation (2 + 1/2 + 25):

```
question 1
f(u) := cases(u <= 1, u^2, 2u - 1)
h := limit(sqrt(t^2 + t) - t, t, inf)
var x, y in R
given x + y = 10
find m = max x*y
answer f'(1) + h + m
end
```

`near_limit: true` marks an answer that used more than half of its time limit; on a warm laptop the same run can fail. Count it as unanswered.

The weakest step decides the level. An answer is never upgraded.

## Reading results

`run.py --read FILE.quod` prints each result for a reader instead of as JSON: the answer, then whether it is proved (`Proved exactly`, `Proved by checking every case`, `Proved to 3 decimal places`, `Numerically tested, not proved`), `Independently confirmed` when the final check confirmed it, or what happened instead (`No unique answer`, `No solution`, `Could not establish an answer`, `Calculation interrupted`). An enclosure is shown with only the decimal places its proved radius guarantees. The view rewords the JSON result and adds no evidence; the JSON lines are unchanged.

## Rules for translators

1. Restate the question; never write in the answer.
2. Use only names from `docs/VOCABULARY.md`.
3. One fact per line where it helps; give quantities meaningful names. Shorter comes from library words, not from cryptic names.
4. State every reading you chose with `note reading:`. Standard readings are in `docs/CONVENTIONS.md`. If the phrase stays unclear, write both readings.
5. Prefer conditions (`given`) over hand-solving. The engine solves, checks and reports unique, none or many.
6. A question is answered only if independent translations agree (`tools/agree.py`).
7. A `note restated by hand` explains the reduction and the conditions it keeps. A note cannot prove an integer search complete. Use `bound` for a proposed search window.
8. Check that the data is consistent, and state the check as a `given`: overlapping groups at most 100%, probabilities from 0 to 1, the triangle inequality, two points on a circle at most a diameter apart. A `given` holds also in a question without `var`: a false one makes the answer `No solution`, never a number (`given sport + music - both_ <= 100`).
9. Never turn a refusal into an answer by rearranging by hand. Multiplying out a fraction, squaring both sides or cancelling a factor can add, lose or move solutions. If the literal form is refused, keep the refusal, or state in the `note restated by hand` why each step keeps exactly the same solutions.

## Writing common forms

- **The solution set of an inequality in one unknown.** `find s = set x` gives it exactly when every side is a rational function of x, possibly inside `abs` (not nested): the answer reads `2 < x <= 7`, `x < -1 or x > 3`, `no real x` or `every real x`, with exact ends (`1 - 2*sqrt(2)`) or a proved enclosure for a root of higher degree. A point where a denominator is zero is not in the set. Other forms (`sqrt`, `2^x`, `sin`) are refused; then, when the set is one interval, `find lo = min x` and `find hi = max x` give its ends, with a `note restated by hand` saying why it is one interval and whether each end is included.
- **"For every x" about a parameter** (for which k is ... > 0 for every real x?). A condition cannot say "for every"; `find t = forall c` decides a claim over all the unknowns at once. Restate by hand (by the discriminant, say) and state the reduction.
- **Complex unknowns.** Unknowns are real: write z as `a + b*i` with `var a, b in R`, use `re`, `im` and `conj`, and answer `va + vb*i` from `find va = value a` and `find vb = value b`.
- **Solutions of several unknowns.** `find s = solutions [a, b]` gives the list of `[a, b]` over all solutions; `[]` means there is none.
- **Names of library functions** are in `docs/VOCABULARY.md`.
- **Worked examples** of these forms, each run by the tests, are in `docs/EXAMPLES.md`. `run.py --lint` says how to fix most slips.

## Constants worked out by hand

```
question 1
note the numerator of ((x + 4)^(1/2) - 2)/((x + c)^(1/3) - 2) tends to 0 at 0, so the denominator must tend to 0 too
derived c := 2^3 because cbrt(c) = 2
answer limit((sqrt(x + 4) - 2)/(cbrt(x + c) - 2), x, 0)
end
```

The reason must hold for `c` and fail for the values next to it (`c + 1`, `c - 1`, `c + 1/1000`, `-c`, `2c`, `c/2`). The engine cannot see whether the reason itself follows from the question: that stays the translator's responsibility.
