"""Check what actually happens before the first request, independent of CPU speed."""
from pathlib import Path
import sys
from unittest.mock import patch

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
import mcp_warm
from quod import k1runner, k1status, program

bad = []


def check(name, ok):
    print("ok" if ok else "FAIL", name)
    if not ok:
        bad.append(name)


src = root / "tests/review/k1_preload.flk"
shared, qs = program.parse_program(src.read_text(encoding="utf8"), src.name)
cleanup = mcp_warm.prepare()
try:
    check("worker has parsed the library", program._stdlib_cache is not None)
    check("scalar modules loaded", all("quod."+n in sys.modules for n in ("k1scalar", "k1roots")))
    with patch.object(k1runner.subprocess, "Popen", side_effect=AssertionError("cold start")):
        row = program.run_question(qs[0], shared)
    check("bound first mark", row.get("answer") == "6508/3465" and k1status.marked(row))
    check("no checker reused", k1runner._spare is None)
finally:
    cleanup()
cleanup = mcp_warm.prepare()
try:
    with patch.object(k1status, "SHA256", "0"*64):
        row = program.run_question(qs[1], shared)
    check("stale pin", row.get("answer") == "1/3" and not k1status.marked(row))
finally:
    cleanup()
sys.exit(int(bool(bad)))
