<div align="center">

# Quod

**Maths answers with their level of proof shown.**

An experimental mathematics engine for checking the answers of AI systems, and your own.

**Beta.** Outside reviews found answers marked as proved that were wrong. All found so far are fixed (the last in 1.1.1). Read [Known issues](docs/KNOWN_ISSUES.md) before relying on any result.

[![Licence: AGPL v3](https://img.shields.io/badge/licence-AGPL--3.0-blue.svg)](LICENSE)
![Python 3.12+](https://img.shields.io/badge/python-3.12%2B-blue.svg)
![Platforms](https://img.shields.io/badge/platforms-Windows%20%7C%20Linux%20%7C%20macOS-lightgrey.svg)
![Status: beta](https://img.shields.io/badge/status-beta-orange.svg)

</div>

---

Language models are very good at mathematics, and sometimes confidently wrong. Quod is the referee. A question is
written as a short program; Quod computes the answer and says how it got it: proved, checked numerically
only (TESTED), or refused. Quod aims never to give a wrong proved answer, but it does not meet that aim yet: see
[Known issues](docs/KNOWN_ISSUES.md).

```
question 2
note cancelling by hand gives x = 1, where the left side has no value
var x in R
given (x^2 - 1)/(x - 1) = 2
find s = set x
answer s
end
```

```
$ quod --read examples/first.flk

1  -1 < x < 2
    Proved exactly
    Independently confirmed

2  no real x
    Proved exactly
    Independently confirmed

3  ≈ 18
    Proved to 8 decimal places

4  No solution
    The conditions cannot all hold at once.
    Proved
```

Question 2 is a classic trap: cancel the factor and you get x = 1, but there the fraction has no value. Question 4
gives data that cannot all be true; Quod answers *No solution* instead of a number.

## Why Quod

| | A language model alone | A computer algebra system | **Quod** |
|---|---|---|---|
| Finds answers | yes | yes | yes |
| Proves them | no | rarely says | **every answer carries its level of proof** (beta: some labels are wrong) |
| When unsure | answers anyway | often answers anyway | **aims to refuse** |
| Excluded points, domains | easy to miss | easy to miss | checked automatically |
| Inconsistent data | computes anyway | computes anyway | **No solution** |
| Reads the question back | no | no | **restates the program in plain words** |

## Results

The blind tests use this protocol: the answer key's SHA-256 was committed before any translation was run, and frozen scores are
never changed. Details and every number: [`docs/BENCHMARKS.md`](docs/BENCHMARKS.md) and
[`docs/COMPARISON.md`](docs/COMPARISON.md).

| Test | Result |
|---|---|
| 545 adversarial traps, strict scorer, v1.1.0 (637538b, laptop run) | 307 key matches, 238 refusals including 68 errors, 0 scored wrong. All 206 refusal keys received no answer. The matches split into 34 EXACT, 25 EXHAUSTIVE, 126 BOUNDED, 110 TESTED and 12 by elimination. Of the 126 BOUNDED, 14 rely on an integer promise. That leaves 171 direct proof labels without a recorded promise. A key match does not validate a proof. |
| Same traps, earlier runs | v1.0.4 (strict re-score): 310 matches, 0 wrong. The strict and/or rule of 1.1.0 changed eight trap keys (er11 to er15, er49, er56, t7); four of them now require a refusal (no minimum, or a filter hiding a missing value). Older scores: `--legacy-booleans`. Trap m6 (TESTED) is near the 40-second limit and matches only on faster machines; GitHub usually scores 308. Trap p20 uses an undeclared x despite its numeric key and counts as a refusal throughout. |
| Blind tests v3 to v6 and the break test (360 questions) | 0 scored wrong (246 right, the rest refused), under the original scorer, not re-scored here |
| Translator tests T1 and T2 (120 questions, an AI translating) | 115 right, 2 wrong, 3 refused |
| Hard answer-key check K2 (20 hidden mistakes) | AI alone 18; AI + SymPy **20**; AI + Quod **20**, with a proof level for each verdict; both tools also found 2 errors in the setter's own key |

**What the tests do not show:** Quod was not more accurate than an AI using SymPy; it was slower; and it refuses
some questions that have an answer. Its aim is certainty, not score; see [Known issues](docs/KNOWN_ISSUES.md) for where it falls short. See [What Quod cannot do](#what-quod-cannot-do).

## Evidence levels

Every answer says how it was obtained. A level is only ever lowered by later checks, never raised.

| Level | Meaning |
|---|---|
| **EXACT** | Exact arithmetic or algebra: `2/3`, `1 - 2*sqrt(2)`, `x = 2 or x = 3` |
| **EXHAUSTIVE** | Every case was checked |
| **BOUNDED** | The true value lies inside the printed error bar, by interval arithmetic with outward rounding |
| **TESTED** | Checked numerically, not proved: do not rely on it alone |
| *refused* | Quod could not prove an answer. **A refusal is never a wrong answer.** |

Where it can, an independent second computation (different code, sometimes a different library) solves the question
again; the answer is then marked **independently confirmed**.

## Install

Quod needs Python 3.12 or later and [python-flint](https://pypi.org/project/python-flint/).

```bash
git clone https://github.com/musahyderr/quod.git
cd quod
pip install -e .            # the `quod` and `quod-mcp` commands
pip install -e ".[recheck]" # optional: SymPy, for the independent re-check of solution sets
```

Or, without cloning: `pip install "quod[recheck] @ git+https://github.com/musahyderr/quod"`.
Without installing: `pip install -r requirements.txt`, then `python -I -B run.py FILE.flk`.

## Use

```bash
quod examples/first.flk            # one JSON line per question
quod --read examples/first.flk     # a reader's view: the answer and how it was proved
quod --lint program.flk            # faults of writing, with how to fix them; computes nothing
quod --restate program.flk         # what the program asks, in plain words
```

### With an AI assistant (MCP)

`quod-mcp` (or `python -I -B mcp_server.py`) is a [Model Context Protocol](https://modelcontextprotocol.io) server.
An assistant can translate a question, have Quod read it back and check it, verify a claimed answer, compare two
independent translations, or check a whole answer key.

```json
{ "mcpServers": { "quod": { "command": "quod-mcp" } } }
```

## The language in one minute

```
question 1
f(x) := x^3 - 6x^2 + 9x + 1       # define functions and values
var x in [0, 5]                   # unknowns and their ranges
given f(x) >= 1                   # conditions
find m = max f(x)                 # value, solutions, count, set, max, min, sup, inf, forall, exists
answer m
end
```

- [`docs/LANGUAGE.md`](docs/LANGUAGE.md): the language and the rules for translators
- [`docs/EXAMPLES.md`](docs/EXAMPLES.md): 22 worked examples, each run by the tests
- [`docs/VOCABULARY.md`](docs/VOCABULARY.md): every name a program may use
- [`docs/CONVENTIONS.md`](docs/CONVENTIONS.md): standard readings of exam questions

## How it works

1. **Parse and restate.** The program is parsed by Quod's own parser (nothing reaches Python `eval`) and read back
   in plain words, so a reader can check that it asks the question.
2. **Compute.** Exact arithmetic first. Where that is not possible, interval arithmetic with outward rounding:
   every number carries a range that is guaranteed to contain the true value. Unknowns are searched by branch and
   bound; integers are enumerated; polynomial roots are counted and isolated exactly with certificates.
3. **Guard.** Excluded points, domains, consistency of the data, declared sanity bounds and alternative readings.
4. **Re-check.** An independent final check recomputes the answer with other code. It can confirm, downgrade or
   refuse, never upgrade.
5. **Isolate.** Each question runs in its own process with hard time and memory limits.

More: [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md). Every wrong answer ever found in the engine, and its fix:
[`docs/SOUNDNESS_LEDGER.md`](docs/SOUNDNESS_LEDGER.md).

### Independent checkers

- `quod/final_check.py`: recomputes answers with code that shares nothing with the solver.
- `quod/setcheck.py`: solution sets solved again by SymPy and compared piece by piece.
- `quod/exactcore/check.py` and `checker_cpp/check.cpp`: every exact polynomial result carries a certificate that is
  replayed in Python and, with `FLK_CPPCHECK=1`, in C++ with GMP (`FLK_CPPCHECK=required` refuses an answer the
  C++ checker could not replay).
- `kernel/k1/` contains the independent checker for claim certificates (`tests/k1_tests.py`). Its source is pinned by SHA-256.

The mark **“checked by K1 — only the maths of the code as written”** means K1 replayed and accepted the certificate for the .flk program.
It does not establish whether that program expresses the English question correctly.
A `note reading:` line appears beside the mark so you can compare the stated reading with the question.

## What Quod cannot do

- **Some proof labels are wrong in this beta.** An outside review found wrong answers marked EXACT, BOUNDED or
  independently confirmed. They are listed in [Known issues](docs/KNOWN_ISSUES.md) and fixed one by one, each with a
  test that failed first.
- **Translation is the weak point.** Quod proves the answer to the program it is given. A program that does not say
  what the question asks gets a proved answer to the wrong question. The plain-words restatement, two independent
  translations and the guards reduce this risk; they do not remove it.
- **Scope.** School and olympiad-style mathematics: algebra, calculus, inequalities, counting, probability,
  polynomials, sums and limits. No proofs in words, no geometry figures, little university mathematics.
- **Some answerable questions are refused** (32 of 339 on the v1.1.0 trap run), for example claims "for every real x" over
  the whole line, and some values that need extreme precision.
- **Large counts are slow.** Quod is written in Python; a count over millions of cases can reach the time limit.
- **Platforms:** the full test suite passes on Windows, Linux and macOS (GitHub runs it on all three). On macOS the memory
  limit of question processes is a watchdog, so a fast allocation can overshoot it briefly (see Known issues).

## Repository

```
quod/            the engine (parser, evaluator, solver, guards, final check, exact core)
run.py           the command line (`quod`)
mcp_server.py    the MCP server (`quod-mcp`)
tools/           restatement, translation agreement, vocabulary, certificate tools
kernel/k1/       the independent K1 checker
docs/            language, examples, benchmarks, architecture, soundness ledger
tests/           the test suite (`python -I -B tests/check.py full`)
bench/           blind benchmarks: questions, hashed keys, frozen outputs and scores
examples/        programs to start from
```

## Testing

```bash
python -I -B tests/check.py full                     # every suite and test question
python -I -B bench/soundness.py bench/soundness.flk replies.jsonl  # all 545 replies required
python -I -B bench/soundness.py bench/soundness.flk --rescore replies.jsonl
```

Every change must keep the soundness bench at 0 wrong. A fix comes with a test that failed first.

## Licence

Quod is free software under the [GNU Affero General Public License v3.0](LICENSE). If you cannot use AGPL
software, a commercial licence is available: musahyder7@gmail.com.

## Author

**Musa Hyder**

Quod was developed with the help of AI coding assistants. Its benchmark questions were written by ChatGPT, and
K1 was written separately from the engine as an independent check. Every claim above rests on the tests in this
repository, not on any assistant's word.
