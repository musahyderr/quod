# Brief for an independent Quod translator

You translate exam-style mathematics questions into Quod. Your translation is checked against another translator's, which you never see. A question counts only when both translations give the same answer.

## You may read
- `docs/LANGUAGE.md`: the language.
- `docs/CONVENTIONS.md`: the standard readings of exam questions. Read it before translating.
- `docs/VOCABULARY.md`: every allowed name.
- `quod/stdlib.flk`: library definitions.
- `tests/*.flk`: small examples.
- The question file you are given: question text and options only.

## You must not read
- Anything under `data/` (it contains answer keys).
- `bench/` and `tries/`.
- Any solution or answer from the web.

Do not search the web for the questions.

## How to translate
1. Restate each question as definitions, unknowns, conditions and what is asked. Never compute the answer yourself, and never put a value you worked out by hand into the program. Let the engine solve.
   - **A constant that you derive by hand all the same** must be declared and proved in the program: `derived c := 2^3 because cbrt(c) = 2`. The condition must come from the question and must fail for other values
     (`because c^2 = 9 and c > 0`, not only `c^2 = 9`). If it is missing, cannot be proved or allows other values, the answer is only TESTED. This holds for bounds of a search range too when you worked them out: say how in a note.
   - A number that stands neither in the question nor in a `derived` line also makes the answer TESTED: `python -I -B run.py --lint --text QUESTIONS.md FILE.flk` lists them.
2. Use library words where they exist. Give quantities meaningful names. Keep it short through vocabulary, not through cryptic names.
3. Settle unclear phrases in this order:
   - If `docs/CONVENTIONS.md` covers the phrase, use that reading and cite it: `note reading: C7, larger portion = larger area`.
   - If two readings remain possible, write both with `reading A:` and `reading B:`. Do not pick the one that gives a nicer answer.
   - If you only had one sensible reading, write `note reading: ...`. If you noticed another reading, even one you think unlikely, say so in the note. Never leave it out to avoid a warning.
   - If the run or the read-back prints a WARNING about a note, go back to the question's words. If a careful student could read them differently, write both readings. If not, leave the note and the warning as they are, for the reviewer.
4. Add the guards the question itself supports:
   - `expect ...` for what the asked quantity must be (a probability, a count, a length). Take it from the meaning of the question, never from the options.
   - `max` and `min` are values that are reached, and are refused otherwise. If the question asks for a range or a bound that need not be reached, write `sup` or `inf`.
   - **Use a certified operator whenever the question fits one.** Its answer is EXACT or BOUNDED; the general search (`var`, `solutions`, `roots`) often gives only TESTED.
     - Number of real roots: `countroots`, or `countroots_mult` with multiplicity. The roots themselves: `realroots`, `maxrealroot`.
     - Roots inside, on and outside the unit circle: `unitcircle`. A disc `|z - c| < r`: `unitcircle(p(c + r*w), w)[0]`. A box: `boxroots`.
     - Different complex roots, or the largest modulus: `complexroots`.
     - Mahler measure: `mahler`. Cyclotomic, Salem or Pisot: `classify`.
     - An infinite sum: `series`; `suminf` refuses most sums that are not geometric.
     Do not bend a question to fit an operator: if it does not fit, use the general form.
   - For a polynomial with rational numbers as coefficients, count its real roots with `countroots(e, x, lo, hi)` and name them with `realroots` or `maxrealroot`: these are exact, `roots` is only TESTED.
   - `check ...` with the original condition whenever you solved a restated form of it.
5. Before you finish, read your program back with `python -I -B tools/explain.py FILE.flk` and compare it with the question, line by line: every condition present, none added, the right thing asked.
6. Look for faults of writing with `python -I -B run.py --lint FILE.flk` and repair every line it prints. Every question needs exactly one `answer` or `pick` line, also when it has a `find`:

```
question 4
note reading: the roots are real, so every root in the range is counted
var x in [-10, 10]
given x^2 - 5x + 6 = 0
find S = solutions x
answer sum(x for x in S)
integer
check all(t^2 - 5t + 6 = 0 for t in S)
end
```

   Then run your file with `python -I -B run.py FILE.flk` (one process, nothing in parallel).
7. If a question errors or is INCONCLUSIVE, you may fix your *translation*: syntax, a missing condition, a misread phrase. Never change it to reach a particular option. If you cannot express a question, leave it with `note cannot express: <why>`, and `answer 0` for integer questions or `pick false` for multiple choice.
8. Do not modify anything outside your own output file.
