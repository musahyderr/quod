"""Warnings depend on explicit citations, without changing the proof."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import mcp_server as mcp
from quod import program
from quod.final_check import label

PILOT = "note reading: C1, the natural numbers start at 1 and exclude 0."


def message(code):
    return (f"This reading uses a contested convention ({code}). "
            "If the question does not settle it, write reading A: and reading B:.")


def source(notes):
    return f"question demo\n{notes}\nanswer count(n for n in 1..9)\nend\n"


def row(notes):
    shared, (q,) = program.parse_program(source(notes))
    return program.run_question(q, shared)


class SingleReading(unittest.TestCase):
    def test_pilot(self):
        r = row(PILOT)
        self.assertEqual((r["answer"], r["level"], r["conventions"]), ("9", "EXHAUSTIVE", ["C1"]))
        self.assertFalse(r.get("k1_mark"))
        self.assertEqual(r.get("warnings"), [message("C1")])

    def test_codes(self):
        for code in ("C5", "C17", "C29", "C32", "C42"):
            with self.subTest(code=code):
                r = row("note reading: " + code + ".")
                self.assertEqual(r["answer"], "9")
                self.assertEqual(r.get("warnings"), [message(code)])

    def test_word_boundaries(self):
        for code, prefix in (("C17", "C1"), ("C42", "C4")):
            with self.subTest(code=code):
                warnings = row(f"note reading: ({code})").get("warnings", [])
                self.assertNotIn(message(prefix), warnings)
                self.assertEqual(warnings, [message(code)])

    def test_c5_caveat_only(self):
        r = row("note reading: C5, endpoints included")
        self.assertNotIn("conventions", r)
        self.assertTrue(r.get("k1_mark"))
        self.assertEqual(label(r), "EXHAUSTIVE (" + r["k1_mark"] + ")")
        self.assertIn("reading: C5, endpoints included", r["k1_mark"])
        self.assertEqual(r.get("warnings"), [message("C5")])

    def test_no_new_warning(self):
        for line in ("note reading: C7", "note reading: C10", "note reading: natural numbers start at 1",
                     "note C1", "note text reading: C1", "note reading: c1 XC1 C17x C42_ C50 C01",
                     "note reading: ordinary text # C5", PILOT + "\nreading A: note C1\nreading B: note C5"):
            with self.subTest(line=line):
                r = row(line)
                self.assertEqual(r["status"], "ANSWERED")
                self.assertNotIn("warnings", r)

    def test_order_and_existing_advice(self):
        r = row('note reading: C42, "not both"\nnote reading: C17, C5, C7, C17, C42')
        self.assertEqual(r.get("warnings"), [message(c) for c in ("C42", "C17", "C5")])
        r = row("note reading: C17, another convention exists\nnote this is ambiguous")
        self.assertEqual(len(r["warnings"]), 2)
        self.assertIn(message("C17"), r["warnings"])
        self.assertIn("note mentions another reading", r["warnings"][1])

    def test_cli(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "pilot.quod"
            path.write_text(source(PILOT), encoding="utf8")
            for mode in ([], ["--read"], ["--lint"]):
                with self.subTest(mode=mode):
                    proc = subprocess.run([sys.executable, "-I", "-B", str(ROOT / "run.py"), *mode, str(path)],
                                          capture_output=True, encoding="utf8", check=True)
                    text = proc.stderr if mode == ["--lint"] else proc.stdout
                    self.assertEqual(text.count(message("C1")), 1)
                    if not mode:
                        self.assertEqual(json.loads(text)["warnings"], [message("C1")])

    def test_mcp(self):
        src = source(PILOT)
        sides = json.loads(mcp.cross_check_translations(src, src))
        for key, result in (("check", json.loads(mcp.check_flk(src))["questions"][0]),
                            ("verify", json.loads(mcp.verify_answer(src, "9"))),
                            ("key", json.loads(mcp.check_answer_key(src, {"demo": "9"}))["rows"][0]),
                            ("a", sides["a"]), ("b", sides["b"])):
            with self.subTest(key=key):
                self.assertEqual(result.get("warnings"), [message("C1")])
        for fn in (mcp.restate_flk, mcp.lint_flk):
            with self.subTest(tool=fn.__name__):
                self.assertEqual(fn(src).count(message("C1")), 1)

    def test_guidance(self):
        for text in (mcp.flk_language_help(), *((ROOT / f).read_text(encoding="utf8") for f in
                     ("docs/LANGUAGE.md", "quod/LANGUAGE.md", "docs/TRANSLATOR_BRIEF.md"))):
            self.assertTrue("C1, C5, C17, C29, C32, C42" in text)


if __name__ == "__main__":
    unittest.main(verbosity=2)
