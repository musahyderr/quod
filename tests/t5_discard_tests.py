from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from t5_cases import CASES, Review, run


class DiscardControls(Review):
    def test_outside(self):
        # Document current policy. Inlining g or folding the list length
        # excludes x = 1 before the solver evaluates the root expression.
        for name in ('L1', 'L2'):
            with self.subTest(name=name):
                row = run(CASES[name])
                self.answer(row, '0', 'EXACT')
                self.assertFalse(row.get('warnings'))

    def test_inside(self):
        for name in ('L1', 'L2'):
            with self.subTest(name=name):
                self.refused(run(CASES[name].replace('[2,3]', '[1,3]')))


if __name__ == '__main__':
    unittest.main(verbosity=2)
