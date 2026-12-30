# Worked examples

Short questions with their programs and the engine's results, in the order a translator usually needs them.
Each block below is run by `tests/examples_tests.py`: the line after it gives the answer and level the engine
must print. Copy the pattern, not the numbers. Read `docs/LANGUAGE.md` for the rules.

## Values

The sum of the first twenty squares.
```
question E01
answer sum(k^2 for k in 1..20)
end
```
Result: `2870` EXHAUSTIVE

The value of (x^2 + 1)/(x - 3) at x = 5.
```
question E02
f(x) := (x^2 + 1)/(x - 3)
answer f(5)
end
```
Result: `13` EXACT

The remainder of 7^100 on division by 13.
```
question E03
answer mod(7^100, 13)
end
```
Result: `9` EXACT

## Equations: let the engine solve

Solve x^2 - 5x + 6 = 0. `set` gives exact solutions; `solutions` gives proved enclosures (TESTED).
```
question E04
var x in R
given x^2 - 5x + 6 = 0
find s = set x
answer s
end
```
Result: `x = 2 or x = 3` EXACT

Solve (x^2 - 1)/(x - 1) = 2. Cancelling by hand gives x = 1, which is excluded: write the equation as it is.
```
question E05
var x in R
given (x^2 - 1)/(x - 1) = 2
find s = set x
answer s
end
```
Result: `no real x` EXACT

Solve ln(x) + ln(x - 3) = ln(4). Combining the logarithms by hand gains x = -1; the literal form keeps only 4.
```
question E06
var x in R
given ln(x) + ln(x - 3) = ln(4)
find s = solutions x
answer s
end
```
Result: `[4 (+/- 3.1e-9)]` TESTED

How many t in [0, 2pi] satisfy sin(2t) = cos(t)?
```
question E07
var t in [0, 2pi]
given sin(2t) = cos(t)
find c = count t
answer c
end
```
Result: `4` TESTED

Solve x + y = 5, xy = 6.
```
question E08
var x, y in R
given x + y = 5 and x*y = 6
find s = solutions [x, y]
answer s
end
```
Result: `[[2 (+/- 1.1e-9), 3 (+/- 2.1e-9)], [3 (+/- 2.1e-9), 2 (+/- 1.1e-9)]]` TESTED

## Inequalities

Solve |2x - 1| < 3.
```
question E09
var x in R
given abs(2x - 1) < 3
find s = set x
answer s
end
```
Result: `-1 < x < 2` EXACT

Solve (x + 1)/(x - 2) >= 0. The pole x = 2 is left out by itself.
```
question E10
var x in R
given (x + 1)/(x - 2) >= 0
find s = set x
answer s
end
```
Result: `x <= -1 or x > 2` EXACT

## Greatest and least values

The greatest value of x^3 - 3x on [0, 3] (at the end x = 3).
```
question E11
var x in [0, 3]
find m = max x^3 - 3x
answer m
end
```
Result: `17.9999999995 (+/- 5.5e-10)` BOUNDED

The least value of x^2 - 4x + 7 over all real x.
```
question E12
var x in R
find m = min x^2 - 4x + 7
answer m
end
```
Result: `3` EXACT

The least upper bound of x/(1 + x) for x > 0 (never reached).
```
question E13
var x in (0, inf)
find s = sup x/(1 + x)
answer s
end
```
Result: `1.00000037298 (+/- 3.8e-7)` BOUNDED

## "For every x"

Is x^2 - x + 1 > 0 for every real x? Over all of R the claim is refused (undecided far out). Ask for the least
value instead: it is 3/4 > 0, exactly.
```
question E14
var x in R
find m = min x^2 - x + 1
answer [m, m > 0]
end
```
Result: `[3/4, true]` EXACT

## Counting

How many real roots has x^5 - 5x + 1 in [-2, 2]? (`countroots` counts distinct roots exactly.)
```
question E15
answer countroots(x^5 - 5x + 1, x, -2, 2)
end
```
Result: `3` EXACT

How many n in 1..1000 are divisible by 3 or 5?
```
question E16
answer count(1 for n in 1..1000 if mod(n, 3) = 0 or mod(n, 5) = 0)
end
```
Result: `467` EXHAUSTIVE

For how many n in 1..100 is n^2 + n + 41 prime?
```
question E17
answer count(1 for n in 1..100 if isprime(n^2 + n + 41))
end
```
Result: `86` EXHAUSTIVE

## Comparisons

Which is larger, e^pi or pi^e? Answer both comparisons; exactly one is true.
```
question E18
answer [exp(pi) < pi^e, exp(pi) > pi^e]
end
```
Result: `[false, true]` EXACT

## Data that cannot hold

60% play a sport, 50% music, 5% both: how many play neither? The groups add to more than 100%, so there is no
answer. State the check as a `given` (rule 8).
```
question E19
sport := 60
music := 50
both_ := 5
given sport + music - both_ <= 100
answer 100 - (sport + music - both_)
end
```
Result: no solution

## Probability

Two dice: the probability that the sum is 8, given that the first die is even.
```
question E20
S := tuples(1..6, 2)
A := list(w for w in S if w[0] + w[1] = 8)
B := list(w for w in S if mod(w[0], 2) = 0)
answer prob_given(A, B, S)
expect probability
end
```
Result: `1/6` EXHAUSTIVE

## Claims and multiple choice

Check two formulas found by hand.
```
question E21
answer [identity(sin(2x), 2sin(x)*cos(x), x), closed_form(sqrt(3 + 2sqrt(2)), 1 + sqrt(2))]
end
```
Result: `[true, true]` EXACT

How many local maxima and minima has x^3 - 6x^2 + 9x + 1? The answer is the number of the option.
```
question E22
f(x) := x^3 - 6x^2 + 9x + 1
pick OPT = [len(localmaxima(f)), len(localminima(f))]
options [1, 1] | [2, 1] | [1, 2] | [0, 1]
end
```
Result: `1` TESTED
