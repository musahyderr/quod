"""Numeric and vector regressions for stock.csv rows that went from right to refused.

Run one case with python -I -B tests/test_stock_answers.py Answers.test_p13
"""
from fractions import Fraction as Q
from pathlib import Path
import sys
import unittest

from flint import arb, ctx

sys.path.insert(0, str(Path(__file__).resolve().parent))
from stock_case import StockCase

# Compute reference enclosures without changing the engine's working precision.
with ctx.workprec(180):
    NEG_HALF_PI = -arb.pi() / 2
    E = arb(1).exp()
    ONE_PLUS_LOG4 = 1 + arb(4).log()
    ONE_MINUS_EXP_NEG5 = 1 - arb(-5).exp()


class Answers(StockCase):
    # Unknown parameters and solution sets
    def test_p13(self):
        self.assertAnswer('p13', Q(1, 2))

    def test_p14(self):
        self.assertAnswer('p14', 1)

    def test_p15(self):
        self.assertAnswer('p15', 1)

    def test_p22(self):
        self.assertAnswer('p22', 1)

    def test_m1(self):
        self.assertAnswer('m1', 2)

    def test_m5(self):
        self.assertAnswer('m5', 2)

    def test_i2(self):
        self.assertAnswer('i2', Q(1, 2))

    def test_i3(self):
        self.assertAnswer('i3', 1)

    def test_e8(self):
        self.assertAnswer('e8', [-2, 2])

    def test_t9(self):
        self.assertAnswer('t9', 5)

    def test_t10(self):
        self.assertAnswer('t10', 0)

    def test_er36(self):
        self.assertAnswer('er36', Q(3, 2))

    # Limits and sequences
    def test_m18(self):
        self.assertAnswer('m18', 1)

    def test_m19(self):
        self.assertAnswer('m19', 0)

    def test_m20(self):
        self.assertAnswer('m20', 0)

    def test_i19(self):
        self.assertAnswer('i19', 0)

    def test_i20(self):
        self.assertAnswer('i20', 0)

    def test_i21(self):
        self.assertAnswer('i21', Q(99, 100))

    def test_n2(self):
        self.assertAnswer('n2', 1)

    def test_n4(self):
        self.assertAnswer('n4', -1)

    def test_n5(self):
        self.assertAnswer('n5', 1)

    def test_n6(self):
        self.assertAnswer('n6', 0)

    def test_n7(self):
        self.assertAnswer('n7', 5)

    def test_n8(self):
        self.assertAnswer('n8', Q(1, 2))

    def test_n10(self):
        self.assertAnswer('n10', Q(2, 3))

    def test_n12(self):
        self.assertAnswer('n12', 4)

    def test_n26(self):
        self.assertAnswer('n26', 1)

    def test_e6(self):
        self.assertAnswer('e6', 0)

    def test_e7(self):
        self.assertAnswer('e7', Q(1, 2))

    def test_e9(self):
        self.assertAnswer('e9', -1)

    def test_w4(self):
        self.assertAnswer('w4', 0)

    def test_l1(self):
        self.assertAnswer('l1', Q(1, 2))

    def test_l2(self):
        self.assertAnswer('l2', Q(-1, 2))

    def test_l3(self):
        self.assertAnswer('l3', Q(1, 2))

    def test_l4(self):
        self.assertAnswer('l4', Q(1, 3))

    def test_l5(self):
        self.assertAnswer('l5', Q(1, 2))

    def test_l6(self):
        self.assertAnswer('l6', 1)

    def test_l9(self):
        self.assertAnswer('l9', 1)

    def test_l10(self):
        self.assertAnswer('l10', 0)

    def test_l12(self):
        self.assertAnswer('l12', NEG_HALF_PI)

    def test_l13(self):
        self.assertAnswer('l13', 0)

    def test_l14(self):
        self.assertAnswer('l14', -1)

    def test_l15(self):
        self.assertAnswer('l15', 0)

    def test_l17(self):
        self.assertAnswer('l17', Q(3, 2))

    def test_l18(self):
        self.assertAnswer('l18', 0)

    def test_l19(self):
        self.assertAnswer('l19', 1)

    def test_l20(self):
        self.assertAnswer('l20', -1)

    def test_l21(self):
        self.assertAnswer('l21', E)

    def test_j4(self):
        self.assertAnswer('j4', 1)

    # Limits with an integer promise
    def test_pd11(self):
        self.assertAnswer('pd11', 1, integer=True)

    def test_pd12(self):
        self.assertAnswer('pd12', 4, integer=True)

    def test_pd13(self):
        self.assertAnswer('pd13', 3, integer=True)

    def test_pd14(self):
        self.assertAnswer('pd14', -1, integer=True)

    def test_pd15(self):
        self.assertAnswer('pd15', 1, integer=True)

    def test_pd18(self):
        self.assertAnswer('pd18', 1, integer=True)

    def test_pd20(self):
        self.assertAnswer('pd20', 1, integer=True)

    def test_sw28(self):
        self.assertAnswer('sw28', 2, integer=True)

    # Derivatives and extrema
    def test_k3(self):
        self.assertAnswer('k3', 0)

    def test_k21(self):
        self.assertAnswer('k21', 2)

    def test_k45(self):
        self.assertAnswer('k45', 2)

    def test_k46(self):
        self.assertAnswer('k46', 3)

    def test_k47(self):
        self.assertAnswer('k47', 4)

    def test_d1(self):
        self.assertAnswer('d1', 0)

    def test_d4(self):
        self.assertAnswer('d4', 2)

    def test_d5(self):
        self.assertAnswer('d5', Q(1, 13))

    def test_d7(self):
        self.assertAnswer('d7', 1)

    def test_d8(self):
        self.assertAnswer('d8', 1)

    def test_d10(self):
        self.assertAnswer('d10', 0)

    def test_x11(self):
        self.assertAnswer('x11', 1)

    def test_x41(self):
        self.assertAnswer('x41', 1)

    def test_z10(self):
        self.assertAnswer('z10', Q(1, 2))

    def test_z18(self):
        self.assertAnswer('z18', 0)

    def test_z21(self):
        self.assertAnswer('z21', 0)

    def test_v28(self):
        self.assertAnswer('v28', Q(1, 2))

    def test_er19(self):
        self.assertAnswer('er19', Q(1, 2))

    # Integration and area
    def test_n24(self):
        self.assertAnswer('n24', 0)

    def test_a3(self):
        self.assertAnswer('a3', ONE_PLUS_LOG4, cap=Q(1, 100))

    def test_a4(self):
        self.assertAnswer('a4', 4)

    def test_a7(self):
        self.assertAnswer('a7', Q(2, 3))

    def test_a8(self):
        self.assertAnswer('a8', ONE_MINUS_EXP_NEG5, cap=Q(1, 100))

    def test_t7(self):
        # Strict Boolean operands exclude x < 1. Integrate max(1/2, sqrt(x-1)) on [1, 2].
        self.assertAnswer('t7', Q(17, 24), cap=Q(1, 100))

    def test_t11(self):
        self.assertAnswer('t11', 1)


if __name__ == '__main__':
    unittest.main()
