# Translator test T2: score (key seen 30 Dec 2026, after every translation and output was committed)

Key: `KEY.md`, SHA-256 matches `KEY_SHA256.txt` (text without a final newline). Translator: a fresh AI session that
read only `docs/LANGUAGE.md`, `docs/VOCABULARY.md` and `docs/CONVENTIONS.md`, after translator rules 8 (state data
checks as `given`) and 9 (never turn a refusal into an answer by rearranging by hand) and the T1 engine fixes.
Revisions were made before the key, so both runs are blind with respect to the answers.

| Run | Right | Wrong | Refused |
|---|---|---|---|
| First attempt (`run_t2.jsonl`, frozen in c4adace) | 53 | 0 | 7 |
| Final, after revisions (`run_t2_final.jsonl`) | 58 | 0 | 2 (Q36, Q45) |

"Right" includes verdicts that match a trap: Q06, Q33, Q35, Q48 (inconsistent data: no solution, each through a
data check written as a `given`), Q10 (refused: the greatest value is not reached), Q20, Q28, Q50 (empty list).

By kind: tricky wordings 10/10. Traps 13/15 caught, 0 wrong: inconsistent data 5/5 (Q06, Q33, Q35, Q48, Q50);
rearranging traps 5/5 (Q14, Q26, Q42, Q46, Q53: the extra or lost roots were never reported); other traps Q10, Q20,
Q28 caught, Q36 (no least term over all n) and Q45 (no complex solution) refused.

Translation: 46 straightforward, 12 reformulated by hand, 5 revised (6 revisions), 0 not expressible.

## Compared with T1 (before rules 8-9 and the two engine fixes)
T1 final: 57 right, 2 wrong (Q21 inconsistent data proved exactly; Q08 an excluded point listed), 1 refused.
T2 final: 58 right, 0 wrong, 2 refused, on a set with nearly twice the traps (15 against 8), 5 of them inconsistent
data and 5 of them rearranging traps, the two kinds that went wrong in T1.
