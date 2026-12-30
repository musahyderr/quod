# Quod, SymPy and an AI alone: what the tests show and what they do not

Written 30 December 2026 from the committed results only. Every number links to its folder.

## The tests

| Test | Questions | Mistakes to find | AI alone | AI + SymPy | AI + Quod |
|---|---|---|---|---|---|
| K1, answer key (`bench/answerkey_k1`) | 60 | 17 | 16 caught, 0 false alarms, about 1 min | 16 caught, 0 false alarms, about 1.5 min | **17 caught**, 0 false alarms, about 11 min of work |
| K2, hard answer key (`bench/answerkey_k2`) | 50 | 20 (18 planted, 2 in the setter's own key) | 18 caught, 1 false alarm, 8 unsure, about 7 min | **20 caught**, 0 false alarms, 13 min | **20 caught**, 0 false alarms, 1 unsure, 31 min (about 20 waiting) |

All setups used the same model, blind: the secret list of mistakes was committed by hash before any check and
revealed after all verdicts were committed.

| Test of the engine alone | Result |
|---|---|
| Soundness probes (`bench/soundness.flk`), 545 traps written to make an engine wrong | 0 scored wrong; 311 of 343 answerable scored right (only about 188 with a proof claim; the scorer is being made stricter, see [KNOWN_ISSUES.md](KNOWN_ISSUES.md)); all 202 unanswerable refused; 32 answerable refused (gaps) |
| Translator test T1 (`bench/translator_t1`), 60 questions, blind | 57 right, 2 wrong, 1 refused (after general fixes, not blind: 57 / 1 / 2) |
| Translator test T2 (`bench/translator_t2`), 60 questions, blind | 58 right, **0 wrong**, 2 refused; 13 of 15 traps caught |

## What is shown
- Quod gave **no wrong answer** in any test: every miss was a refusal.
- With a tool, the AI caught every mistake in the hard key; alone it missed two and raised one false alarm. On
  hard material a checking tool matters.
- Quod says how sure each answer is (EXACT, EXHAUSTIVE, BOUNDED, TESTED or refused), and re-checks many answers
  with independent code. A bare SymPy result carries no such statement.
- Both tools found two errors in the question setter's own secret key.

## What is not shown
- **Quod was not more accurate than SymPy.** In K2 both caught 20 of 20; in K1 Quod caught one more (an
  inconsistent question that the others also noticed). The difference is certainty and refusal, not the score.
- Quod was **slower**: about twice SymPy's working time in K2, mostly translation-free engine time on large counts.
- SymPy has not been run on the soundness traps, so "SymPy would have been wrong there" is not measured.
- Every tester was an AI set up by us. No outside person has reviewed the engine or used it.

## Claims that the evidence supports
- "Proves the answer or refuses; no wrong answer in 545 adversarial probes and four blind tests."
- "Matched an AI with SymPy at catching mistakes in a hard answer key, and stated a proof level for each verdict."

## Claims to avoid
- "More accurate than SymPy", "faster", "solves any maths question", "never refuses".
