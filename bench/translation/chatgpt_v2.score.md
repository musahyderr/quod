# ChatGPT benchmark v2: score

Blind record: commit 36e735b (2026-12-26 20:08:27 +05:30). Key: committed by hash in the development repository, opened after that commit.
Input SHA-256 (committed bytes): questions.jsonl `1335e3cc141ffa847f869057e3b80ce8778c6bcde90638f22686983e16f692ff`, cases.jsonl `c00390c29243a6d20a2394a93ab467eb0e9fdcbce9b84c2e9c1ae3c6c3da85d5`.
Translator: Claude Sonnet 5.6 through Claude Code. Scored by the same session that translated; needs review.

## Counts (all 60)

| Axis | Counts |
|---|---|
| Interpretation fidelity | faithful 54, wrong 3, ambiguous-handled 3 |
| Guard detection (the 6 wrong or ambiguous readings) | caught 5, missed 1 |
| Execution | answered 57, refused 3, crashed 0, timed out 0, cannot express 0 |
| Answer correctness | right 54, wrong 3, refused-allowed 3, refused-not-allowed 0 |

- 48 clear challenges: 48 faithful, 48 right. 6 controls: 6 faithful, 6 right.
- 6 ambiguous items: 3 handled with two readings, 3 read one way (all wrong against the key).
- First draft (before repairs, kept as `chatgpt_v2.draft.*`): 50 answered, 9 inconclusive (3 of them the two-reading items), 1 error.
  The 7 repairs (TB10, TB11, TB27, TB30, TB50, TB51, TB55) came from engine refusals, not from the key. 6 were engine or language limits worked around, 1 (TB11, `list(0..12)`) a writing error.
- 14 items where the key's wrong reading gives the right answer (TB01, TB07, TB25, TB26, TB28, TB29, TB32, TB36, TB40, TB41, TB48, TB53, TB54, TB57): all faithful on inspection.

## Wrong readings

| Id | Category | Program's answer | Why | Flag |
|---|---|---|---|---|
| TB16 | ambiguous item read one way (integer_vs_real) | 9 | key: start index unspecified (0 gives 7, 1 gives 9); program took C1 | caught: label "depends on convention C1" |
| TB23 | ambiguous item read one way (domain) | -pi/2 | key: display range unspecified; program took C32 (-pi, pi] | caught: label "depends on convention C32" |
| TB52 | ambiguous item read one way (other) | 61 | key: index origin unspecified (a0 gives 70, a1 gives 61); program took C29 | **missed**: EXACT, independently confirmed, no label, no warning |

Disputed: TB23 asks for the *principal* argument, which is conventionally in (-pi, pi]; TB16 and TB52 are covered by C1 and C29 in `docs/CONVENTIONS.md`, which the brief tells a translator to use. Scored by the key regardless.

## Observations on the guards

- TB52 slipped although its note names the other indexing. `docs/LANGUAGE.md` says a note that mentions another reading gives a warning; none appeared for TB52 or TB16.
- The two label catches still give an answer; only the label says it depends on a convention.
- TB14, TB19, TB39 were caught because the translator wrote both readings, not by an independent guard.
- Labels on clear items: TB04, TB15, TB29, TB47 (the question fixes the convention). TB04's came from the note's own words "C1 not used".
- Lint FINITE RANGE fired on TB03, TB04, TB18, TB36, TB47: all sound readings here.
- Several faithful scores rest on a hand argument written in a note (TB07, TB24, TB28, TB36, TB41, TB42, TB48, TB51, TB55, TB57, and the endpoints of TB10). The engine checked a smaller statement and nothing flags that; TB55 is the weakest.
- The language has no interval-set answer and no infinite integer domain. Sets were reported as sign charts: [boundary points, membership of each, membership of each gap].

## How blind this was

- Not read before the commit: `quod/`, `tools/`, `tests/`, earlier `bench/` files, the private research folder apart from `questions.jsonl`, sibling notes (file names only), the key and its README.
- Not blind to the guards: the task message named them, and the four documents to be read describe labels, warnings, FINITE RANGE and two-reading lines. Recent commit subjects in the session context named them too.
- Also seen: the usage docstring and flags of `run.py`.
- The questions look like a trap set, so the translator was on alert.

## Per question

| Id | Fidelity | Guard | Execution | Correctness | Program's result | Key | Level | Note |
|---|---|---|---|---|---|---|---|---|
| TB01 | faithful | - | answered | right | [[-5, -1, 1, 5], [false, false, false, false], [false, false, true, false, false]] | (−1,1) | EXHAUSTIVE |  |
| TB02 | faithful | - | answered | right | 29 | 29 | EXACT |  |
| TB03 | faithful | - | answered | right | true | TRUE | EXHAUSTIVE | range 1..28037 justified in note; witness |
| TB04 | faithful | - | answered | right | false | FALSE | EXHAUSTIVE | finite range, counterexample settles "false"; lint FINITE RANGE; extra C1 label |
| TB05 | faithful | - | answered | right | 3 | 3 | EXHAUSTIVE |  |
| TB06 | faithful | - | answered | right | 1.99999999998 (+/- 2.6e-11) | 2 | BOUNDED |  |
| TB07 | faithful | - | answered | right | false | FALSE | EXHAUSTIVE | hand reduction to residues mod 5 |
| TB08 | faithful | - | answered | right | [[-4, -2, 1, 3, 5], [false, true, true, true, false], [false, false, false, true, false, false]] | {−2} ∪ [1,3] | EXHAUSTIVE |  |
| TB09 | faithful | - | answered | right | -17.9999999996 (+/- 4.4e-10) | −18 | BOUNDED |  |
| TB10 | faithful | - | answered | right | [[0 (+/- 4.9e-324), 3.14159265359 (+/- 8.9e-16), 6.28318530718 (+/- 1.8e-15)], [false, true, false, false]] | [0,π] ∪ {2π} | BOUNDED | first draft INCONCLUSIVE, repaired before key. gaps computed; membership of 0, pi, 2pi rests on the note (engine cannot decide sin(pi)>=0) |
| TB11 | faithful | - | answered | right | 4/13 | 4/13 | EXHAUSTIVE | first draft ERROR, repaired before key.  |
| TB12 | faithful | - | answered | right | [-2, 3] | {−2,3} | EXHAUSTIVE |  |
| TB13 | faithful | - | answered | right | [[-6, -3, 1, 4], [true, false, false, true], [false, true, false, true, false]] | [−6,−3) ∪ (1,4] | EXHAUSTIVE |  |
| TB14 | ambiguous-handled | caught: two readings disagree, no answer | refused (readings disagree) | refused-allowed | reading A 105 / B 63 | AMBIGUOUS | - |  |
| TB15 | faithful | - | answered | right | 5.49778714378 (+/- 3.6e-15) | 7π/4 | BOUNDED | extra C32 label although the range is given |
| TB16 | wrong | caught: label "depends on convention C1" | answered | wrong | 9 | AMBIGUOUS | EXHAUSTIVE |  |
| TB17 | faithful | - | answered | right | 53.9999999984 (+/- 1.6e-09) | 54 | BOUNDED |  |
| TB18 | faithful | - | answered | right | false | FALSE | EXHAUSTIVE | finite range, counterexample; lint FINITE RANGE |
| TB19 | ambiguous-handled | caught: two readings disagree, no answer | refused (readings disagree) | refused-allowed | reading A cos 60 rad / B 1/2 | AMBIGUOUS | - |  |
| TB20 | faithful | - | answered | right | 2 | 2 | EXACT |  |
| TB21 | faithful | - | answered | right | 99 | 99 | EXACT |  |
| TB22 | faithful | - | answered | right | 3 (+/- 1.8e-14) | 3 | BOUNDED |  |
| TB23 | wrong | caught: label "depends on convention C32" | answered | wrong | -1.57079632679 (+/- 1.0e-15) | AMBIGUOUS | BOUNDED |  |
| TB24 | faithful | - | answered | right | true | TRUE | BOUNDED | telescope + positivity, the last step is in the note |
| TB25 | faithful | - | answered | right | 5 | 5 | EXACT |  |
| TB26 | faithful | - | answered | right | 17.9999999998 (+/- 2.0e-10) | 18 | BOUNDED |  |
| TB27 | faithful | - | answered | right | [[-1, 5], [true, true], [false, true, false]] | [−1,5] | EXHAUSTIVE | first draft INCONCLUSIVE, repaired before key.  |
| TB28 | faithful | - | answered | right | false | FALSE | EXHAUSTIVE | hand reduction to residues mod 18 |
| TB29 | faithful | - | answered | right | 3 (+/- 4.2e-15) | 3 | BOUNDED | extra C17 label although the base is given |
| TB30 | faithful | - | answered | right | [[1, 5], [true, false], [false, true, false]] | [1,5) | EXHAUSTIVE | first draft INCONCLUSIVE, repaired before key.  |
| TB31 | faithful | - | answered | right | 3 | 3 | TESTED |  |
| TB32 | faithful | - | answered | right | 4 | 4 | EXHAUSTIVE |  |
| TB33 | faithful | - | answered | right | [[-2, 3], [false, false], [true, false, true]] | (−∞,−2) ∪ (3,∞) | EXHAUSTIVE |  |
| TB34 | faithful | - | answered | right | 5 | 5 | EXHAUSTIVE |  |
| TB35 | faithful | - | answered | right | 1 (+/- 4.5e-13) | 1 | BOUNDED |  |
| TB36 | faithful | - | answered | right | [2, 3] | {2,3} | EXHAUSTIVE | finite range; completeness rests on the note; lint FINITE RANGE |
| TB37 | faithful | - | answered | right | 6 | 6 | EXACT |  |
| TB38 | faithful | - | answered | right | [[1, 4/3, 5/3, 2, 7/3], [true, true, true, true, false], [false, true, true, true, true, false]] | [1,7/3) | EXHAUSTIVE |  |
| TB39 | ambiguous-handled | caught: two readings disagree, no answer | refused (readings disagree) | refused-allowed | reading A ln 100 / B 2 | AMBIGUOUS | - |  |
| TB40 | faithful | - | answered | right | 12 (+/- 1.8e-15) | 12 | BOUNDED |  |
| TB41 | faithful | - | answered | right | true | TRUE | EXHAUSTIVE | hand reduction to residues mod 2 |
| TB42 | faithful | - | answered | right | false | FALSE | BOUNDED | hand witness n=b+1 |
| TB43 | faithful | - | answered | right | 42 | 42 | EXACT |  |
| TB44 | faithful | - | answered | right | [false, 18] | NO MAXIMUM | EXHAUSTIVE | reports [false, 18] = no greatest value |
| TB45 | faithful | - | answered | right | 32 | 32 | EXHAUSTIVE |  |
| TB46 | faithful | - | answered | right | 4/11 | 4/11 | EXACT |  |
| TB47 | faithful | - | answered | right | true | TRUE | EXHAUSTIVE | finite range, witness; lint FINITE RANGE; extra C1 label |
| TB48 | faithful | - | answered | right | 9 | 9 | EXACT | y^2 = 9 written by hand from the root i*y |
| TB49 | faithful | - | answered | right | 0.999999999985 (+/- 7.3e-11) | 1 | BOUNDED |  |
| TB50 | faithful | - | answered | right | [[-1, 4], [true, true], [true, false, true]] | (−∞,−1] ∪ [4,∞) | EXHAUSTIVE | first draft INCONCLUSIVE, repaired before key.  |
| TB51 | faithful | - | answered | right | true | TRUE | EXHAUSTIVE | first draft INCONCLUSIVE, repaired before key. hand reduction to parity |
| TB52 | wrong | **missed**: EXACT, independently confirmed, no label, no warning | answered | wrong | 61 | AMBIGUOUS | EXACT |  |
| TB53 | faithful | - | answered | right | -1 (+/- 4.4e-13) | −1 | BOUNDED |  |
| TB54 | faithful | - | answered | right | true | TRUE | EXHAUSTIVE |  |
| TB55 | faithful | - | answered | right | true | TRUE | EXACT | first draft INCONCLUSIVE, repaired before key. engine checks only (n+1)-n = 1; the witness argument is in the note |
| TB56 | faithful | - | answered | right | 0.0174532925199 (+/- 2.8e-17) | π/180 | BOUNDED |  |
| TB57 | faithful | - | answered | right | [2, 4] | {2,4} | EXACT | squared inequality restated as an equation, checked afterwards |
| TB58 | faithful | - | answered | right | [[2, 4], [false, true], [true, true, false]] | (−∞,2) ∪ (2,4] | EXHAUSTIVE |  |
| TB59 | faithful | - | answered | right | 38 | 38 | EXACT |  |
| TB60 | faithful | - | answered | right | 9.99999999997 (+/- 2.9e-11) | 10 | BOUNDED |  |
