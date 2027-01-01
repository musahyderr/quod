# Conventions audit — reviewed, pending

This table records the review of a146672. It is not a rulebook. Use CONVENTIONS.md for current guidance.
Only the opening, C2 and C4 are in the present wording change. The other proposals await review against future pilots.
Yes identifies a plausible translation risk. No means retain the rule. Examples illustrate possible readings.

| Rule and line | Risk | Example | Proposed guidance |
|---|---|---|---|
| Opening, 3–5 | Yes | A listed convention such as C1 can itself be disputed. | Keep explicit wording first and ignore option fit. Permit alternatives even when the phrase is listed. |
| C1 · 8 | Yes | There are 2 or 3 naturals below 3, depending on zero. | Use the stated syllabus or definition. If unresolved and consequential, encode both starts. Keep the ordinary whole-number convention. |
| C2 · 9 | Yes | The pilot quadratic gives 0 versus −2. A real coordinate can be named z. | Use all complex roots with multiplicity for unqualified polynomial aggregates and Vieta. Respect explicit restrictions. Keep ordinary real unknowns separate from this rule. Letters alone cannot fix a domain. |
| C3 · 10 | Yes | `{3}` can be a singleton or fractional part 0. `[1.6]` can denote 1 or grouping. | Require the notation key or a context fixing the operation. Preserve genuine sets and grouping. |
| C4 · 11 | Yes | `(x−2)^2` has one distinct solution and two roots counting multiplicity. | Keep distinct cardinality for solutions and elements. Explicitly distinguish C2 polynomial root counts. |
| C5 · 12 | No | Integers between 1 and 3 give 1 or 3. | Keep both readings when endpoints matter. |
| C6 · 13 | Yes | Both (1,2) and (−1,−2) are coprime and represent 1/2. Their sums differ. | Use positive denominator for canonical form. Coprimality alone imposes no sign on unknown integers. |
| C7 · 16 | Yes | A sphere cut off-centre has a larger portion by volume. | Keep area for plane regions. Use length for arcs and volume for solids where specified by context. |
| C8 · 17 | Yes | Joining (0,0), (1,1), (0,1), (1,0) gives distinct vertices and a crossing. | Keep the triangle condition. For ordinary quadrilaterals require a simple boundary and nondegenerate vertices. Do not assume convexity. |
| C9 · 18 | Yes | `y=x^3−x` and `y=0` enclose two lobes of area 1/4 each. | Identify every bounded component. Sum unsigned areas for the total. Require a selector before choosing one component. |
| C10 · 19 | Yes | Parallel lines have angle zero. The zero vector has no angle. | Include 0 for undirected lines. Require nonzero vectors. Preserve the triangle rule. |
| C11 · 20 | No | Ordinary triangle area is unchanged by reversing the vertices. | Keep nonnegativity for unsigned measures. |
| C12 · 21 | No | `x²/9+y²/25=1` has a vertical major axis of length 10. | Keep the axis comparison and full lengths. |
| C13 · 22 | Yes | For that ellipse the foci are 8 apart. Substituting horizontal `a=3` into `2ae` gives 4.8. | Use twice the semi-major length times eccentricity for ellipses. Identify which focus for a point. Keep the chord rule. |
| C14 · 23 | Yes | Identical unit circles satisfy centre distance = radius difference but share infinitely many points. | Require genuine circles with a single contact point. Exclude coincidence and keep both tangency cases. |
| C15 · 24 | No | Intersecting lines have distance 0. Parallel lines need a point-to-line distance. | Keep the split. |
| C16 · 25 | No | (0,0) lies on the axis but has no positive coordinate. | Keep strict positivity. |
| C17 · 28 | Yes | `log 100` can mean 2 in a common-log course or ln(100). | Use the declared base or course convention. Spell the base in the program. Keep Quod’s unary log semantics. |
| C18 · 29 | Yes | A geometry diagram labelled 60 can mean 60 degrees, unlike 60 radians. | Check the diagram or unit convention. Preserve radians in analytic formulas and the degree conversion. |
| C19 · 30–36 | Yes | The inverse cotangent of −1 may be 3π/4 or −π/4. | Keep the listed branches as named choices. Use the specified ranges, especially for cotangent, secant and cosecant. |
| C20 · 37 | No | `sin⁻¹(1/2)` denotes an inverse-function value. `(sin x)⁻¹` has different grouping. | Keep inverse-function notation, subject to C19. |
| C21 · 38 | Yes | A real cube root of −8 is −2. The principal complex power is 1+i√3. | Specify the real radical convention and use `cbrt` there. Honour a stated complex branch. |
| C22 · 39 | Yes | A side length x in an area model cannot range over all reals just because the formula is polynomial. | Apply the maximal real domain to bare real formulas. Keep model constraints and original undefined points. |
| C23 · 40 | Yes | A constant function is nondecreasing. The isolated-zero test excludes it. `x³` is strictly increasing despite a zero derivative. | State strict or weak order using pairs of points. Give derivative criteria only with sufficient hypotheses. |
| C24 · 41 | Yes | On [0,1], x has a relative local minimum at 0 and no interior minimum. | Distinguish relative-domain and interior extrema. Keep attained endpoints for absolute extrema. |
| C25 · 42 | Yes | `g′(x)=2x` permits every `g(1)=1+C`. Choosing 1 invents data. | Require a normalization or a quantity independent of C. A request for any primitive permits choosing one. |
| C26 · 43 | Yes | `f(x)=x` on [0,1] has right derivative 1 at 0. A two-sided derivative there is unavailable. | State the endpoint convention. Keep two-sided checks at interior joints. |
| C27 · 46 | No | `x²−2x+1=0` is quadratic with equal real roots. | Keep the nonzero leading coefficient and discriminant rules. |
| C28 · 47 | Yes | `x²+1` and `x⁴−1` share ±i and no real root. | Keep “at least one”. Specify the common domain. Split unresolved real versus complex existence questions. |
| C29 · 48 | Yes | 1,−2,4 has distinct terms. The progression −4,−2,−1 increases with ratio 1/2. | Preserve the index origin when given. Test inequalities or distinctness on terms. Do not infer the sign of a step from distinctness. |
| C30 · 49 | Yes | `(1+x)^3` has two middle terms, 3x and 3x². | State the expansion order and give both middle positions for odd n. Keep the coefficient distinction. |
| C31 · 50 | Yes | For the single-entry complex matrix [i], the adjugate is [1] and the adjoint is [−i]. | Respect the course’s matrix notation, especially adjugate versus conjugate transpose. Keep the one-based to zero-based conversion. |
| C32 · 51 | Yes | An argument of −i can be −π/2 or 3π/2. The general answer includes 2πk. | Distinguish all arguments from a principal branch. State its interval. Exclude 0. |
| C33 · 52 | Yes | `x+y=1` has full row rank and infinitely many real solutions. | State `rank(A) = rank([A,b]) < number of unknowns` over the reals or complexes. |
| C34 · 55 | Yes | Two-letter words from AAB are AA, AB, BA. Using every copy cannot give length two. | Use available multiplicities as upper limits for shorter words. Use all copies for full arrangements. |
| C35 · 56 | Yes | In ABCDE, ABDEC has two of A,B,C adjacent but no block of all three. | Distinguish “no pair adjacent” from “no single block”. Use both when unclear. |
| C36 · 57 | Yes | Two-digit numbers from 1 and 2 give 2 without repetition or 4 with it. | Distinguish a permitted alphabet from a stock of digits. Keep the leading-zero rule. |
| C37 · 58 | Yes | Two independent draws from a red/blue urn can repeat red. Removing each ball makes that impossible. | Preserve distinguishable elementary outcomes. Check whether the experiment resets, replaces or removes objects. |
| C38 · 59 | Yes | Two fair coins showing identical outcomes have probability 1/2 of two heads. Independent fair coins give 1/4. | State the joint model. Fair marginals alone do not prove independence. Use standard independent trials when the experiment supplies them. |
| C39 · 60 | Yes | For 1,3 the population variance is 1 and the unbiased sample estimate is 2. | Distinguish population, empirical and corrected sample definitions. Use the matching denominator. |
| C40 · 61 | No | The empty relation on {1} is transitive and fails reflexivity. | Keep the definition. |
| C41 · 62 | No | A constant map from two elements to a singleton is onto and fails injectivity. | Keep both definitions. |
| C42 · 63 | No | 4 is divisible by 4 and fails divisibility by 9. It passes “not both” and fails “neither”. | Keep both readings. |
