"""Option and value regressions for stock.csv rows that went from right to refused.

Run one case with python -I -B tests/test_stock_options.py Options.test_n28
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
    NEG_LOG4 = -arb(4).log()
    LOG_AREA = 3 * arb(3).log() - 2
    TWICE_SQRT2 = 2 * arb(2).sqrt()
    HALF_PI_PLUS_ONE = arb.pi() / 2 + 1
    HYPERBOLA_AREA = 1 + arb(6).log()
    HALF_PI_MINUS_ONE = arb.pi() / 2 - 1
    LOG5 = arb(5).log()


class Options(StockCase):
    def test_n28(self):
        self.assertAnswer('n28', Q(1, 2), option=1, count=2)

    def test_pd30(self):
        self.assertAnswer('pd30', NEG_LOG4, option=1, count=4)

    def test_pd31(self):
        self.assertAnswer('pd31', Q(2, 3), option=1, count=4)

    def test_pd32(self):
        self.assertAnswer('pd32', Q(2, 3), option=1, count=4)

    def test_pd33(self):
        self.assertAnswer('pd33', LOG_AREA, option=1, count=4, cap=Q(1, 100))

    def test_pd34(self):
        self.assertAnswer('pd34', LOG_AREA, option=1, count=4)

    def test_pd37(self):
        self.assertAnswer('pd37', TWICE_SQRT2, option=1, count=4)

    def test_pd38(self):
        self.assertAnswer('pd38', HALF_PI_PLUS_ONE, option=1, count=4, cap=Q(1, 10000))

    def test_pd39(self):
        self.assertAnswer('pd39', HALF_PI_PLUS_ONE, option=1, count=4, cap=Q(1, 10000))

    def test_pd40(self):
        self.assertAnswer('pd40', HYPERBOLA_AREA, option=1, count=4, cap=Q(1, 100))

    def test_pd41(self):
        self.assertAnswer('pd41', HYPERBOLA_AREA, option=1, count=4, cap=Q(1, 100))

    def test_sw32(self):
        self.assertAnswer('sw32', HALF_PI_MINUS_ONE, option=1, count=4, cap=Q(1, 100))

    def test_sw33(self):
        self.assertAnswer('sw33', LOG5, option=1, count=4)


if __name__ == '__main__':
    unittest.main()
