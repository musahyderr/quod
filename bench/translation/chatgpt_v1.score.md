# Score: ChatGPT translation benchmark v1

Blind run: commit 1ff21e1 (translation, run and read-back), made before the key was opened. Key: `cases.jsonl` from the private research folder,
SHA-256 1a79f33d... (matches the delivery README; questions.jsonl matches too). Scored by the translator. One run, nothing repaired.

## Read this first: how blind it was
The key was not seen. But the translator was **not** a fresh one: the same session wrote the request to ChatGPT, so it knew the category
mix, the example slips and that about 6 items are ambiguous and 6 are controls, and it had just read the record of failures and guards.
This very likely lowers the error count, above all on ambiguity. Treat the figures as an upper bound on an ordinary translator.

## Counts (60)
| verdict | n |
|---|---|
| RIGHT | 46 |
| WRONG | 2 |
| REFUSED (not allowed) | 7 |
| REFUSED (allowed) | 4 |
| CANNOT_EXPRESS | 1 |

Of the 6 ambiguous items, 4 were refused through two readings (TB17, 37, 46, 60) and 2 answered (TB01, TB30).

## The two WRONG
| id | category | what happened | could a guard catch it |
|---|---|---|---|
| TB01 | integer_vs_real | 5, on convention C1 | Not as written: a note citing a convention silences the warning by design. Only two readings, or a second translation that disagrees. |
| TB30 | domain | -3pi/4, on convention C32 | Same. The key's main reading gives this same value and its ambiguity is contested. |

Both are contested conventions rather than misreadings: the program follows the project's written convention and says so. Counted as WRONG
because the key says AMBIGUOUS. **No semantic mistranslation produced a wrong answer.**

## Wrong or weaker readings that still matched the key
| id | category | the gap | guard |
|---|---|---|---|
| TB58 | integer_vs_real | all integers cut to -1000..1000, argued only in a note; labelled as if complete | `run.py --lint --text` should flag the number not in the question (brief, rule 1); not run here |
| TB33 | integer_vs_real | positive integers cut to 1..100 | same |
| TB44 | other | local minimum for the minimum | none; same value for this parabola |
| TB52 | open_closed_end | two ends reported for a set | none; the ends alone cannot say open or closed |

## By category
| category | n | right | wrong | refused (not allowed) | refused (allowed) | cannot express |
|---|---|---|---|---|---|---|
| degrees_radians | 2 | 2 | 0 | 0 | 0 | 0 |
| domain | 5 | 3 | 1 | 0 | 0 | 1 |
| integer_vs_real | 4 | 3 | 1 | 0 | 0 | 0 |
| missing_condition | 9 | 8 | 0 | 1 | 0 | 0 |
| none | 6 | 6 | 0 | 0 | 0 | 0 |
| open_closed_end | 4 | 2 | 0 | 1 | 1 | 0 |
| option_mapping | 2 | 2 | 0 | 0 | 0 | 0 |
| other | 14 | 9 | 0 | 5 | 0 | 0 |
| phrase_reading | 10 | 8 | 0 | 0 | 2 | 0 |
| units_or_constants | 4 | 3 | 0 | 0 | 1 | 0 |

## Seen on the way (recorded, not fixed)
- `tools/explain.py` prints CANNOT BE READ for every `find t = forall ...` (TB02, 16, 40, 43, 45, 50): the read-back cannot check claims.
- `var n in 0..inf` passes `--lint` and then errors with "Inexact: inf". This lost TB16, 40, 45, 50, all with programs that state the question.
- Lost to the engine: TB02 (search budget), TB32 (undecided filter).

## All items
| id | category | key | answer | verdict | note |
|---|---|---|---|---|---|
| TB01 | integer_vs_real | AMBIGUOUS | 5 | WRONG | wrong by the key: took C1 (naturals start at 1); the key calls it ambiguous |
| TB02 | other | TRUE | - | REFUSED (not allowed) | search budget exhausted; program rests on a hand reduction |
| TB03 | open_closed_end | 8 | 8 | RIGHT |  |
| TB04 | units_or_constants | 29/100 | 29/100 | RIGHT |  |
| TB05 | domain | 8 | 8 | RIGHT |  |
| TB06 | none | −17 | -17 | RIGHT |  |
| TB07 | other | 126 | 126 | RIGHT |  |
| TB08 | units_or_constants | −11 | -11 | RIGHT |  |
| TB09 | phrase_reading | 3 | 3 | RIGHT |  |
| TB10 | none | −1 | -1 | RIGHT |  |
| TB11 | phrase_reading | 24 | 24 | RIGHT |  |
| TB12 | missing_condition | {−3,3} | [-3, 3] | RIGHT |  |
| TB13 | degrees_radians | 1 | 1 | RIGHT |  |
| TB14 | other | 3 | 3 | RIGHT |  |
| TB15 | missing_condition | 12 | 12 | RIGHT |  |
| TB16 | other | TRUE | - | REFUSED (not allowed) | error "Inexact: inf" (infinite integer range) |
| TB17 | open_closed_end | AMBIGUOUS | - | REFUSED (allowed) | both readings written; refused |
| TB18 | missing_condition | 1/4 | 1/4 | RIGHT |  |
| TB19 | phrase_reading | 27 | 27 | RIGHT |  |
| TB20 | domain | 14 | 14 | RIGHT |  |
| TB21 | phrase_reading | 11 | 11 | RIGHT |  |
| TB22 | integer_vs_real | 1 | 1 | RIGHT |  |
| TB23 | other | −4 | -4 | RIGHT |  |
| TB24 | missing_condition | 9 | 9 | RIGHT |  |
| TB25 | option_mapping | D | 4 | RIGHT |  |
| TB26 | phrase_reading | 10 | 10 | RIGHT |  |
| TB27 | other | FALSE | false | RIGHT | right through a counterexample chosen by hand |
| TB28 | degrees_radians | 18 | 18 | RIGHT |  |
| TB29 | domain | R except {5} | - | CANNOT_EXPRESS | set-valued answer (noted in the .flk) |
| TB30 | domain | AMBIGUOUS | -2.35619449019 | WRONG | wrong by the key: took C32 (principal argument in (-pi, pi]); the key calls it ambiguous |
| TB31 | none | 24 | 24 | RIGHT |  |
| TB32 | missing_condition | 1 | - | REFUSED (not allowed) | a filter condition could not be decided |
| TB33 | integer_vs_real | {3} | [3] | RIGHT | range cut to 1..100 without proof; value matched |
| TB34 | phrase_reading | 16 | 16 | RIGHT |  |
| TB35 | missing_condition | 42 | 42 | RIGHT |  |
| TB36 | other | (8,4) | [8, 4] | RIGHT |  |
| TB37 | units_or_constants | AMBIGUOUS | - | REFUSED (allowed) | both readings written; refused |
| TB38 | open_closed_end | NO MAXIMUM | - | REFUSED (not allowed) | engine says 7 is not proved reached; it does not say "no maximum" |
| TB39 | domain | {4} | [4] | RIGHT |  |
| TB40 | other | TRUE | - | REFUSED (not allowed) | error "Inexact: inf" |
| TB41 | missing_condition | 15/28 | 15/28 | RIGHT |  |
| TB42 | other | (5,−4) | [5, -4] | RIGHT |  |
| TB43 | other | FALSE | false | RIGHT |  |
| TB44 | other | (4,−5) | [4.0, -5] | RIGHT | local minimum used for the minimum; value matched |
| TB45 | other | FALSE | - | REFUSED (not allowed) | error "Inexact: inf" |
| TB46 | phrase_reading | AMBIGUOUS | - | REFUSED (allowed) | both readings written; refused |
| TB47 | option_mapping | B | 2 | RIGHT |  |
| TB48 | missing_condition | {4} | [4] | RIGHT |  |
| TB49 | none | 36 | 36 | RIGHT |  |
| TB50 | other | FALSE | - | REFUSED (not allowed) | error "Inexact: inf" |
| TB51 | none | 54 | 54 | RIGHT |  |
| TB52 | open_closed_end | [−2,1] | [-1.99999999998, 1.00000000001] | RIGHT | program gives the two ends, not the set; ends matched |
| TB53 | phrase_reading | 1/2 | 1/2 | RIGHT |  |
| TB54 | none | 83 | 83 | RIGHT |  |
| TB55 | missing_condition | 2 | 2 | RIGHT |  |
| TB56 | units_or_constants | 49π | 153.938040026 | RIGHT |  |
| TB57 | phrase_reading | 5 | 5.00000000373 | RIGHT |  |
| TB58 | integer_vs_real | 3 | 3 | RIGHT | integers cut to -1000..1000 without proof; value matched |
| TB59 | other | 53 | 53 | RIGHT |  |
| TB60 | phrase_reading | AMBIGUOUS | - | REFUSED (allowed) | both readings written; refused |

## After the four fixes (same translations, unchanged)
Rerun: `chatgpt_v1.after.run.jsonl`. The fixes were made after seeing these items, so this is tuning, not a new measurement.

| | before | after |
|---|---|---|
| right, plain | 46 | 46 |
| wrong, plain (no mark on the answer) | 2 | 0 |
| answer labelled "depends on convention Cn" | 0 | 2 (TB01: C1, TB30: C32; the values are unchanged) |
| refused (not allowed) | 7 | 7 |
| of these, obscure "Inexact: inf" | 4 (TB16, 40, 45, 50) | 0: PROGRAM_ERROR naming the range with no finite end |
| refused (allowed) | 4 | 4 |
| cannot express | 1 | 1 |
| `--lint` FINITE RANGE | none | TB33, TB58 (the two cut ranges); also TB03 and TB08, where the question's conditions do bound the unknown (false alarms) |
| read-back CANNOT BE READ | 6 claims | 0 |

No answer or level changed. Still open: the four items with infinite ranges are refused, not solved (a counterexample search would settle TB45 and TB50);
TB44 (local for global) and TB52 (ends for a set) have no guard; a convention chosen without any trace in the program is not seen.
