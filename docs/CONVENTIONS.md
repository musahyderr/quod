# Conventions: how exam questions are read

**Use the question's explicit wording first.** Apply the conventions below where the wording leaves a choice. Cite the number in a note, for example `note reading: C7, larger portion = larger area`.

A single `note reading:` citing any of C1, C5, C17, C29, C32, C42 gives one warning per distinct code. If the question leaves that choice open, write `reading A:` and `reading B:`. The warning leaves the answer and label unchanged.

If a phrase is not covered here and two readings are possible, write both with `reading A:` and `reading B:`. Do not choose by looking at the options.

## Numbers and sets
- **C1. Natural numbers.** $\mathbb{N}$ starts at 1. Whole numbers start at 0.
- **C2. Polynomial roots.** Ordinary unknowns default to real values. A letter alone does not specify a domain.
  For an unqualified polynomial sum, product, root count or Vieta question, use **all complex roots with multiplicity**.
  Respect explicit domains and requests for distinct solutions or elements.
  `countroots` and `countroots_mult` count real roots only. The second includes repeats.
  `realroots` and `complexroots` list distinct roots.

  For `p(x) := x^2 + 2x + 5` use `powersums(p(x), x, 1)[0]` for the sum and `sum(unitcircle(p(x), x))` for the count.
  The three counts inside, on and outside the unit circle include every root with its multiplicity.
  For known degree `d`, set `a := coeffs(p(x), x, d)` and use `(-1)^d*a[0]/a[d]` for the product.
  If the polynomial has non-real roots, evaluating `realroots` requires exactly `note reading: real roots only`, even for a bare list. This also applies to `solutions` and `count` for one polynomial equation over the whole real line. `maxrealroot` needs no note.
  The dedicated real counts keep their answer and display “Real roots only. This polynomial also has non-real roots.” without that note.
- **C3. Greatest integer.** $[x]$ is the floor of $x$ when the question says "greatest integer" (`floor(x)`). $\{x\}$ is the fractional part (`frac(x)`). Otherwise square brackets are only brackets.
- **C4. "Number of solutions", "number of elements".** Count distinct ones in the specified domain. A double root gives one solution. For "number of roots" of a polynomial, follow C2.
- **C5. "Between a and b".** This one is genuinely unclear about the ends. If the ends matter, write both readings.
- **C6. $p/q$ with "gcd(p, q) = 1" or "coprime".** Lowest terms with $q > 0$: use `num` and `den`.

## Geometry
- **C7. "Larger" or "smaller" portion, region or part.** The one with the larger or smaller **area**. Compute both areas and take `max` or `min`.
- **C8. Triangle.** Non-degenerate: its area is not zero. A quadrilateral has four distinct vertices, in the order named.
- **C9. Region "bounded by" or "enclosed by" curves.** The bounded region whose boundary uses every curve named. Area is positive.
- **C10. Angle between two lines.** The acute angle (or the right angle). The angle between two **vectors** is in $[0, \pi]$. The angle at a vertex of a triangle is the interior one.
- **C11. Distance, length, area, volume.** Never negative.
- **C12. Ellipse $x^2/a^2 + y^2/b^2 = 1$.** The major axis is along $x$ only if $a > b$ is given or follows. Semi-axes are positive. "Length of the axis" is the full length, $2a$ or $2b$.
- **C13. Latus rectum, focal distance.** The latus rectum is a full chord. The "distance between the foci" is $2ae$. The "focal distance of a point" is its distance to a focus.
- **C14. "Touches".** Tangent: distance from the centre to the line equals the radius. Two circles touch externally or internally; if the question does not say which, include both.
- **C15. Shortest distance between two lines.** The perpendicular distance between the lines in 3D (`skew_dist`; parallel lines need `line_point_dist`).
- **C16. "On the positive x-axis".** Strictly positive: the origin is excluded.

## Functions and calculus
- **C17. Logarithm.** $\log$ and $\log_e$ are the natural logarithm. A written base is always used. In a question about digits or characteristic, $\log_{10}$ is meant and is written.
- **C18. Angles.** Radians, unless a degree sign or the word "degrees" appears. In Quod, multiply degrees by `pi/180`.
- **C19. Inverse trigonometric functions.** Principal values:
  - $\sin^{-1}$ in $[-\pi/2, \pi/2]$
  - $\cos^{-1}$ in $[0, \pi]$
  - $\tan^{-1}$ in $(-\pi/2, \pi/2)$
  - $\cot^{-1}$ in $(0, \pi)$
  - $\sec^{-1}$ in $[0, \pi]$ without $\pi/2$
  - $\csc^{-1}$ in $[-\pi/2, \pi/2]$ without $0$
- **C20. $f^{-1}$ and $\sin^{-1}x$** are inverse functions, not reciprocals. $\sin^2 x$ is $(\sin x)^2$.
- **C21. Roots.** $\sqrt{x}$ is the non-negative root. $x^{1/3}$ of a negative number is the real cube root (`cbrt`).
- **C22. Domain.** Without a stated domain, the largest set of reals on which the formula makes sense.
- **C23. Increasing, decreasing.** "Strictly" only where it is written. For "increasing on an interval", $f' \ge 0$ with zeros only at isolated points.
- **C24. Local extrema.** Interior points. The absolute maximum on a closed interval includes the end points.
- **C25. Antiderivative without a constant.** $\int f\,dx = g(x) + C$ does not fix $g$. Use a difference $g(b) - g(a)$ or a stated value. If neither is there, take $g$ with no added constant in its simplest form, and note it.
- **C26. Continuous or differentiable "everywhere".** At every point of the domain. At a joint the left limit, the right limit and the value agree; for differentiable, both one-sided derivatives also agree.

## Algebra
- **C27. Quadratic equation.** The leading coefficient is not zero. "Equal roots" means the discriminant is zero. "Real roots" allows equal ones. "Distinct" excludes them.
- **C28. "Common root".** At least one, unless "exactly one" or "both" is written.
- **C29. AP and GP.** Terms count from 1. Common difference or ratio may be negative or zero unless "increasing" or "distinct" is written.
- **C30. Binomial expansion.** Terms count from 1: the $(r+1)$-th term has $\binom{n}{r}$. The "middle term" follows from $n$. The "coefficient of a term" includes numerical factors; the "binomial coefficient" does not.
- **C31. Matrices.** $|A|$ is the determinant and $\operatorname{adj} A$ the adjugate. Entries $a_{ij}$ count from 1; Quod indexes from 0, so $a_{ij}$ is `A[i-1][j-1]`.
- **C32. Complex argument.** The principal value in $(-\pi, \pi]$.
- **C33. Linear systems.** "Infinitely many solutions" needs a consistent system of deficient rank. A zero determinant alone is not enough.

## Counting, probability and statistics
- **C34. Words from letters.** "With or without meaning" is assumed. Repeated letters are identical. Use each letter as often as it is given.
- **C35. "Never together", "not together".** For three or more: **not all** together, which is total minus all together. "No two together" is different and is written that way.
- **C36. Digits and numbers.** An $n$-digit number does not start with 0. Repetition is allowed unless excluded.
- **C37. Drawing objects.** Balls and cards are distinguishable for probability. "Drawn" together, or one after another without a mention, is without replacement.
- **C38. Dice and coins.** Fair and independent unless described otherwise.
- **C39. Variance.** Population variance: divide by $n$, not $n - 1$. Standard deviation is its square root.
- **C40. Relations.** A relation on $A$ is any subset of $A \times A$. The empty relation is symmetric and transitive but not reflexive on a non-empty set.
- **C41. Functions between finite sets.** "Onto" uses every element of the codomain. "One-one" repeats none.
- **C42. "Not ... A and B"**, for example "not divisible by 4 and 9". Genuinely unclear: neither of the two, or not both at once. The key of 24 Jan 2025 Shift 1 Q25 uses "not both", against the more literal "neither". Always write both readings, even if one seems obvious to you.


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

## Bounds that follow from the meaning
Declare them with `expect`:

| Asked for | Declare |
|---|---|
| a probability | `expect probability` |
| a number of ways, terms, solutions or elements | `expect integer, nonnegative` |
| a length, area, volume, variance or eccentricity | `expect nonnegative` (an eccentricity of an ellipse: `expect in [0, 1)`) |
| $m + n$ where $p = m/n$ is a probability | `expect probability of p` |
| an angle between two lines | `expect in [0, pi/2]` |
