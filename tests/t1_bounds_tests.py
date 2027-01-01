"""Proof obligations for all integers and visibility of unchecked ranges."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'tests')]
from quod import k1status, program, reader
from t1_roots_tests import run, projections, cli, mcp

FILE = ROOT / 'tests/review/t1_bounds.flk'
HAND = "Search range chosen by hand and not checked."
SCOPE = "The search covers only the stated integer range."
WHY = "Could not prove that the givens exclude every integer outside {} for n."


def example(window, g="n^2 <= 200", given=None):
    return (f"question q\nbound n in {window} because not ({g})\n"
            f"given {given or g}\nfind m = max n\nanswer m\nend\n")


class Windows(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = run(FILE.read_text(encoding="utf8"))

    def test_max(self):
        checked = self.rows["checked"]
        plain = run(example("-200..200").replace("bound n in -200..200 because not (n^2 <= 200)",
                                                 "var n in -200..200"))["q"]
        self.assertEqual((checked["status"], checked["answer"], checked["level"]),
                         ("ANSWERED", "14.0", plain["level"]))
        self.assertEqual(checked["answer"], plain["answer"])
        self.assertEqual(checked["confirmed"], "engine-only")
        self.assertFalse(checked.get("warnings") or checked.get("k1") or checked.get("k1_mark"))
        self.assertEqual(self.rows["ambiguous"]["status"], "INCONCLUSIVE")

    def test_refuse(self):
        for name, window in [("short", "-10..10"), ("disjunction", "-14..14")]:
            with self.subTest(case=name):
                r = self.rows[name]
                self.assertEqual((r["status"], r["answer"], r.get("detail")),
                                 ("INCONCLUSIVE", None, WHY.format(window)))
                self.assertFalse(r.get("refuted"))

    def test_positive(self):
        for w, g, given, answer in [
            ("-14..14", "n^2 <= 200", "(n^2<=200) and n>=0", 14),
            ("-14..14", "225 > n^2", None, 14),
            ("-2..2", "4 >= n^2", None, 2),
            ("0..0", "n^2 < 1", None, 0),
            ("3..7", "(n-5)^2/2 <= 2", None, 7),
            ("-5..-3", "(n+4)^2 <= 1", None, -3),
            ("-2..2", "n^2 <= 9-1/10^30", None, 2),
        ]:
            with self.subTest(window=w, reason=g):
                row = run(example(w, g, given))["q"]
                self.assertEqual(row["answer"], f"{answer}.0", row)
                self.assertFalse(row.get("k1_mark"))

    def test_bad_reasons(self):
        for w, g, given in [
            ("-13..14", "n^2 <= 200", None), ("-14..13", "n^2 <= 200", None),
            ("-14..14", "n^2 <= 225", None), ("-2..2", "n^2 <= 9+1/10^30", None),
            ("-10..10", "n^2 <= 100", "n^2 <= 200"),
            ("-10..10", "n^2 <= 100", "n^2 <= 100 or n = 14"),
            ("-10..10", "n^2 <= 100", "(n^2 <= 100 or n=13) and n>0"),
            ("-10..10", "n^2 <= 100", "n^2 <= 200 and (n=13 or n^2<=100)"),
            ("-10..10", "n^2 <= 100", "n<=200"), ("-20..20", "1/n < 1", None),
            ("-20..20", "sin(n) <= 1", None), ("-10..10", "false", "n^2<=200"),
            ("-20..20", "n^2 <= 200", "n^2+0 <= 200"),
        ]:
            with self.subTest(window=w, reason=g, given=given):
                r = run(example(w, g, given))["q"]
                self.assertEqual((r["status"], r["answer"], r.get("detail")),
                                 ("INCONCLUSIVE", None, WHY.format(w)))

    def test_malformed(self):
        for w in ("2..1", "0.1..2", "-inf..inf", "a..2", "0..3\nvar n in 1..4"):
            with self.subTest(w=w):
                self.assertEqual(run(example(w))["q"]["status"], "PROGRAM_ERROR")
        dup = example("-14..14").replace("given ", "var n in -200..200\ngiven ")
        self.assertEqual(run(dup)["q"]["status"], "PROGRAM_ERROR")

    def test_no_k1(self):
        for goal in ("find c = count n\nanswer c", "find t = forall n^2 <= 200\nanswer t"):
            src = example("-14..14").replace("find m = max n\nanswer m", goal)
            shared, (q,) = program.parse_program(src)
            r = program.run_question(q, shared)
            self.assertEqual(r["status"], "ANSWERED", r)
            self.assertFalse(k1status.source_ok(q, shared))
            self.assertFalse(r.get("k1") or r.get("k1_mark") or r.get("k1_receipt"))

    def test_hand(self):
        hand = self.rows["hand"]
        bare = self.rows["declared"]
        self.assertEqual((hand["answer"], hand["level"]), ("10.0", bare["level"]))
        self.assertEqual(hand["answer"], bare["answer"])
        self.assertFalse(bare.get("warnings"))
        for note, text in [("range chosen by hand: n", HAND), ("range restated by hand: n", HAND),
                           ("restated by hand: estimated", SCOPE)]:
            src = f"question q\nnote {note}\nvar n in 0..4\nfind m = max n\nanswer m\nend\n"
            with self.subTest(note=note):
                row = run(src)["q"]
                warning = "\n".join(row.get("warnings", []))
                self.assertIn(text, warning)
                self.assertIn("n in 0..4", warning)
                self.assertIn(text, "\n".join(reader.lines(row)))
                self.assertIn(text, mcp.lint_flk(src))
                self.assertIn(text, mcp.restate_flk(src))

    def test_no_spurious_range_warning(self):
        for s in ["note range chosen by hand: k\nvar n in 0..4\nfind m = max n\nanswer m",
                  "note restated by hand: formula\nvar n in [0,4]\nfind m = max n\nanswer m",
                  "note restated by hand: formula\nanswer sum(n for n in 0..4)",
                  "note reading: range chosen by hand: n\nvar n in 0..4\nfind m = max n\nanswer m"]:
            self.assertFalse(run("question q\n"+s+"\nend")["q"].get("warnings"))
        row = run(example("-14..14").replace("given ", "note range chosen by hand: n\ngiven "))["q"]
        self.assertEqual(row["answer"], "14.0")
        self.assertFalse(row.get("warnings"))

    def test_mcp(self):
        src = "question q\nnote range chosen by hand: n\nvar n in -10..10\ngiven n^2<=200\nfind m = max n\nanswer m\nend\n"
        for name, result in projections(src, "10"):
            with self.subTest(name=name):
                self.assertIn(HAND, " ".join(result.get("warnings", [])))
        self.assertIn("all integers", mcp.restate_flk(example("-200..200")))

    def test_cli(self):
        self.assertIn(HAND, cli("--read", str(FILE), "hand"))
        for mode in ("--plan", "--strategies"):
            row = json.loads(cli(mode, str(FILE), "short"))
            self.assertEqual(row["status"], "INCONCLUSIVE")
        with tempfile.TemporaryDirectory() as tmp:
            text = Path(tmp) / "questions.md"
            src = Path(tmp) / "test.flk"
            src.write_text(example("-14..14").replace("question q", "question 1"), encoding="utf8")
            text.write_text("## Question 1\nLargest integer n with n^2 <= 200\n", encoding="utf8")
            cmd = [sys.executable, "-I", "-B", str(ROOT / "run.py"), "--lint", "--text", str(text), str(src)]
            result = subprocess.run(cmd, capture_output=True, text=True)
            self.assertEqual((result.returncode, result.stderr), (0, ""))
            text.write_text("## Question 1\nLargest integer n with n^2 <= 150\n", encoding="utf8")
            result = subprocess.run(cmd, capture_output=True, text=True)
            self.assertIn("NOT IN THE QUESTION question 1: 200", result.stderr)
            self.assertNotIn("14", result.stderr)

    def test_docs(self):
        self.assertEqual((ROOT / 'docs/LANGUAGE.md').read_bytes(), (ROOT / 'quod/LANGUAGE.md').read_bytes())
        for text in [mcp.flk_language_help(), *((ROOT / "docs" / f).read_text(encoding="utf8")
                                               for f in ["CONVENTIONS.md", "TRANSLATOR_BRIEF.md", "LANGUAGE.md"])]:
            for phrase in ["bound n in -200..200 because not (n^2 <= 200)", "note range chosen by hand: n",
                           "note range restated by hand: n", HAND, SCOPE]:
                self.assertTrue(phrase in text, phrase)


if __name__ == "__main__":
    unittest.main(verbosity=2)
