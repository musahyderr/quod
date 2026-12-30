# Answer-key test K1 (three-way test): score (secret block seen 30 Dec 2026, after all three setups were committed)

Secret block: `SECRET.md`, SHA-256 matches `SECRET_SHA256.txt` (text without a final newline). 17 of the 60 proposed
answers were wrong. Three fresh sessions of the same model (Sonnet 5.6) checked the key blind, without seeing each
other's work.

| Setup | Wrong answers caught | Missed | Unsure | False alarms | Right answer given for each catch |
|---|---|---|---|---|---|
| A: AI alone (no code) | 16 / 17 | 0 | 1 (Q41) | 0 | 16 / 16 |
| B: AI with SymPy | 16 / 17 | 0 | 1 (Q41) | 0 | 16 / 16 |
| C: AI with Quod | **17 / 17** | 0 | 0 | 0 | 17 / 17 |

The one difference is Q41, a question whose data is inconsistent (no cyclic quadrilateral has those sides with
AC = 10). A and B noticed the inconsistency in their reasons but marked the answer unsure; C marked it wrong with the
engine's verdict "no solution".

## What this shows, honestly
- On this set the model alone was already very strong: every planted mistake but one was caught without any tool,
  and no setup raised a false alarm. The difference Quod made is one question out of 60.
- Quod's added value here is the evidence, not the count: C's verdicts carry a proof level (exact, bounded,
  tested) and an inconsistent question is a proved "no solution" instead of a judgement.
- The test does not show that Quod catches mistakes the model would otherwise miss. A harder key (subtler errors,
  harder questions, a weaker model) would be needed to measure that. One test, one source of questions.
