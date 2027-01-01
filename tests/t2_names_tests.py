"""Both file extensions, published tool names, and environment compatibility."""
import importlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import mcp_server as mcp
import run
from quod import checkpoint, cppcheck

PAIRS = {"check_flk": "check_quod", "restate_flk": "restate_quod",
         "flk_language_help": "quod_language_help", "lint_flk": "lint_quod"}
PROGRAM = "question q\nnote reading: C5, endpoints included\nanswer count(n for n in 1..3)\nend\n"
EXAMPLE = ROOT / "examples/first.quod"


def cli(script, *args):
    return subprocess.check_output([sys.executable, "-I", "-B", str(ROOT / script), *args], encoding="utf8")


class Names(unittest.TestCase):
    def test_example(self):
        self.assertTrue(EXAMPLE.is_file())
        self.assertEqual(json.loads(cli("run.py", EXAMPLE, "3"))["status"], "ANSWERED")
        ci = (ROOT / ".github/workflows/tests.yml").read_text(encoding="utf8")
        self.assertIn("examples/first.quod", ci)
        self.assertNotIn("examples/first.flk", ci)

    def test_extensions(self):
        with tempfile.TemporaryDirectory() as folder:
            files = [Path(folder) / name for name in ("old.flk", "new.quod")]
            for f in files:
                f.write_text(PROGRAM, encoding="utf8")
                row = json.loads(cli("run.py", f))
                self.assertEqual((row["answer"], row["level"]), ("3", "EXHAUSTIVE"))
                self.assertTrue(row.get("k1_mark"))
            view = cli("tools/agree.py", *files, "q")
            self.assertIn("accepted 1 / 1", view)
            for f in files:
                self.assertIn(f.name + ":3", view)

    def test_discovery(self):
        tools = {t["name"]: t for t in mcp.handle("tools/list", {})["tools"]}
        for old, new in PAIRS.items():
            with self.subTest(tool=old):
                self.assertTrue(tools[old]["description"].startswith(f"Deprecated alias of {new}."))
                self.assertEqual(tools[old]["inputSchema"], tools[new]["inputSchema"])
                self.assertFalse(tools[new]["description"].startswith("Deprecated"))
        self.assertIn(".quod", mcp.handle("initialize", {})["instructions"])

    def test_calls(self):
        for old, new in PAIRS.items():
            with self.subTest(tool=new):
                args = {} if old == "flk_language_help" else {"program": PROGRAM}
                before = mcp.handle("tools/call", {"name": old, "arguments": args})
                self.assertFalse(before["isError"])
                self.assertIn(new, mcp.TOOLS)
                self.assertIs(getattr(mcp, old), getattr(mcp, new))
                current = mcp.handle("tools/call", {"name": new, "arguments": args})
                self.assertEqual(before, current)
                text = current["content"][0]["text"]
                if args:
                    self.assertIn("contested convention (C5)", text)
                else:
                    self.assertIn(".quod", text)
                    self.assertLess(len(text), 12000)

    def test_docs(self):
        for name in ("README.md", "docs/LANGUAGE.md", "quod/LANGUAGE.md", "docs/TRANSLATOR_BRIEF.md"):
            with self.subTest(file=name):
                text = (ROOT / name).read_text(encoding="utf8")
                self.assertTrue(".quod" in text and "FILE.flk" not in text)
                for tool in PAIRS.values():
                    self.assertTrue(tool in text, tool)
        self.assertIn("FILE.quod", cli("run.py", "--help"))

    def test_cpp_mode(self):
        for old, new, enabled, required in [(None, "1", True, False), ("1", None, True, False),
                                           ("1", "0", False, False), ("0", "1", True, False),
                                           ("required", "0", True, True), ("0", "required", True, True)]:
            env = {k: v for k, v in (("FLK_CPPCHECK", old), ("QUOD_CPPCHECK", new)) if v is not None}
            with self.subTest(env=env), patch.dict(os.environ, env, clear=True):
                self.assertEqual((cppcheck.enabled(), cppcheck.required()), (enabled, required))

    def test_checkpoint(self):
        self.addCleanup(importlib.reload, checkpoint)
        for prefixes in [("FLK",), ("QUOD",), ("FLK", "QUOD")]:
            env = {}
            for p in prefixes:
                env.update({p + "_CHECKPOINT": p, p + "_RESUME": "1" if p == "FLK" else "",
                            p + "_CKPT_INTERVAL": "3" if p == "FLK" else "5"})
            with self.subTest(names=prefixes), patch.dict(os.environ, env, clear=True):
                importlib.reload(checkpoint)
                with patch.object(checkpoint, "Store") as store:
                    checkpoint.begin("q")
                    last = prefixes[-1]
                    store.assert_called_once_with(last, "q", last == "FLK")
                    self.assertEqual(checkpoint.INTERVAL, 3 if last == "FLK" else 5)

    def test_cli_checkpoint_requires_flag(self):
        names = [p + k for p in ("QUOD_", "FLK_") for k in ("CHECKPOINT", "RESUME")]
        with patch.dict(os.environ, dict.fromkeys(names, "1")), patch("quod.isolate.run_file", return_value=[]):
            self.assertEqual(run.main([str(ROOT / "tests/smoke.flk"), "s1"]), 0)
            self.assertFalse(set(names).intersection(os.environ))


if __name__ == "__main__":
    unittest.main(verbosity=2)
