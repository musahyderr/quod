# Changelog

Quod continues a private development line whose language versions are listed here. Detailed notes for each
version are in [`docs/releases/`](docs/releases/).

## Unreleased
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
