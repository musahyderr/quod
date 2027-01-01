# Security review (basic), before release

Scope: `quod/parse.py`, `quod/program.py`, `quod/isolate.py`, `quod/pool.py`, `run.py`, `mcp_server.py`, `mcp_claim.py`,
`mcp_warm.py`, `tools/certify_claim.py`, `tools/certify_replay.py`. Tests: `python -I -B tests/security_tests.py`.
This is a code reading and a small set of hostile inputs, not an audit of the engine.

## Findings

| # | Issue | Severity | Status | Test (in `security_tests.py`) |
|---|-------|----------|--------|------|
| 3 | `replay.py` hung and used memory on nested powers in a crafted certificate | Medium | fixed: size limits, REJECTED | "replay rejects quickly" (4) |
| 4 | Definitions that use each other twice took 2^n steps in `run.py` before any worker started (held the server up to 600 s) | Medium | fixed | "names that double" |
| 5 | The 30-question limit of the server was passed by with `\r`, form feed or U+2028 as line breaks | Low | fixed | "limit on questions holds" |
| 6 | `certify_claim`: a variable or range name, or a string, was written into the Quod program as it stood | Low (the replay proves the claim itself) | fixed | "cannot write program lines" (2) |
| 7 | `run.py` parses, lints and restates in its own process, and `mcp_server.py` parses in the server, outside the per-question worker. Only the call's 600 s and the job's memory limit hold them | Medium for hosting | open. Fix: do lint, restate and `typed_questions` in the worker | |
| 8 | No limit for one client: one call can take 600 s, requests are served one at a time, up to `QUOD_POOL` + workers of 1 GB each | Medium for hosting | open. Fix: per-client rate and time budget, and a job-wide memory limit (`JOB_OBJECT_LIMIT_JOB_MEMORY`) | |
| 9 | The worker is a limit on time and memory, not a sandbox: it has the user's rights (files, network, processes). A fault in the engine that runs code would have all of them | Medium for hosting | open. Fix: run a hosted server as a user with no rights, or in a container without network | |
| 10 | Isolation and limits were Windows only (job objects, `ctypes.windll`) | Medium for hosting | fixed: `quod/sandbox.py` (Linux: data segment limit and process group; macOS: process group, no memory limit) | isolation suite |
| 11 | `replay.py` can still be slow within the limits (Sturm chain of a degree near 2000; 200,000 cases of 20,000-bit numbers) | Low | open. Fix: lower the limits or give the replay a clock | |
| 12 | With `QUOD_CPPCHECK=1`, processes start in WSL, outside the job's memory limit | Low | open. Fix: start the C++ checker inside the same limits | |

## Found sound

- A program is read by Quod's own parser; nothing of it reaches Python `eval`, `exec` or `import`. Calls by name go only to
  methods named `b_...` or a fixed list `sp_...`; `strategy.py` (not reachable over MCP) takes names from `math` only.
- No statement of the language reads or writes a file.
- `question_ids` and answer-key names cannot begin with `-` and are never used as paths. The server writes only into its own
  temporary folder. `certify_claim` writes only where its command line says and never over an existing folder.
- Towers of powers, huge factorials and enumerations, deep nesting, recursion and huge literals end within the limits.
- Malformed, oversized and unexpected messages get an error reply; the server goes on and prints no local path.
- `certificate.json` is read as data; `replay.py` writes nothing and runs nothing from it.
