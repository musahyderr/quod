"""The installed MCP excerpt and both translator references must agree."""
from pathlib import Path
import re
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import mcp_server
from quod import program


class Guidance(unittest.TestCase):
    def test_mcp_reference(self):
        text = mcp_server.flk_language_help()
        self.assertLess(len(text), 12000)
        for phrase in ("answer e", "hint x", "integral(e, t, a, b)", "limit(e, x, a", "### Alternative readings"):
            self.assertTrue(phrase in text, phrase)

    def test_mirrors(self):
        references = {f: (ROOT / f).read_text(encoding="utf8") for f in (
            "docs/CONVENTIONS.md", "docs/TRANSLATOR_BRIEF.md", "docs/LANGUAGE.md", "quod/LANGUAGE.md")}
        references["MCP"] = mcp_server.flk_language_help()
        for name, text in references.items():
            with self.subTest(name=name):
                for line in ("all complex roots with multiplicity", "distinct solutions",
                             "`countroots` and `countroots_mult` count real roots only",
                             "powersums(p(x), x, 1)[0]", "sum(unitcircle(p(x), x))",
                             "(-1)^d*a[0]/a[d]"):
                    self.assertTrue(line in text, f"{name} lacks {line}")
        self.assertEqual(references["docs/LANGUAGE.md"], references["quod/LANGUAGE.md"])

    def test_pending(self):
        audit = (ROOT / "docs/CONVENTIONS_AUDIT.md")
        self.assertTrue(audit.exists())
        text = audit.read_text(encoding="utf8")
        self.assertIn("reviewed, pending", text)
        self.assertEqual(re.findall(r"^\| C(\d+) ", text, re.M), list(map(str, range(1, 43))))

    def test_example(self):
        for p, d, expected in [("x^2+2x+5", 2, "[-2, 2, 5]"), ("(x-2)^3", 3, "[6, 3, 8]")]:
            shared, (q,) = program.parse_program(f"""question demo
p(x) := {p}
d := {d}
a := coeffs(p(x), x, d)
answer [powersums(p(x), x, 1)[0], sum(unitcircle(p(x), x)), (-1)^d*a[0]/a[d]]
end""")
            row = program.run_question(q, shared)
            self.assertEqual(row["answer"], expected, row)
            self.assertEqual(row["level"], "EXACT")


if __name__ == "__main__":
    unittest.main(verbosity=2)
