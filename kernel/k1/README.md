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

The kernel is frozen at SHA-256 `248271e59409d7e2f7198bdd0cfd9764ef871c62f76d4670865d930bf257b118`.

## Optional replay

A direct answer can carry a separate “checked by K1” mark. This is independent of
the existing label and final_check result. The trusted adapter re-reads the parsed
source statements and derives a query and expected terminal result. For claims
it binds the quantifier, closed rational box, polynomial comparison and all
givens. An unsupported assumption, transformed answer or separate subclaim
cannot earn the mark. This checks the formal question, not its translation from prose.

The runner executes an exact copy of the pinned bytes in a fresh isolated Python
process (5 s replay timeout, 256 MiB requested through Quod's Job). Only a clean
ACCEPT earns a mark. OPEN, REJECT, missing K1 and timeout leave the engine's
answer and level intact. Archived receipts detect stale data, not forgery.
