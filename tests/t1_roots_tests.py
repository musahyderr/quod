"""Root domain policy at evaluation, reading reconciliation and public outputs."""
import json
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import mcp_server as mcp
from quod import program, reader

FILE = ROOT / "tests/review/t1_roots.flk"
WARNING = "Real roots only. This polynomial also has non-real roots."
NOTE = "reading: real roots only"
WHY = "This polynomial has non-real roots. State which roots are meant. For real roots only, add note reading: real roots only."


def run(text):
    shared, questions = program.parse_program(text)
    return {q.qid: program.run_question(q, shared) for q in questions}


def cli(*args):
    return subprocess.check_output([sys.executable, "-I", "-B", str(ROOT / "run.py"), *args],
                                   encoding="utf8")


def projections(text, key):
    yield "check", json.loads(mcp.check_flk(text))["questions"][0]
    yield "verify", json.loads(mcp.verify_answer(text, key))
    yield "key", json.loads(mcp.check_answer_key(text, {"q": key}))["rows"][0]
    sides = json.loads(mcp.cross_check_translations(text, text))
    yield "side A", sides["a"]
    yield "side B", sides["b"]


class RootPolicy(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = run(FILE.read_text(encoding="utf8"))

    def test_refuse(self):
        for name in "empty product none alias loop helper equivalent direct unrelated original".split():
            with self.subTest(name=name):
                r = self.rows[name]
                self.assertEqual((r["status"], r["answer"], r.get("detail")), ("INCONCLUSIVE", None, WHY))
                self.assertFalse(r.get("refuted") or r.get("k1_mark"))

    def test_readings(self):
        for name in ("choices", "local"):
            with self.subTest(name=name):
                row = self.rows[name]
                self.assertEqual(row["status"], "INCONCLUSIVE")
                self.assertTrue(any(r.get("detail") == WHY and not r.get("refuted") for r in row["readings"]))

    def test_controls(self):
        for name, expected in dict(two="5", double="1", unused="7", raw="[]", complex="-2",
                                   subset="0", zero="1", stated="0", sharedanswer="0").items():
            with self.subTest(name=name):
                r = self.rows[name]
                self.assertEqual(r["answer"], expected, r)
                self.assertNotIn(WARNING, r.get("warnings", []))
                self.assertEqual("\n".join(reader.lines(r)).count(NOTE), int(name in ("raw", "stated", "sharedanswer")))

    def test_warning(self):
        for name, expected in dict(caveat="0", multiple="2", agree="0").items():
            with self.subTest(name=name):
                r = self.rows[name]
                self.assertEqual((r["status"], r["answer"], r["level"]), ("ANSWERED", expected, "EXACT"))
                self.assertEqual(r.get("warnings", []).count(WARNING), 1)
                self.assertEqual("\n".join(reader.lines(r)).count(WARNING), 1)

    def test_provenance(self):
        for expr in ["sum(list(t for t in realroots(x^2+1,x)))",
                     "len(sort(realroots(x^2+1,x)))",
                     "f(realroots(x-1,x)) + f(realroots((x-1)*(x^2+1),x))"]:
            with self.subTest(expr=expr):
                r = run("question q\nf(u) := len(u)\nanswer " + expr + "\nend")["q"]
                self.assertEqual(r.get("detail"), WHY)

    def test_nonpolynomial_equation(self):
        # k52 has slopes 1 and 3, and no derivative at the corner.
        r = run("""question k52
f(x) := abs(x - 1) + 2x
var a in R
given f'(a) = 2
find n = count a
answer n
end""")["k52"]
        self.assertEqual((r["status"], r["answer"], r["level"]), ("ANSWERED", "0", "TESTED"))

    def test_dedicated_note(self):
        r = run("question q\nnote reading: real roots only\nanswer countroots(x^2+1,x)\nend")["q"]
        self.assertEqual(r["answer"], "0")
        self.assertNotIn(WARNING, r.get("warnings", ()))
        self.assertEqual("\n".join(reader.lines(r)).count(NOTE), 1)

    def test_cli(self):
        for opts, q, msg in [([], "caveat", WARNING), (["--read"], "multiple", WARNING),
                             ([], "stated", NOTE), (["--read"], "stated", NOTE)]:
            with self.subTest(opts=opts, q=q):
                self.assertEqual(cli(*opts, str(FILE), q).count(msg), 1)

    def test_mcp(self):
        source = "question q\nanswer countroots(x^4+1,x)\nend\n"
        for name, obj in projections(source, "0"):
            with self.subTest(name=name):
                self.assertEqual(obj.get("warnings", []).count(WARNING), 1)
        for fn in (mcp.lint_flk, mcp.restate_flk):
            with self.subTest(fn=fn.__name__):
                self.assertIn(WARNING, fn(source))
                self.assertNotIn(WARNING, fn(source.replace("x^4+1", "(x-1)^2")))

    def test_note_mcp(self):
        source = "question q\nnote reading: real roots only\nanswer sum(realroots(x^2+1,x))\nend\n"
        for name, obj in projections(source, "0"):
            with self.subTest(name=name):
                self.assertEqual(json.dumps(obj).count(NOTE), 1)

    def test_docs(self):
        for text in [mcp.flk_language_help(), *((ROOT / "docs" / f).read_text(encoding="utf8")
                                               for f in ["CONVENTIONS.md", "TRANSLATOR_BRIEF.md", "LANGUAGE.md"])]:
            self.assertTrue("note reading: real roots only" in text and WARNING in text)


if __name__ == "__main__":
    unittest.main(verbosity=2)
