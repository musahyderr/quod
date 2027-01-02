from fractions import Fraction
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from t5_cases import CASES, Review, run
from quod import explain, symdiff
from quod.parse import parse_expr


class PrimeNames(Review):
    def test_first(self):
        self.answer(run(CASES['D1']), '[0, 1]', 'EXACT')

    def test_second(self):
        self.answer(run(CASES['D2']), '[4, 6]', 'EXACT')

    def test_integral(self):
        r = run(CASES['D3'])
        self.assertEqual(r['status'], 'ANSWERED', r)
        self.assertIn(r['level'], ('EXACT', 'BOUNDED'))
        mid, sep, radius = r['answer'].partition(' (+/- ')
        error = Fraction(radius.rstrip(')')) if sep else 0
        self.assertLessEqual(abs(Fraction(mid) - Fraction(1, 2)), error)
        self.assertLess(error, Fraction(1, 100))

    def test_roots(self):
        self.refused(run(CASES['D4']))

    def test_fresh(self):
        call = parse_expr("f'(0)")
        a, b = (symdiff.prime_call(call)[2][1][1] for _ in range(2))
        self.assertNotEqual(a, b)
        self.assertTrue(a.startswith('@bound_') and b.startswith('@bound_'))

    def test_explicit_derivatives(self):
        for name in ('D1', 'D2', 'D3', 'D4'):
            with self.subTest(name=name):
                src = CASES[name]
                explicit = src.replace("f''(0)", "deriv(f(z),z,0,2)").replace(
                    "f'(0)", "deriv(f(z),z,0)").replace("f'(1)", "deriv(f(z),z,1)")
                a, b = run(src), run(explicit)
                for field in ('answer', 'level', 'status', 'detail'):
                    self.assertEqual(a.get(field), b.get(field))
                self.assertNotIn('@bound_', explain.explain_text(src, set()))
                self.assertNotIn('@bound_', str(a))

    def test_diagnostic(self):
        src = "question broken\nf(z) := 1/z\nanswer f'(0)\nend"
        row = run(src)
        self.assertIsNone(row['answer'])
        self.assertNotIn('@bound_', str(row))


if __name__ == '__main__':
    unittest.main(verbosity=2)
