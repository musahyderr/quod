# Benchmark v3: score

Questions and key by ChatGPT (29 December 2026). Translations frozen at 2ece1a5 and outputs at 016eea3, both before the key was seen. Scored by Claude against the key. The planner (`--plan`) gave the same 60 results as the ordinary run.

| Outcome | Count | Questions |
|---|---:|---|
| Right answer | 45 | F01abc F02abc F03ab F04ac F07abc F08abc F09abc F10abc F11ab F12ab F13abc F14abc F15ac F16ab F17abc F18abc F19b F20ab |
| Wrong answer | 0 | |
| Right refusal (no answer or ambiguous per key) | 6 | F04b F11c F12c F15b F16c F20c |
| Missed (refused, an answer exists) | 9 | F03c F05abc F06abc F19ac |

51 of 60 handled correctly; 0 false answers.

## The nine misses

- **F05abc, language gap:** a recursively defined sequence cannot be stated. The placeholder program reported "no finite limit", a misleading refusal text.
- **F06abc, engine gap:** `suminf` of the regrouped floor sum (polynomial in m times 8^-m, inside a finite inner sum) was refused: "cannot prove that the infinite sum converges".
- **F19ac, time limit:** `max` of a distance on a circle (one equation, two unknowns); F19c also has `y >= 0`.
- **F03c, translator:** my check `len(complexroots) = 4` was stricter than needed (the double root -1 lies on the unit circle, not inside), so the program refused an answer it would have given right.

## Caveats

- 13 answers are TESTED and 13 BOUNDED, not proofs (F01, F11ab, F12b, F15c, F19b are TESTED). F02c is an enclosure of width 4e-12 around 0, not the exact 0.
- The translator knew Quod's guards, so this is not the guard-blind translation ChatGPT asked for.
- Each question was translated once; no independent second translation was compared.
