# Brief for an independent Quod translator

You translate exam-style mathematics questions into Quod. Your translation is checked against another translator's, which you never see. A question counts only when both translations give the same answer.

Save new programs as `.quod`. Existing `.flk` files work with the same commands. Use `quod_language_help` for syntax, `restate_quod` to read the program back, `lint_quod` for warnings and `check_quod` to run it.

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
     (`because c^2 = 9 and c > 0`, not only `c^2 = 9`). If it is missing, cannot be proved or allows other values, the answer is only TESTED. For integer searches use the range guidance below.
   - A number that stands neither in the question nor in a `derived` line also makes the answer TESTED: `python -I -B run.py --lint --text QUESTIONS.md FILE.quod` lists them.
2. Use library words where they exist. Give quantities meaningful names. Keep it short through vocabulary, not through cryptic names.
3. Settle unclear phrases in this order:
   - Use the question's explicit wording first. Where `docs/CONVENTIONS.md` supplies a reading, cite it in a note such as `note reading: C7, larger portion = larger area`.
   - A single `note reading:` citing any of C1, C5, C17, C29, C32, C42 gives one warning per distinct code. If the question leaves that choice open, write `reading A:` and `reading B:`. The warning leaves the answer and label unchanged.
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
   - For an unqualified polynomial sum, product, root count or Vieta question, use **all complex roots with multiplicity**.
     Respect explicit domains and requests for distinct solutions or elements.
     `countroots` and `countroots_mult` count real roots only. The second includes repeats.
     `realroots` and `complexroots` list distinct roots.

     For `p(x) := x^2 + 2x + 5` use `powersums(p(x), x, 1)[0]` for the sum and `sum(unitcircle(p(x), x))` for the count.
     The three counts inside, on and outside the unit circle include every root with its multiplicity.
     For known degree `d`, set `a := coeffs(p(x), x, d)` and use `(-1)^d*a[0]/a[d]` for the product.
     If the polynomial has non-real roots, evaluating `realroots` requires exactly `note reading: real roots only`, even for a bare list. This also applies to `solutions` and `count` for one polynomial equation over the whole real line. `maxrealroot` needs no note.
     The dedicated real counts keep their answer and display “Real roots only. This polynomial also has non-real roots.” without that note.
   - `check ...` with the original condition whenever you solved a restated form of it.
5. Before you finish, read your program back with `python -I -B tools/explain.py FILE.quod` and compare it with the question, line by line: every condition present, none added, the right thing asked.
6. Look for faults of writing with `python -I -B run.py --lint FILE.quod` and correct each writing fault. Review each warning against the question. Every question needs exactly one `answer` or `pick` line, also when it has a `find`:

```
question 4
note reading: C2, all polynomial roots with multiplicity
p(x) := x^2 - 5x + 6
answer powersums(p(x), x, 1)[0]
integer
end
```

   Then run your file with `python -I -B run.py FILE.quod` (one process, nothing in parallel).
7. If a question errors or is INCONCLUSIVE, you may fix your *translation*: syntax, a missing condition, a misread phrase. Never change it to reach a particular option. If you cannot express a question, leave it with `note cannot express: <why>`, and `answer 0` for integer questions or `pick false` for multiple choice.
8. Do not modify anything outside your own output file.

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
