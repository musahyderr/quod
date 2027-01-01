# Quod architecture map

Read this instead of the code. Written 25 Dec 2026 from headers, function names and a few key functions, **not** a full read.
`?` / "unsure" = not verified. If code and this file disagree, the code wins; fix this file.

Quod answers maths questions written as `.quod` programs, and says how strong the evidence is. A translator (human or AI, outside the engine) writes the `.quod`; a wrong reading is its main risk.

## Pipeline: question to verdict
1. `run.py FILE.quod [IDS]` (`--text Q.md`, `--lint`, `--restate`): IDLE priority, one JSON line per question, with `restated` (what the parsed program asks, `tools/explain.restate`) and `label`; exit 2 if a question is badly written.
2. `quod/program.py` `parse_program` (with `quod/parse.py`, expression to tuple AST): blocks of `var / given / find / answer / pick / options / expect / check / derived / readings`.
3. `quod/isolate.py` `run_file` -> `quod/pool.py`: worker process, hard time and memory limits, fresh copy of the engine per question.
4. `program.run_readings` -> `run_single` -> `compute`: adds `quod/stdlib.flk`, builds `Ev` (`evaluate.py`), exact mode first, interval mode on `Inexact`.
5. `find` goes to `solve.Solver` (interval branch and bound; integers enumerated). Calls inside `Ev` go to the modules below (limits, sums, integrals, claims, polys).
6. `answer`/`pick` is matched against options (still undecided: `bounds.py`, finer integrals, `hiprec.py`, else INCONCLUSIVE).
7. `run_single` then runs `expect` bounds, `derived.py` proofs and `guard.py` re-check. These can only refuse or downgrade to TESTED, never upgrade.
8. `final_check.check` recomputes each reading by other code and confirms, marks engine-only or refuses the emitted record (never upgrades). `confirmed`: `independent` | `engine-only` (level stays the engine's; reason in `final`). TESTED still means only "not proved". An engine-only refutation rules no reading out. Each row also has `trust` (proved independently / engine only / sampled, not proved / chosen by elimination / abstained); `elimination: true` marks an option chosen because every other option is proved wrong while equality with it is not proved (REFUTATIONS.md). `tools/mismatch.py` warns where the original question and the restatement may differ; warnings never change a verdict.
9. `program.finish`: level = weakest flag collected. With `readings`, they must agree, or all but one be refuted (a TESTED result refutes nothing).

Status: ANSWERED, NO_OPTION, INCONCLUSIVE, ERROR, OUT_OF_BOUNDS; from the runner TIMEOUT, CRASHED, OUT_OF_MEMORY. `refuted: true` = this reading is ruled out.

## Files and trust
TRUSTED = a bug here can yield a wrong ANSWERED above TESTED with nothing independent to catch it. UNTRUSTED = its output is re-checked or can only refuse.
This is my judgement from headers and call sites; the code declares no formal trust boundary. `DESIGN.md` describes a kernel/solver split that is **not** how the code is built (draft 1).

| File (in `quod/`) | Job | Trust |
|---|---|---|
| `program.py` | parse blocks, run, match options, assign level/status | TRUSTED |
| `parse.py` | expression parser | TRUSTED |
| `evaluate.py` (2.3k lines) | evaluator: exact + interval, all builtins and `sp_*` operators, integrals | TRUSTED |
| `interval.py` | outward-rounded float intervals; axiom: libm within 4 ulps | TRUSTED |
| `hiprec.py` | arbitrary-precision enclosures; never proves `=` | TRUSTED |
| `solve.py` (2k lines) | domain search by exclusion, extrema, `Ode` | TRUSTED (header says "Untrusted search"; exclusions and level flags are not re-proved, and `guard` only re-checks points found) |
| `claims.py` | prove/refute identity, antiderivative, substitution, telescope, closed form | TRUSTED |
| `converge.py`, `gruntz.py` | limits and infinite sums with proofs | TRUSTED |
| `singular.py` | improper / singular integrals | TRUSTED |
| `sections.py` | areas by sections | TRUSTED |
| `certify.py` | `hint` lines and a float Newton proposer (both untrusted): a candidate prunes `solve.leaves` only after a Krawczyk certificate. `optimum` does not use it | TRUSTED (the certificate) |
| `checkpoint.py` | `run.py --checkpoint/--resume`: saves `leaves`, `bb` and integer enumeration with their flags; refused on another program or engine. Not saved: enumerations inside `Ev` | TRUSTED (a forged file could drop boxes) |
| `symdiff.py` | symbolic derivative and folding | TRUSTED |
| `attain.py`, `bounds.py` | is an extreme value reached; `m >= c` at equality | TRUSTED |
| `derived.py` | proves hand-worked constants | TRUSTED |
| `stdlib.flk` | library definitions in Quod, with the probability vocabulary (`tests/prob_tests.py`) | TRUSTED |
| `linalg.py` | exact matrices and eigenvalues through python-flint (`requirements.txt`), each result re-checked here | TRUSTED (the checks; flint is not) |
| `polys.py` | adapter from engine to exact-core operators | TRUSTED |
| `exactcore/` solvers (`real circle cplx salem cyclo graeffe krawczyk core ball series/`) | root counting/isolation, Mahler, series | UNTRUSTED where a certificate is replayed by `check.py`; `series/` replay: unsure |
| `exactcore/check.py`, `adapter.py` | independent certificate replay, release gate | TRUSTED |
| `exactcore/checker_cpp/`, `cppcheck.py` | optional 2nd check (`QUOD_CPPCHECK=1`, default off) | only refuses |
| `guard.py` | re-check answer against givens as written | only refuses/downgrades |
| `final_check.py` | own evaluator (rationals + Arb; Arb integrator for finite integrals, Taylor series for derivatives, validated Taylor steps for values of an ODE solution, FLINT for inverses, linear systems and polynomial roots) re-checks answers and refutations; shares only `parse.py`, `variant` and the text of `stdlib.flk` | only refuses/downgrades; TRUSTED for what it confirms |
| `isolate.py`, `pool.py` | process boundary and limits | unsure (affects which answers appear, not their maths) |

MCP: `mcp_server.py` (tools), `mcp_claim.py` (judges a claimed answer), `mcp_typed.py` (marks typed-in answers from the parsed program; only downgrades), `mcp_warm.py`. Tests: `tests/mcp_tests.py`.

Outside `quod/`: `tools/fingerprint.py` (cache key for tests; a bug would reuse stale results), `tools/` (explain, why, size, vocab, agree), `bench/` (benchmarks: questions, keys, scores),
`docs/LANGUAGE.md`, `VOCABULARY.md`, `TRANSLATOR_BRIEF.md` (language), `docs/SOUNDNESS_LEDGER.md` (known soundness history).

## Evidence levels
`evaluate.LEVELS`, strongest to weakest; a result takes the weakest flag raised on the way.
- **EXACT**: no flag raised; rational / exact algebra or a symbolic proof.
- **EXHAUSTIVE**: every case of a finite set was checked.
- **BOUNDED**: rigorous enclosures decided it (includes interval search; relies on the libm axiom).
- **TESTED**: something not proved: a sampled or merged root, rational identification, `intrel`, numeric point check, loose guard, unproved `derived`, hand-typed number (`--text`), **every `sp_limit` through `claims` (flagged "the level of every limit"; other limit paths ?)**. Not a proof.
- INCONCLUSIVE is a **status**, not a level: refused. `PROVED` / `GUESS` appear only in `DESIGN.md`.

## Testing
```
python -I -B tests/check.py quick            # after each fix
python -I -B tests/check.py full             # before a commit: all tests, no cache
python -I -B tests/check.py papers [--fresh] # the development exam papers (not in this repository)
python -I -B tests/check.py map              # which tests cover which engine file
```
- `full` does not run `papers`, which needs the development exam papers (not published). `accept` rewrites the accepted answers: only after inspecting the differences.
- **Rule for refactors and speed work: outputs must stay identical except `time`.** `papers` compares only status, answer and level; diff whole JSON lines to check the rest.
- Do not edit the engine while a check runs (it discards the run). Do not run tests while another session is benchmarking.
- Tests: `tests/*.flk` with expectations in `tests/run_tests.py`; `bench/soundness.flk`.
- Laptop rule: IDLE priority; a second worker only with `--jobs 2`.

## Adding a new rule
1. Pick the module by topic (limits `converge.py`/`gruntz.py`, identities `claims.py` `Normal`, integrals `evaluate.sp_integral`/`singular.py`, search `solve.py`).
2. New operator: a `sp_name` (unevaluated args) or `b_name` (values) method on `Ev` in `evaluate.py` (`?` check how `call` dispatches); exact-core ops go through `polys.py`.
3. It must prove its result or raise `Inconclusive`. If any step is unproved, `self.flags.add('TESTED')`; enclosures add `'BOUNDED'`; finite case checks `'EXHAUSTIVE'`.
4. Raise `Refuted` only when the reading is truly impossible.
5. Add positive **and** adversarial cases in `tests/`; register a new suite file in `FILES` in `tests/check.py`.
6. Update `docs/LANGUAGE.md`; regenerate the vocabulary (`tools/vocab.py`) if names changed.

## Known weak spots
- What `final_check.py` cannot re-check ships `confirmed: engine-only` at the engine's level, with the reason in `final`: limits and `suminf` (no rigorous tail bound written there), `area2` (2-D set, no rigorous integrator for it there), integrals that are infinite-range or have no sharp Arb enclosure, claims, ODE solutions it cannot follow (singular point, blow-up, corner of the right side, no uniqueness) or other than values y(t), complex numbers, hand-derived constants, `roots` of anything but a rational polynomial, real unknowns not fixed by linear equations, mixed integer/real unknowns, over 250,000 integer cases, 8 s budget.
- Engine parts that stay trusted even when it confirms: the parser, `variant`, the reading of `stdlib.flk`, `finish`'s level for confirmed results.
- With irrational values it confirms an option when every other option is excluded and the value agrees to 1e-30: exclusion is rigorous, equality is not proved.
- `engine` keeps what the engine said when a refutation that could not be re-checked forced a refusal (`engine_view` restores it for the engine's tests). `tests/final_check_tests.py` judges what ships; `bench/results/final_confirmed.json` lists paper answers that must stay `independent` (`papers` fails if one is lost).
- Mutation gate: `python -I -B tests/final_check_tests.py` (planted engine bugs must not pass at their level).
- `guard.py` checks sampled solution points (`thin`, up to `MAX_POINTS`); it cannot show that no solution was missed. Its 1e-6 "ok" is TESTED evidence.
- Interval soundness rests on libm being within 4 ulps (AX-LIBM).
- Speed: the tree-walking evaluator is the bottleneck; big files `evaluate.py`, `solve.py`.
- Time limits can change results (TIMEOUT/INCONCLUSIVE on a slow or busy machine).
- The translation from question to `.quod` is unverified by the engine; `--text`, `check` and `expect` only partly guard it.
- The C++ second check is off by default, and unavailable off Windows/WSL.
