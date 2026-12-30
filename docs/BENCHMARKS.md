# Quod benchmarks, as of 30 December 2026

Every blind test: the key's hash was committed first, translations and outputs were committed before the key was
seen, and frozen scores are never changed. Commit ids name the development repository, which is private;
the hashes of the keys can be checked against the keys in `bench/`. Question sets were written by ChatGPT unless noted.

## Blind tests of the engine (translated by Claude)
| Test | Questions | Right | Wrong | Refused | Notes |
|---|---|---|---|---|---|
| v3 | 60 | 45 | 0 | 15 | 6 right refusals of traps, 9 misses |
| v4 | 60 | 36 | 0 | 24 | all 6 traps refused, 18 misses |
| v5 | 100 | 73 (+10 traps found) | 0 | 17 | 5 traps refused at a limit |
| v6 | 100 | 76 (+11 traps found) | 0 | 13 | 3 traps refused at a limit |

## Blind tests of the translation step (a fresh AI, documentation only)
| Test | Questions | Right | Wrong | Refused | Notes |
|---|---|---|---|---|---|
| T1 (v1.2 before fixes) | 60 | 57 | 2 | 1 | both wrong answers came from translation; they exposed two engine faults, fixed |
| T2 (after rules 8-9 and fixes) | 60 | 58 | 0 | 2 | 15 traps: 13 caught, 2 refused |

## Three-way answer-key test K1 (60 questions, 17 planted wrong answers)
| Setup | Caught | False alarms | Unsure |
|---|---|---|---|
| AI alone | 16 / 17 | 0 | 1 |
| AI with SymPy | 16 / 17 | 0 | 1 |
| AI with Quod | 17 / 17 | 0 | 0 |
The model alone was already strong; Quod's difference was one inconsistent question, and proof levels on every
verdict.

## Standing gates (every change)
- Soundness bench: 545 questions, 311 right, 234 refused, **0 wrong**.
- Development exam papers (375 answers; the papers are not published): 126 proved and independently confirmed, 101 sampled (not proved), 82 chosen by elimination,
  49 proved by the engine only, 17 abstained.
- Feature tests (ChatGPT's 30 extreme values, not blind): 17 right, all proved, 0 wrong (v1.1: 12 right, all tested).

## Totals
About 440 blind questions answered by the engine across v3-v6, T1 and T2: 2 wrong (both in T1, both from
translation, both causes fixed), the rest right or refused.

Details: `bench/v3..v6/SCORE.md`, `bench/translator_t1/SCORE.md`, `bench/translator_t2/SCORE.md`,
`bench/answerkey_k1/SCORE.md`.
