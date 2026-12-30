# Baseline on v1.1 (4cc93b8 translations; d2842ae engine), 30 Dec 2026. Not blind.

| Group | Right answer | Refused | Wrong |
|---|---|---|---|
| exists (12) | 7, all only tested | 5: E07 E08 E10 E11 E12 | 0 |
| traps (10) | - | 10, all "could not show that it is reached" | 0 |
| hard (8) | 5, all only tested | 3: E24 E29 E30 | 0 |

12 right, 18 refused, 0 wrong. No answer is proved: every one is TESTED. No trap gets the answer "no least value";
the engine refuses instead. E25 prints `3.0` without bars.

For v1.2: (1) prove the 12 tested answers (a proved bound and a point that reaches it); (2) answer the 8 refused
questions where the value exists; (3) prove "no least / greatest value" for the 10 traps instead of refusing.

## After v1.2 step 1 (far parts of the domain bounded, no blanket TESTED), `run_v1.2_step1.jsonl`
The 12 answers are unchanged and now BOUNDED (proved by the engine; the final check does not re-check extreme values).
Refusals unchanged. E09 with an equation is BOUNDED too: its best point was certified, not taken from a tiny box.

## After v1.2 fix A (an unknown removed through an equation), `run_v1.2_fixA.jsonl`
E10, E11, E30 now answered and BOUNDED, all right (1.5, 3, 25). Totals: 15 right (all proved), 15 refused, 0 wrong.
Still refused with a value: E07, E08, E12, E24, E29 (far parts of two unknowns together; quadratics; E24 at the
search edge). Soundness probe pd23 (min x + y with xy = 16) is now answered rightly, 8.

## After v1.2 fix C (exact quadratic optimum over R^n), `run_v1.2_fixC.jsonl`
E08 (29) and E12 (12) now answered EXACT; E02, E09, E23 became EXACT. 17 right (all proved, 5 exact), 13 refused,
0 wrong. E25 hit the time limit in this run (40 s) under load; alone it answers 3 in 19 s, as before. Still refused with
a value: E07, E24, E29.
