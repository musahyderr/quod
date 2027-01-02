"""A closed coefficient list must give the same exact result in either evaluation order."""
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from quod import program
from quod.evaluate import Ev

PILOT = (ROOT / "tests/review/coeffs_reciprocal.quod").read_text(encoding="utf8")


def run(src):
    shared, (q,) = program.parse_program(src)
    return program.run_question(q, shared)


class Reciprocal(unittest.TestCase):
    def test_pilot(self):
        r = run(PILOT)
        self.assertEqual((r["status"], r["level"], r["answer"]), ("ANSWERED", "EXACT", "2"), r)

    def test_order(self):
        for first, expected in ((True, "[3, 2]"), (False, "[2, 3]")):
            with self.subTest(coefficients_first=first):
                expr = "powersums(reciprocal(t), t, 1)[0]"
                items = "a[0], " + expr if first else expr + ", a[0]"
                r = run(PILOT.replace(expr, "[" + items + "]"))
                self.assertEqual((r["answer"], r["level"]), (expected, "EXACT"), r)

    def test_fractions_without_sampling(self):
        # For p = A*x^2 + B*x + C the sum of the reciprocal roots is -B/C.
        with patch.object(Ev, "coeffs_by_points", side_effect=AssertionError("interpolation")):
            for p, value in (("x^2/3+2*x/7-5/9", "18/35"), ("x^2+2*x+5", "-2/5"),
                             ("x^2-4*x+4", "1"), ("2*x^2+3", "0")):
                with self.subTest(p=p):
                    r = run(PILOT.replace("2*x^2 - 6*x + 3", p))
                    self.assertEqual((r["answer"], r["level"]), (value, "EXACT"))

    def test_keep_rejections(self):
        for p in ("sqrt(2)*x+1", "x^3+1", "1/x", "x^2+t", "(x^2-1)/(x-1)"):
            with self.subTest(p=p):
                r = run(PILOT.replace("2*x^2 - 6*x + 3", p))
                self.assertIsNone(r["answer"], r)
                self.assertFalse(r.get("k1_mark"))

    def test_outer_polynomial_is_not_the_inner_variable(self):
        for expr in ("coeffs(x+t,x,1)[0]", "coeffs(x+v[0],x,1)[0]"):
            with self.subTest(expr=expr):
                r = run("question q\nf(v) := " + expr + "\nanswer powersums(t+f([t]),t,1)[0]\nend")
                self.assertIsNone(r["answer"], r)

    def test_prime_call_keeps_the_outer_variable_check(self):
        # check_call also follows the definition behind f'. Do not silently
        # replace a live polynomial named i with the imaginary unit.
        r = run("question q\nf(z) := z*i*i\na := coeffs(f'(x)+x, x, 1)\n"
                "answer powersums(i+a[0],i,1)[0]\nend")
        self.assertIsNone(r["answer"], r)


if __name__ == "__main__":
    unittest.main(verbosity=2)
