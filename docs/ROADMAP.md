# Quod roadmap

Ship small versions often; a blind test after each.

## Done
- **v1.0.0** (5df16af): first full release; about 360 blind questions, 0 wrong.
- **v1.1.0** (d2842ae): reader view, `run.py --read`.
- **v1.2.0** (51a91ed): solver (tail bounds, elimination, exact quadratics), two soundness fixes, translator rules
  8-9. Translator test T2: 58 right, 0 wrong, 2 refused.

## Next
1. **v1.3 language (done in v1.3.0: solution sets; functions as values moved later):** answers that are sets, so translators
   no longer state intervals by hand; functions as values.
2. **Three-way test** (suggested by the outside review): on unseen questions, an AI alone, an AI with SymPy and an
   AI with Quod check answer keys; count wrong answers caught, false alarms and refusals. This decides whether
   Quod is useful to anyone but its author.
3. Smaller items: the T2 refusals Q36 (least term over all n) and Q45 (no complex solution); `p^2 = 0` reduced to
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
