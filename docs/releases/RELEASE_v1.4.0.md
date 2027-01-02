# Quod language v1.4.0, 2 January 2027

## Translation checking
Guards against the ways an AI was seen to translate a question into the wrong program (rounds T1-T3): reading
checks, name and root-policy warnings, and stricter restatements. In the blind pilots after the guards:
57 right, 0 wrong, 3 refused.

## Soundness fixes from nine independent review rounds
About 30 wrong answers with a proof label were found and fixed, nearly all also present in 1.3.0. Each has a test
that failed first, and each is in docs/SOUNDNESS_LEDGER.md (entries 51-66). Main groups:
- Cached helper calls and primed derivatives reused stale values (T4, T5).
- `true` became the number 1 when a sum or list was expanded; closed conditions are now decided exactly (T6).
- Bound shortcuts read redefined or local names; an integral's own variable was replaced by an outer value (T7).
- Built-in names: `true`, `false`, `e`, `pi` and `inf` are now reserved; a user-defined function always overrides
  a built-in of the same name (T8, T9).
- Range ends written as expressions (`ln(e)`, `sqrt(2)^2`) are now checked exactly or refused (T9).

## Language changes
- `true`, `false`, `e`, `pi` and `inf` cannot be used as names (ERROR).
- `all` and filters need truth values, as `any` already did; a sum, product or all over one item keeps its type check.

## Evidence
- Soundness bench: 308 right / 237 refused / 0 wrong on GitHub (Windows, Linux, macOS). Full suite passes.
- Kernel K1 unchanged (SHA-256 8fabd542).

## Known open issues
A zero-width range written with trigonometry, such as `[1/2, cos(pi/3)]`, can give a wrong BOUNDED max, min, sup
or option (final review P1-P6, also in 1.3.0). Fix planned for 1.4.1. See docs/KNOWN_ISSUES.md.
