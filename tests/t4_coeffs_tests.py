import math
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from t4_cases import CASES, Review, run


class NestedCoeffs(Review):
    def test_order(self):
        for name in ('C1', 'C1order', 'Ccontrol'):
            with self.subTest(name=name):
                self.answer(run(CASES[name]), '[4, 1, 0]', 'EXACT')

    def test_imaginary_unit(self):
        self.answer(run(CASES['C2']), '[-1, 1, 0]', 'EXACT')

    def test_no_rational_certificate(self):
        for name in ('C3', 'C4', 'C6'):
            with self.subTest(name=name):
                row = run(CASES[name])
                self.assertFalse(row.get('elimination') or row.get('k1_mark'))
                if row['status'] == 'ANSWERED':
                    self.assertEqual(row['level'], 'TESTED', row)
                    self.assertNotEqual(name, 'C4', row)  # 1/(x+1) is not linear
                    target = [1 + math.sqrt(2), 1] if name == 'C3' else [math.pi**2, 1, 0]
                    parts = row['answer'].strip('[]').split(', ')
                    self.assertEqual(len(parts), len(target))
                    for text, expected in zip(parts, target):
                        self.assertAlmostEqual(float(text.split()[0]), expected, places=8)
                else:
                    self.assertIn(row['status'], ('INCONCLUSIVE', 'ERROR'), row)
                    self.assertIsNone(row['answer'])
                    if row['status'] == 'ERROR':
                        self.assertTrue(row['detail'].startswith('FlkError: coeffs:'), row)

    def test_roots(self):
        self.refused(run(CASES['C5']))

    def test_second_derivative(self):
        src = CASES['C1'].replace('z*x^2', 'z^2*x^2').replace("f'(0)", "f''(0)")
        self.answer(run(src), '[8, 1, 0]', 'EXACT')

    def test_nested_helper(self):
        src = CASES['C1'].replace("a := f'(0)", "g(u) := f'(u)\na := g(0)")
        self.answer(run(src), '[4, 1, 0]', 'EXACT')


if __name__ == '__main__':
    unittest.main(verbosity=2)
