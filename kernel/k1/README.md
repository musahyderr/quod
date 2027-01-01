# K1: an independent checker

`kernel.py` replays claim certificates that Quod writes (`quod/k1export.py`, `tools/certify_claim.py`). It was
written separately from the engine, from its own contract (`CONTRACT.md`), and shares no code with Quod: a fault
in Quod's solver does not carry over into K1. ChatGPT assisted in writing it.

- `CONTRACT.md`: the certificate format and what K1 accepts.
- `LIMITS.md`: what K1 checks, and what it does not.
- Tests: `python -I -B tests/k1_tests.py` checks the shipped hash and any K1_KERNEL override before replay.
  A kernel change requires external review before changing the pin in quod/k1status.py and this document.
  Keep the prior fixtures and require the specified verdict for damaged copies as well as originals.

Use `python -I -B tools/k1_coverage.py questions.flk results.jsonl` on a complete trusted run.py archive.
The denominator is direct EXACT, EXHAUSTIVE or BOUNDED answers, excluding defects, elimination,
typed answers flagged as such and integer promises. An exported certificate alone earns no credit.
The report counts recorded marks separately from final_check confirmations. It is not fresh verification.

The kernel is frozen at SHA-256 `8fabd542f8d77b07096ccf9c57a416d91d15f38c27079d145cc446c6685ab723`.

## Optional replay

“checked by K1 — only the maths of the code as written” means K1 accepted the certificate for the .flk program.
K1 does not check whether the program captures the intended meaning of the English question.
The mark includes each explicit `reading:` note verbatim, in source order, without interpreting it.

The displayed label retains the evidence level. The raw confirmed and final fields still describe
final_check only. The trust summary accounts for either successful check. The trusted adapter re-reads the parsed
source statements and derives a query and expected terminal result. For claims
it binds the quantifier, closed rational box, polynomial comparison and all
givens. An unsupported assumption, transformed answer or separate subclaim
cannot earn the mark.

The runner executes an exact copy of the pinned bytes in a fresh isolated Python
process (5 s replay timeout, 256 MiB requested through Quod's Job). Only a clean
ACCEPT earns a mark. OPEN, REJECT, missing K1 and timeout leave the engine's
answer and level intact. A new receipt includes the mark followed by ` | sha256 ` and the digest.
The digest binds the displayed text and the source. Older digest-only receipts remain valid with their original
mark. Replay with the source to include reading notes omitted from an old row. Receipts detect stale data
and cannot authenticate an untrusted archive.

A waiting MCP process prepares one unused checker and a fresh engine in
advance. The checker loads the pinned code after its Job is assigned. It
receives exactly one query and proof over stdin and exits. The caller checks
the current file hash at use and waits for the verdict and exit status before
attaching a mark. There is no answer cache or deferred confirmation. Later
questions in the same call use fresh checkers on demand.

## Existing rule exports

The automatic path also handles direct scalar arithmetic, a single quadratic
field, floor, and short interval expressions with pi or supported rational
arguments to sin, cos, exp, ln and atan. Arb proposes dyadic endpoints only.
K1 independently bounds the functions using exact rational series. Decimal
centres and radii are read as rationals. No tolerance is added to an error bar.

For direct polynomial questions, the adapter binds distinct root counts
(closed endpoints, strict Cauchy bound for infinity), the whole ordered
real-root list, and restricted unit-circle, Mahler and cyclotomic results.
K1 checks Sturm counts and isolation. For each exact root, the adapter
additionally requires exact substitution before asking K1 for uniqueness
in a small open neighbourhood. A reciprocal polynomial's exterior count
also determines its interior count by inversion. K1 must establish the
reciprocal trace hypotheses. Repeated trace roots can therefore stay OPEN.

The trusted adapter includes these translations and output checks. Inspect
quod/k1bind.py, k1scalar.py and k1roots.py separately from the untrusted
quod/k1values.py producer. Its certificate(query, result, evidence=...) also
exports standalone factor, resultant, IVT, monotonicity, CRT, modular count,
set and parameter judgements in CONTRACT.md format. They have no automatic
mark without a whole-question binding. Explicit charts need caller-supplied
evidence. Mixed fields, unsupported domains, answer options and
integer promises get no mark.

## Finite enumeration

The finite rule re-enumerates the approved question in the standalone checker.
See CONTRACT.md for the exact semantics and LIMITS.md for caps. A finite
certificate is a request to recompute, never a record of cases to trust.
A kernel change needs independent review before updating the SHA-256 pin.
