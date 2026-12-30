# Changelog

Quod continues a private development line whose language versions are listed here. Detailed notes for each
version are in [`docs/releases/`](docs/releases/).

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
