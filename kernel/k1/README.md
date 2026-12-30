# K1: an independent checker

`kernel.py` replays claim certificates that Quod writes (`quod/k1export.py`, `tools/certify_claim.py`). It was
written separately from the engine, from its own contract (`CONTRACT.md`), and shares no code with Quod: a fault
in Quod's solver does not carry over into K1. ChatGPT assisted in writing it.

- `CONTRACT.md`: the certificate format and what K1 accepts.
- `LIMITS.md`: what K1 checks, and what it does not.
- Tests: `python -I -B tests/k1_tests.py` replays every certificate, then damaged copies that K1 must reject.

The kernel is frozen at SHA-256 `248271e59409d7e2f7198bdd0cfd9764ef871c62f76d4670865d930bf257b118`.
