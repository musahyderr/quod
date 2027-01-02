"""Collect ResourceWarnings explicitly, including those emitted during finalization."""
import gc
from pathlib import Path
import sys
import tempfile
import unittest
import warnings

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import run


class InputFiles(unittest.TestCase):
    def test_program_and_question_files_closed(self):
        with tempfile.TemporaryDirectory() as folder:
            program = Path(folder) / "demo.quod"
            text = Path(folder) / "questions.md"
            program.write_text("question 1\nanswer 2+3\nend\n", encoding="utf8")
            text.write_text("## Question 1\nAdd 2 and 3.\n", encoding="utf8")
            for fn, args in ((run.lint_file, (program,)), (run.restatements, (program,)),
                             (run.wide_ranges, (program, None, text)),
                             (run.numbers_by_hand, (program, text, None, False))):
                with self.subTest(function=fn.__name__), warnings.catch_warnings(record=True) as caught:
                    warnings.simplefilter("always", ResourceWarning)
                    fn(*args)
                    gc.collect()
                    self.assertEqual([str(w.message) for w in caught if issubclass(w.category, ResourceWarning)], [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
