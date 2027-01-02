# Changelog

Quod continues a private development line whose language versions are listed here. Detailed notes for each
version are in [`docs/releases/`](docs/releases/).

## 1.4.0
Translation checking: Quod now guards against the ways an AI was seen to translate a question into the wrong
program. Quod is still **beta**.

Open: a zero-width range written with trigonometry can still give a wrong BOUNDED answer (ledger 66, fix in 1.4.1). Release notes: docs/releases/RELEASE_v1.4.0.md.

What changes for you:
- **User-defined functions.** A declared function takes precedence over the built-in of the same name, including during symbolic evaluation. The localminima diagnostic names the correct operator.
- **Domain endpoints.** Search enclosures admitted excluded solutions and witnesses. Check membership separately, using exact values when available and refusing uncertain linear solutions.
- **Known issue.** A true witness in `any` can hide a type error in a later item. Evaluation order is unchanged.
- **Name checks.** The same restrictions apply inside range endpoints, ODEs, derived statements, shared declarations and each reading.
- **Comprehensions.** An index named `comp` no longer stops the file during lint.
- **Helper calls.** A user-defined helper such as `classify(a,b)` takes ordinary arguments, including inside a derivative.
- **Reserved constants.** Binding `e`, `pi` or `inf` is now an error. This prevents a local name from changing an exponential series or an extremum comparison. The name `i` remains available.
- **Sums, products and counts of polynomial roots.** The conventions now say that "the roots" of a polynomial
  means all complex roots with multiplicity unless the question says real. If a polynomial also has non-real
  roots, `realroots` is refused unless the program states `note reading: real roots only`, even for a bare list
  or a list that is rebuilt before use. The same holds for `solutions` and `count` of one polynomial equation
  over the whole real line. `countroots` keeps its answer with a warning; `maxrealroot` is unchanged.
- **Exact coefficients inside root operators.** `coeffs(p(x), x, d)` used inside `powersums` and similar now
  keeps exact rational coefficients, so reversing a polynomial's coefficients gives an exact answer instead of an
  error.
- **Proved search windows.** `bound n in L..U because not (G)` searches all integers through a finite window, after
  Quod proves that G fails outside it on both sides. An unproved window is refused. A bare range described as
  chosen or restated by hand now carries a warning.
- **Contested conventions.** A single `note reading:` that cites a contested convention (C1, C5, C17, C29, C32 or
  C42) now carries a warning suggesting two readings.
- **New names.** Programs use the `.quod` extension and the MCP tools are `check_quod`, `restate_quod`,
  `lint_quod` and `quod_language_help`. `.flk` files, the old tool names and `FLK_` settings keep working.
- **Fixed: wrong answers from a reused derivative (present in 1.3.0).** A value such as `a := f'(0)`, where `f`
  reads an outer variable, could be reused after that variable changed. In 1.3.0 this gave proved wrong EXACT,
  EXHAUSTIVE and BOUNDED answers and one option chosen by elimination, none with the K1 mark. An independent review
  found it; see soundness ledger entry 51.
- **Fixed: wrong answers from a cached helper call and from primed derivatives (present in 1.3.0).** Two
  rational roots closer than the float precision could share one cached result, and `f'(a)` could capture a
  user variable named `__p1` or `__p2`. In 1.3.0 both gave proved wrong EXACT, EXHAUSTIVE or BOUNDED answers,
  none with the K1 mark. An independent review found them; see soundness ledger entries 52 and 53.
- **Fixed: `true` turned into the number 1 when a sum or list was expanded (present in 1.3.0).** `cases` then
  took the wrong branch, giving proved wrong EXACT counts, none with the K1 mark. A related shortcut read a
  user-defined `true`. Found by independent review; see soundness ledger entries 54 and 55.
- **Fixed: a wrong integral when its variable had the same name as a found value (present in 1.3.0).**
  `[m=0, integral(cases(m=0,1,0), m, 1, 2)]` after `find m = min x` gave an enclosure of 1; it is 0.
  Soundness ledger entry 57.
- **Changed: `true` and `false` cannot be used as names, and `all` and filters need truth values.** Both were
  ways to get a wrong labelled answer (ledger entries 56 and 58); such programs are now an ERROR, as `any`
  already was. A sum, product or all over one item keeps its type check.
- **Trade-off:** a question that really asks about real roots now needs the `real roots only` note, or it is
  refused. A refusal is never a wrong answer.

Evidence (blind translation pilots; a new ChatGPT chat translated fresh questions using only the public docs):

| Pilot | Engine | Right | Proved wrong | Refused |
|---|---|---|---|---|
| 1 | 1.3.0 | 29 | 0 | 1 |
| 2 | 1.3.0 | 25 | 1 | 4 |
| 3 | 1.4 guards | 27 | 0 | 3 |
| 4 | 1.4 guards | 30 | 0 | 0 |

The one proved-wrong answer (pilot 2) came from following the old root convention; it is now refused. In pilot 3
the translator chose a wrong search window twice; run without the new proof, the same programs gave proved wrong
answers (-16 and 105), and with it they are refused. The answer keys were hashed before the runs of pilots 2 to 4,
not pilot 1. 120 questions are too few to state an error rate.

Soundness bench (545 traps, strict scorer): 308 right, 237 refused, 0 wrong on GitHub (Windows, Linux and macOS).
No answer or proof label on the bench or the 918 regression questions changed.

How this release was made: ChatGPT (Codex) wrote the patches as an outside reviewer, design first and test first.
Each patch was reproduced as failing tests on the old code, applied, checked by deliberately breaking it, and
re-tested before it was merged. K1 did not change.

## 1.3.0
K1 checks many more kinds of answers, and an outside audit of K1 found 41 problems, all now closed. Quod is
still **beta**.

What changes for you:
- **The mark now says what it promises:** `checked by K1 — only the maths of the code as written`. K1 checks
  the .flk program; it does not check that the program is the right reading of the English question. A
  `note reading:` line is shown after the mark word for word. Quod never guesses a reading.
- **More answers are re-checked by K1:** 46 new kinds, among them integrals (with parameters and cuts), linear
  systems, determinants of finite matrices, list folds, floor cells, trigonometric peaks, extrema with absolute
  values, means, telescoping and factorial series, root order and multiplicity, vectors and disks.
- **Language change: a list position must be in range.** `xs[-1]` and other negative positions are now an
  error instead of counting from the end. This was never documented, and no test, example or bench question
  used it.
- **Fixes from the K1 audit:**
  - K1 no longer marks an answer from a program with a slip, a broken line or a convention such as "natural
    numbers" (read as C1).
  - The displayed witness must match the point K1 proved.
  - **A wrong proof label is fixed (ledger 50).** Inside `=` and `!=`, 1.2.0 ignored the real domain of a square
    root: `sqrt(x) != 1` over x in -2..0 counted 3 (true 1) and was labelled EXHAUSTIVE. Seven such questions
    are now answered correctly. K1 had refused all of them, so none carried the K1 mark.
- **Inside:** large engine files were split and repeated code merged, with identical behaviour.

Soundness bench (545 traps, strict scorer): 308 right, 237 refused, 0 wrong on GitHub (Windows, Linux and macOS).
No answer on the bench or in the 918 regression questions changed from right to wrong.

How this release was made: ChatGPT (Codex) wrote the patches (47 to 92, hardening H0 to H6, the mark wording) as
an outside reviewer, test first. A second ChatGPT session wrote failing tests and reviewed every K1 change. Each
patch was reproduced as failing tests on the old code, applied, and re-tested before it was merged. The K1 source
changed only after independent review of each change; its new hash was approved before release.

## 1.2.0
The independent checker K1 now re-checks many proved answers itself. **No answer and no proof label changed**
(ledger unchanged). Quod is still **beta**.

What changes for you:
- **Independent replay.** K1 checks the maths of the code as written. When it accepts a certificate,
  the command line and AI interface include `k1_mark`. An answer without this mark is
  exactly as proved as in 1.1.1, because K1 does not yet cover every kind of question.
- **What K1 covers so far:** exact polynomial and rational claims; finite counting questions; least and greatest
  values (min, max, inf, sup) of a rational function of one variable, or of two variables joined by one linear
  equation, with conditions that may use `sqrt`, `abs` and `ln`; sums of a polynomial times a power, such as
  `suminf(k^2/2^k, k, 0)`; first and second derivatives at a point; norms and projections of complex vectors.
- **K1 is pinned:** its source has a fixed SHA-256 checked at run time and after a clean install. Every change to
  it was reviewed by someone other than its author before the new hash was accepted.
- Some K1 checks need the optional `recheck` extra (SymPy) to build their certificate. A basic install may leave
  those answers without the mark.
- **AI interface (MCP):** K1 is loaded once and kept warm, so checked answers do not slow each call down.

Soundness bench (545 traps, strict scorer): 308 right, 237 refused, 0 wrong on GitHub (Windows, Linux and macOS).

How this release was made: patches 35 to 46 were written by ChatGPT (Codex) as an outside reviewer, test first.
Each patch was reproduced as failing tests on the old code, applied, and re-tested before it was merged. Each
change to the K1 source was read independently of its author before its hash was approved.

## 1.1.1
Fixes for the wrong answers found by the first fresh outside review of 1.1.0, and the last open concrete issue
(ledger 47 to 49). **1.1.0 and earlier give these wrong answers.** Quod is still **beta**.

What changes for you:
- **Complex vectors:** `norm`, `dist` and `proj` use the standard complex inner product, which conjugates the
  first vector (docs/CONVENTIONS_PROPOSAL.md). Before, `dist([2+i,3],[2,2])` was "0, EXACT"; it is now the square
  root of 2. `norm([3,4*i])` is 5, and `proj(b,a)` conjugates `a`.
- **`dot` refuses complex vectors.** Write the sum you mean with `conj`, for example
  `sum(conj(u[k])*v[k] for k in 0..2)`.
- **`rank` of a complex matrix** raised an error. Exact entries such as `i` or `1/3+2*i` now get an exact rank;
  other complex entries get a refusal.
- **AI interface (MCP):** an answer that is an integer only because the question promised one now reads
  "CONDITIONAL on the question promising an integer answer" instead of "PROVED", and answer keys and translation
  checks no longer grade it as proved right or wrong.

The review wrote 88 new questions: 69 right, 5 wrong with proof labels (all complex vectors), 13 refused and
1 error. Its questions are kept as regression tests (tests/review4), and GitHub runs them on every push.

Soundness bench (545 traps, strict scorer): 308 right, 237 refused, 0 wrong on GitHub (Windows,
Linux and macOS). No answer changed; trap m6 sits near the time limit and can be refused on slower machines.

How this release was made: the review questions were written by ChatGPT, and patches 32 to 34 were written by
ChatGPT (Codex) as an outside reviewer, test first. Each patch was reproduced as failing tests on the old code,
applied, and re-tested before it was merged.

## 1.1.0
Fixes for every wrong answer with a proof label found by outside reviews of 1.0.4 and of the development
branch after it (ledger 22 to 46). **1.0.4 and earlier can give these wrong answers, with proof labels** (each was
reproduced on the development branch, not on every old release). Quod is still **beta**: a fresh review of 1.1.0
comes next.

What changes for you:
- **Some answers that were "proved" are now refused**, because the proof did not hold: derivatives of fractional or
  negative order; derivatives of expressions containing `ln(0)`, `1/0`, `tan(pi/2)` or a divergent integral; limits
  of oscillating terms such as `sin(1/x)/10^12`; minima and maxima that are approached but never attained.
- **Some answers change value**, because the old value was wrong:
  - names: a helper or named value whose letter matches a loop index or unknown no longer captures it (`z := 1+i`
    inside `for i in ...`);
  - `cosh` of an imaginary argument, such as `cosh(i*pi/2) = 0`, is now true;
  - `eigenvalues` are ordered correctly when real parts tie, or refused when the order cannot be certified;
  - several `find min` / `find max` lines over an integer unknown no longer limit each other;
  - near equality: `closed_form(sin(pi/6), 0.50000000000000001)` and similar were "true, EXACT"; they are now false.
- **Conditions:** `and`/`or` need every operand to have a value (docs/CONVENTIONS_PROPOSAL.md). The soundness bench can
  re-score with the old rule: `bench/soundness.py --legacy-booleans`.
- Also fixed: an unrelated integral hiding `ln(pi-pi)`; poles lost under `atan` or exponent zero; constants confirmed
  on impossible data; witnesses outside their range; singular linear systems; nearby results merged into one value;
  targets undefined at a solution; equal pick positions hiding different choices; `expect` accepting near-integers
  and probabilities above one; witnesses hiding later undefined points; close false options surviving elimination;
  false periods from `floor`, `cases` and `sgn`; cancelled poles giving false minima.

Each fix came with tests that failed first; the review questions are kept as regression tests (tests/review,
tests/review2, tests/review3, and 95 stock answers that must stay right), and GitHub runs them on every push.

Soundness bench (545 traps, strict scorer): 307 right, 238 refused, 0 wrong on the laptop (GitHub
usually 308: trap m6 sits near the time limit). Under the strict and/or rule four trap keys now require a refusal.

How this release was made: the review questions were written by ChatGPT, and patches 06 to 31 were written by
ChatGPT (Codex) as an outside reviewer, test first. Each patch was reproduced as failing tests on the old code,
applied, and re-tested before it was merged. Every claim rests on the tests in this repository.

## 1.0.4
Fixes for wrong answers with a proof label found by an outside review; all were given by 1.0.0 to 1.0.3.
- Infinite sums: a divergent series could get a finite EXACT sum after regrouping its periodic part, such as
  `suminf(1-2*mod(k,2)+1/2^k,k,0)` = 2. Each residue class must now converge on its own (ledger 16).
- Identities with `cases`: a condition with no value at some point, such as `0/x = 0`, was folded away and the
  identity proved (ledger 17). Rule decided: `cases` conditions are read in order; a branch that can never be
  reached may contain anything (docs/CONVENTIONS_PROPOSAL.md).
- Integrals in `closed_form`: an undefined integrand such as `0*ln(0)` or `0/(x-x)` was integrated as 0 (ledger 18).
- Elimination: `1/(1/y)` and `(c/y)^0` lost their pole at 0, so a minimum that is never attained was reported
  (ledger 19).
- Infinite sums: `sin` and `cos` were bounded by 1 even where their argument has no value, such as
  `sin(1/(k-100))` (ledger 20).
Each fix came with failing tests and generated variants first; on 50 targeted questions the wrong answers went
from 26 to 0 and all 20 right ones stayed right. The soundness bench is unchanged.

Also in 1.0.4:
- `quod --help` and `-h` print the usage; no file, a missing file or an unknown option gives a message and exit
  code 2 instead of a traceback.
- `FLK_CPPCHECK=required`: an answer the C++ checker could not replay (not built, or an unsupported kind) is
  refused instead of passed on with a note.
- Saved searches (`--checkpoint`, `--resume`) are invalidated by a change in any engine file, nested folders
  included, and by a change of python-flint, SymPy or mpmath.
- docs/VOCABULARY.md lists `find t = forall|exists cond`.
- Tests: the option-count warning for a reading with no options line, and the security test counts its replies.

## 1.0.3
Quod is now labelled **beta**. An outside review of v1.0.2 found answers marked as proved that are wrong; they
are listed in [`docs/KNOWN_ISSUES.md`](docs/KNOWN_ISSUES.md). **Versions 1.0.0 to 1.0.2 give the wrong answers
fixed below, with proof labels.** The README no longer says Quod never guesses, and it now separates answers that
carry a proof claim from those only tested.
- Fixed: `x^2 = 10^40` was answered "no solution", proved. A range beyond the search that could not be ruled out
  now gives a refusal (ledger 12, 13).
- Fixed: the printed error bar of an algebraic root of degree 3 or more, such as `x^3 = 2`, could miss the root,
  while marked EXACT and independently confirmed. The radius is now measured from the printed centre and rounded
  up (ledger 14).
- Fixed: `area2` could give a large area for a thin strip, drop an undefined coefficient, or accept reversed
  bounds or one name for both coordinates (ledger 15). A recurrence undefined at its first step is refused.
- macOS: a memory watchdog for worker processes. CI now runs the tests on macOS, Linux and Windows.

## 1.0.2
- Tested on Linux (Ubuntu 24.04): the full test suite passes, with the same soundness result as on Windows
  (311 right, 234 refused, 0 wrong of 545), and the C++ second checker builds natively.
- Fixed on Linux and macOS: question processes no longer use `preexec_fn`, which can hang a program that runs
  threads (the worker pool does); the memory limit is set with `prlimit` instead. A finished question's process
  group is always ended, so nothing it started is left running. The MCP server's worker gets its own process group.
- Worker processes run at the lowest priority on Linux and macOS too.

## 1.0.1
- Fixed: after a normal `pip install .` (not editable), `quod` crashed on every run, because the restatement and
  mismatch modules were in `tools/`, which is not installed. They now live in `quod/`, with shims at the old paths;
  the MCP language help ships with the package. Two tests guard this.
- The MCP server reports the package version (it said 0.1.0).

## 1.0.0 (first public version)
- Runs on Windows, Linux and macOS: question processes are isolated by a Windows job object, or on Linux by a data
  segment limit and a process group (`quod/sandbox.py`). The C++ second checker builds natively on Linux and macOS.
- Packaging: `pip install -e .` gives the `quod` and `quod-mcp` commands.
- 22 worked examples in `docs/EXAMPLES.md`, each run by the tests; `--lint` finds unknown names and functions and
  says how to fix common slips.
- Research-specific tools of the development line are not included.

## Language 1.3.0
- `find s = set x`: the exact solution set of one real unknown (rational functions, `abs`), independently
  re-checked with SymPy.

## Language 1.2.0
- Exact quadratic optimum; tail bounds; elimination; excluded points and inconsistent data refused.

## Language 1.1.0
- Reader view (`--read`).

## Language 1.0.0
- First complete version: blind tests v3 to v6 and the break test, 360 questions, 0 wrong.
