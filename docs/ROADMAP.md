# Quod roadmap

Ship small versions often; a blind test after each.

## Done
- **Language v1.0.0 to v1.3.0** (the private line before Quod was public; CHANGELOG "Language" entries):
  - language v1.0.0 (5df16af): first full release; about 360 blind questions, 0 wrong.
  - language v1.1.0 (d2842ae): reader view, `run.py --read`.
  - language v1.2.0 (51a91ed): solver (tail bounds, elimination, exact quadratics), two soundness fixes, translator rules
    8-9. Translator test T2: 58 right, 0 wrong, 2 refused.
  - language v1.3.0: answers that are solution sets, so translators no longer state intervals by hand.
- **Quod 1.0.0 to 1.0.4** (public): Windows, Linux and macOS; beta label and first outside review fixes.
- **Quod 1.1.0** (public): fixes for every wrong proof label found by the outside reviews so far (patches 06 to 31).
- **Quod 1.1.1** (public): fixes from the first fresh review of 1.1.0: complex vectors, complex rank, and the integer promise in the AI interface (patches 32 to 34).
- **Quod 1.2.0** (public): K1 re-checks certificates for the code as written (patches 35 to 46).
- **Quod 1.3.0** (public): 46 more kinds of K1 checks (patches 47 to 92), every K1 audit finding closed, the mark
  limited to the maths of the code as written, engine cleanup.
- **Quod 1.4.0** (public): translation checking from blind pilots: root-domain guard, proved integer search windows,
  contested-reading warnings, the `.quod` extension.

## Next
1. **Benchmark audit:** check the answer key of a public maths benchmark, with every verdict replayable.
2. **K1 re-checks every proved answer (started in 1.2):** grow the independent checker so a proved answer does not need
   trust in the engine.
3. Functions as values (moved from language v1.3).
4. **Three-way test** (suggested by the outside review): on unseen questions, an AI alone, an AI with SymPy and an
   AI with Quod check answer keys; count wrong answers caught, false alarms and refusals. This decides whether
   Quod is useful to anyone but its author.
5. Smaller items: the T2 refusals Q36 (least term over all n) and Q45 (no complex solution); `p^2 = 0` reduced to
   `p = 0` (T1 Q47).

## Later: certified searches
- A certified search engine: enumeration with pruning bounds, every pruning step proved, so that large finite searches
  are reusable and trustworthy.
- Certificates for whole searches, checked by the small independent checker K1 (`kernel/k1`), so that a finite result
  does not need trust in Quod.
- A link to a proof assistant (Lean) for the human-written argument around the finite cases.

## After a public release
- A Python front end (`quod.max("x^3 - 3x", x=(0, 3))` and so on): a second way into the same engine, for people
  who would rather not learn the language. Not a rebuild: each call builds the same question the language builds.
  K2 showed translation is already fast, so this is for adoption, not speed.
