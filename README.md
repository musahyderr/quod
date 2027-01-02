<div align="center">

# Quod

**A language for mathematics that tells you which answers you can trust.**

Write a maths question as a short program. Quod answers it, says whether the answer is proved, only checked numerically, or refused, and reads the question back in plain words. Use it to check answer keys, AI answers and your own work.

[![Licence: AGPL v3](https://img.shields.io/badge/licence-AGPL--3.0-blue.svg)](LICENSE)
![Python 3.12+](https://img.shields.io/badge/python-3.12%2B-blue.svg)
![Platforms](https://img.shields.io/badge/platforms-Windows%20%7C%20Linux%20%7C%20macOS-lightgrey.svg)
![Status: beta](https://img.shields.io/badge/status-beta-orange.svg)

[Why Quod](#why-quod) · [What you can do](#what-you-can-do-with-quod) · [Quick start](#quick-start) · [How to read an answer](#how-to-read-an-answer) · [The language](#the-language) ·
[AI assistants](#using-quod-with-an-ai-assistant) · [Results](#results) · [Limits](#limits) · [Docs](#documentation)

</div>

> [!WARNING]
> **Beta.** Outside reviews have found answers labelled as proved that were wrong. Every one found so far is fixed
> (the latest in 1.4.0, after nine review rounds) or listed as open; all are in the [soundness ledger](docs/SOUNDNESS_LEDGER.md). Read
> [Known issues](docs/KNOWN_ISSUES.md) before relying on any result.

---

## Why Quod

AI systems, students and answer keys all make maths mistakes, and most of them look confident. A calculator or a
computer algebra system gives you a number, but it does not tell you whether to trust it, and it does not notice
when the question was set up wrong.

Quod is a small language for writing maths questions as programs. When you run a program, Quod answers it **and
tells you exactly how far to trust the answer**: proved, only checked numerically, or refused. It also reads your
program back in plain words, so you can check it asks the question you meant.

## What makes Quod different

| Strength | What it means for you |
|---|---|
| **A level of proof on every answer** | EXACT, EXHAUSTIVE, BOUNDED, TESTED or refused. A proved answer and a numerical guess never look the same. |
| **Refuses rather than guesses** | When Quod cannot establish an answer, it says so. On the 545-question soundness bench it refused 237 and got **0 wrong**. |
| **Reads the question back** | Every program is restated in plain words, so a misread question is visible before you trust the answer. |
| **An independent second check** | The small K1 kernel and a separate final checker re-verify many answers without trusting the engine. |
| **Public record of its own mistakes** | Every wrong answer ever found is in the [soundness ledger](docs/SOUNDNESS_LEDGER.md), with its cause and the test that now guards it. |
| **Built to work with an AI** | The AI translates the question; Quod does the mathematics and says how far to trust it. |

**How it compares.** A computer algebra system such as Mathematica or SymPy covers far more mathematics, but gives a
number without saying whether to trust it. A proof assistant such as Lean gives near-certain proofs, but each one takes
an expert hours to write. Quod sits between them: answers in seconds for exam-style questions, each with an honest
level of proof.

## What you can do with Quod

### 1. Check an answer key

Give Quod the questions and the claimed answers. Each answer comes back **proved correct**, **proved wrong** or
**cannot prove**, with the reason. This run is real:

| Question | Claimed | Quod | Verdict |
|---|---|---|---|
| Sum of k² for k = 1 to 20 | 2870 | 2870 | **Proved correct** |
| How many n from 1 to 100 are divisible by 3 or 7? | 47 | 43 | **Proved wrong** (the overlap was counted twice) |
| Greatest value of x³ − 3x on [0, 3] | 18 | 17.9999999995 ± 5.5·10⁻¹⁰ | **Cannot prove**: it agrees, but an error bar cannot prove an exact value |

The third row is the point of Quod: it agrees with 18, but it will not call that proved, because its method only
pinned the value down to a tiny interval.

### 2. Check an AI's answer

Connect Quod to an AI assistant (through MCP, see [below](#using-quod-with-an-ai-assistant)). The assistant
translates the question into Quod, and Quod tests the assistant's answer: **proved correct**, **proved wrong** or
**cannot prove**. In a test with 20 hidden mistakes in a hard answer key, an AI alone caught 18, with one false
alarm; **the same AI with Quod caught all 20, with no false alarms** ([details](docs/COMPARISON.md)).

### 3. Catch the traps people fall into

Quod checks the things that are easy to miss by hand: points where an expression has no value, domains of roots
and logarithms, and data that contradict each other.

| Question | The usual quick answer | Quod |
|---|---|---|
| Solve (x² − 1)/(x − 1) = 2 | x = 1, by cancelling the factor | **No real x**, proved: at x = 1 the fraction has no value |
| 60% play a sport, 50% play music, 5% both. What percentage do neither? | −5% | **No solution**, proved: the numbers cannot all be true |

### 4. See what a program really asks

`quod --restate` turns a program back into plain words, and `quod --lint` points out faults of writing. Two
people (or two AIs) can translate the same question independently, and Quod reports whether their answers agree.
A wrong translation is the main way a proved answer can still answer the wrong question, so Quod gives you the
tools to catch it.

### 5. Compute with guarantees

Quod is a full language for school and olympiad-style maths: exact algebra, equations and inequalities, maxima and
minima, counting, probability, sums, limits, integrals and polynomials. Exact arithmetic where possible; otherwise
error bars that are mathematically certain to contain the true value.

### Measured, not claimed

| Test | Result |
|---|---|
| 545 trick questions written to catch the engine out | **0 wrong answers**: 308 right, 237 refused |
| Find the mistakes in a hard answer key (20 hidden mistakes) | AI alone 18 · AI + SymPy 20 · **AI + Quod 20, each with a proof level** |

An AI using SymPy also caught all 20; Quod's difference is that every verdict says how sure it is. Full numbers
are in [Results](#results).

## Quick start

**Requirements:** Python 3.12 or later. [python-flint](https://pypi.org/project/python-flint/) is installed
automatically.

```bash
git clone https://github.com/musahyderr/quod.git
cd quod
pip install -e .              # installs the `quod` and `quod-mcp` commands
pip install -e ".[recheck]"   # optional: SymPy, for extra independent checks
```

Other ways to install:

- Without cloning: `pip install "quod[recheck] @ git+https://github.com/musahyderr/quod"`
- Without installing: `pip install -r requirements.txt`, then `python -I -B run.py FILE.quod`

Run the example:

```bash
quod --read examples/first.quod
```

## A first example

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
$ quod --read examples/first.quod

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

Question 2 is a classic trap. Cancelling the factor gives x = 1, but the fraction has no value there. Question 4
gives data that cannot all be true, so Quod answers *No solution* instead of a number.

## How to read an answer

### Level of proof

Every answer states how it was obtained. Later checks can only lower a level, never raise it.

| Level | Meaning |
|---|---|
| **EXACT** | Exact arithmetic or algebra, for example `2/3`, `1 - 2*sqrt(2)`, `x = 2 or x = 3` |
| **EXHAUSTIVE** | Every case was checked |
| **BOUNDED** | The true value is inside the printed error bar (interval arithmetic with outward rounding) |
| **TESTED** | Checked numerically, **not proved**. Do not rely on it alone |
| *refused* | Quod could not prove an answer. **A refusal is never a wrong answer** |

### Extra confirmations

- **Independently confirmed:** a second computation, with different code and sometimes a different library, solved
  the question again and agreed.
- **checked by K1 — only the maths of the code as written:** K1, a small checker written separately from the
  engine, replayed the certificate of the answer and accepted it. This covers the maths of the program only, not
  whether the program is the right reading of the English question. If the program states its reading in a
  `note reading:` line, that reading is shown next to the mark, word for word. Quod never guesses a reading.

## The language

A program lists what is defined, what is unknown, what is given and what to find:

```
question 1
f(x) := x^3 - 6x^2 + 9x + 1       # define functions and values
var x in [0, 5]                   # unknowns and their ranges
given f(x) >= 1                   # conditions
find m = max f(x)                 # value, solutions, count, set, max, min, sup, inf, forall, exists
answer m
end
```

| Guide | Contents |
|---|---|
| [Language](docs/LANGUAGE.md) | The language and the rules for translators |
| [Examples](docs/EXAMPLES.md) | 22 worked examples, each run by the tests |
| [Vocabulary](docs/VOCABULARY.md) | Every name a program may use |
| [Conventions](docs/CONVENTIONS.md) | Standard readings of exam questions |

## Command line

Save new programs as `.quod`. Existing `.flk` files work with the same commands.

```bash
quod program.quod             # one JSON line per question
quod --read program.quod      # a reader's view: the answer and how it was proved
quod --lint program.quod      # writing faults and warnings
quod --restate program.quod   # what the program asks, in plain words
```

## Using Quod with an AI assistant

`quod-mcp` (or `python -I -B mcp_server.py`) is a [Model Context Protocol](https://modelcontextprotocol.io) server.
Use `quod_language_help` for syntax, `restate_quod` to read the program back, `lint_quod` for warnings and `check_quod` to run it.

Deprecated aliases still work. `check_flk`, `restate_flk`, `flk_language_help` and `lint_flk` correspond to `check_quod`, `restate_quod`, `quod_language_help` and `lint_quod`, respectively.

Through it an assistant can:

- translate a question and have Quod read it back;
- check a program and verify a claimed answer;
- compare two independent translations of the same question;
- check a whole answer key.

```json
{ "mcpServers": { "quod": { "command": "quod-mcp" } } }
```

## How it works

1. **Parse and restate.** Quod's own parser reads the program (nothing reaches Python `eval`) and restates it in
   plain words, so a reader can check that it asks the intended question.
2. **Compute.** Exact arithmetic first. Where that is impossible, interval arithmetic with outward rounding: every
   number carries a range guaranteed to contain the true value. Unknowns are searched by branch and bound, integers
   are enumerated, and polynomial roots are counted and isolated exactly, with certificates.
3. **Guard.** Excluded points, domains, consistency of the data, sanity bounds and alternative readings are checked.
4. **Re-check.** Independent checkers recompute the answer. They can confirm, lower or refuse, never raise.
5. **Isolate.** Each question runs in its own process with hard time and memory limits.

### Independent checkers

| Checker | What it does |
|---|---|
| `quod/final_check.py` | Recomputes answers with code that shares nothing with the solver |
| `quod/setcheck.py` | Solves solution sets again with SymPy and compares them piece by piece |
| `quod/exactcore/check.py`, `checker_cpp/check.cpp` | Replay the certificate of every exact polynomial result in Python and, with `QUOD_CPPCHECK=1`, in C++ with GMP |
| `kernel/k1/` | K1, the independent checker for claim certificates. Its source is pinned by SHA-256 |

More detail: [Architecture](docs/ARCHITECTURE.md).

## Results

All numbers and methods are in [Benchmarks](docs/BENCHMARKS.md) and [Comparison](docs/COMPARISON.md). In the blind
tests the answer key's SHA-256 was published before any translation ran, and frozen scores are never changed.

| Test | Result |
|---|---|
| Soundness bench: 545 adversarial traps, strict scorer (1.4.0, GitHub, Windows, Linux and macOS) | **308 right, 237 refused, 0 wrong** |
| Blind translation pilots 1 to 4 (120 fresh questions, a new AI chat each time) | 111 right, 1 wrong (before the 1.4 guards), 8 refused. After the guards: 57 right, 0 wrong, 3 refused |
| Blind tests v3 to v6 and the break test (360 questions, original scorer) | 246 right, the rest refused, 0 wrong |
| Translator tests T1 and T2 (120 questions, an AI translating) | 115 right, 2 wrong, 3 refused |
| Hard answer-key check K2 (20 hidden mistakes) | AI alone 18; AI + SymPy **20**; AI + Quod **20**, with a level of proof for each verdict |

**What the results do not show:** Quod was not more accurate than an AI using SymPy, it was slower, and it refuses
some questions that have an answer. A right answer on the bench does not by itself validate a proof. Its aim is
certainty, not score.

## Limits

- **Known open edge cases.** A few wrong proof labels remain for unusual programs, for example a range of zero
  width written with trigonometry, such as `[1/2, cos(pi/3)]`. They are listed in [Known issues](docs/KNOWN_ISSUES.md)
  and scheduled for 1.4.1.
- **Some proof labels have been wrong in this beta.** Each one found is listed in
  [Known issues](docs/KNOWN_ISSUES.md) and the [soundness ledger](docs/SOUNDNESS_LEDGER.md), and fixed with a test
  that failed first.
- **Translation is the weak point.** Quod proves the answer to the program it is given. A program that does not say
  what the question asks gets a proved answer to the wrong question. The restatement, two independent translations
  and the guards reduce this risk; they do not remove it.
- **Scope.** School and olympiad-style mathematics: algebra, calculus, inequalities, counting, probability,
  polynomials, sums and limits. No proofs in words, no geometry figures, little university mathematics.
- **Some answerable questions are refused** (32 of 339 on the 1.1.0 trap run), for example claims over the whole
  real line and values that need extreme precision.
- **Large counts are slow.** Quod is written in Python, so a count over millions of cases can hit the time limit.
- **macOS:** the memory limit of question processes is a watchdog, so a fast allocation can briefly overshoot it.

## Documentation

| Document | Contents |
|---|---|
| [Known issues](docs/KNOWN_ISSUES.md) | What is wrong or limited right now |
| [Soundness ledger](docs/SOUNDNESS_LEDGER.md) | Every wrong answer ever found in the engine, and its fix |
| [Benchmarks](docs/BENCHMARKS.md) | Test sets, scoring rules and every score |
| [Architecture](docs/ARCHITECTURE.md) | How the engine is built |
| [Roadmap](docs/ROADMAP.md) | What comes next |
| [Changelog](CHANGELOG.md) | What changed in each version |

## Repository layout

```
quod/            the engine: parser, evaluator, solver, guards, final check, exact core
kernel/k1/       the independent K1 checker
run.py           the command line (`quod`)
mcp_server.py    the MCP server (`quod-mcp`)
tools/           restatement, translation agreement, vocabulary and certificate tools
examples/        programs to start from
docs/            language, examples, benchmarks, architecture, soundness ledger
tests/           the test suite
bench/           blind benchmarks: questions, hashed keys, frozen outputs and scores
```

## Testing

```bash
python -I -B tests/check.py full                                   # every suite and test question
python -I -B bench/soundness.py bench/soundness.flk replies.jsonl  # score 545 replies
```

Every change must keep the soundness bench at 0 wrong, and every fix comes with a test that failed first. GitHub
runs the full suite on Windows, Linux and macOS.

## Contributing and security

- How to contribute: [CONTRIBUTING.md](CONTRIBUTING.md)
- How to report a security problem: [SECURITY.md](SECURITY.md)
- A wrong answer labelled as proved is the most valuable report: please open an issue with the program.

## Licence

Quod is free software under the [GNU Affero General Public License v3.0](LICENSE). If you cannot use AGPL
software, a commercial licence is available: musahyder7@gmail.com.

## Author

**Musa Hyder**

Quod was developed with the help of AI coding assistants. Its benchmark questions were written by ChatGPT, and K1
was written separately from the engine as an independent check. Every claim above rests on the tests in this
repository, not on any assistant's word.
