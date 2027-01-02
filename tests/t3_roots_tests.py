"""Guard the evaluated polynomial before lists or equation results are rebuilt."""
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from quod import program, reader
from quod.exactcore import adapter

SOURCE = (ROOT / "tests/review/t3_roots.quod").read_text(encoding="utf8")
WHY = ("This polynomial has non-real roots. State which roots are meant. "
       "For real roots only, add note reading: real roots only.")
NOTE = "reading: real roots only"
WARNING = "Real roots only. This polynomial also has non-real roots."


def run(source):
    shared, questions = program.parse_program(source)
    return {q.qid: program.run_question(q, shared) for q in questions}


class ProducedRoots(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = run(SOURCE)

    def refused(self, row):
        self.assertEqual((row["status"], row["answer"], row.get("detail")), ("INCONCLUSIVE", None, WHY))
        self.assertFalse(row.get("refuted") or row.get("k1_mark"))

    def test_five_reports(self):
        for name in ("roots", "unit", "perm", "plus", "helper"):
            with self.subTest(name=name):
                self.refused(self.rows[name])

    def test_no_consumer_needed(self):
        for name in ("bare", "rawsolutions", "mapped", "discard"):
            with self.subTest(name=name):
                self.refused(self.rows[name])

    def test_explicit_reading(self):
        for block in SOURCE.strip().split("\n\n")[:6]:
            name = block.split()[1]
            with self.subTest(name=name):
                row = run(block.replace("\n", "\nnote " + NOTE + "\n", 1))[name]
                expected = dict(roots="0", unit="1", perm="1", plus="0", helper="0", bare="[]")
                self.assertEqual((row["status"], row["answer"]), ("ANSWERED", expected[name]))
                self.assertEqual("\n".join(reader.lines(row)).count(NOTE), 1)

    def test_controls(self):
        for name, value in dict(allreal="5", repeated="1", stated="0", dedicated="0", skipped="7",
                                largest="1", finite="0", onesided="0", untouched="7").items():
            with self.subTest(name=name):
                row = self.rows[name]
                self.assertEqual((row["status"], row["answer"]), ("ANSWERED", value))
                self.assertEqual(row.get("warnings", []), [WARNING] if name == "dedicated" else [])
                self.assertEqual("\n".join(reader.lines(row)).count(NOTE), int(name == "stated"))

    def test_whole_line(self):
        for spec in ("R", "(-inf, inf)", "(-inf, +inf)", "[-inf, inf]", "[ -inf , +inf )", "(-inf,inf]"):
            with self.subTest(spec=spec):
                self.refused(run(f"question q\nvar x in {spec}\ngiven x^2+1=0\nfind s = solutions x\nanswer s\nend")["q"])

    def test_check_precedes_isolation(self):
        with patch.object(adapter, "call", wraps=adapter.call) as call:
            row = run("question q\nanswer realroots((x-1)^3*(x^2+1),x)\nend")["q"]
        self.refused(row)
        self.assertEqual([args[0] for args, _ in call.call_args_list], ["countroots_mult"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
