"""Printed enclosures 'm (+/- r)' (program.fmt: '%.12g (+/- %.1e)'): the range they stand for, and claims against them.

  python -I -B tests/claim_tests.py
"""
import os
import sys
from fractions import Fraction

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from mcp_claim import UNKNOWN, WRONG, compare, span  # noqa: E402

FAILED = []


def expect(name, cond, got=None):
    print('%s %s' % ('PASS' if cond else 'FAIL', name), '' if cond else got)
    if not cond:
        FAILED.append(name)


lo, hi = span('42 (+/- 1.4e-14)')
expect('42 +/- 1.4e-14 contains 42, not 42.25', lo <= 42 <= hi and hi < Fraction(4225, 100), (lo, hi))
lo, hi = span('42.25 (+/- 1.4e-11)')
expect('42.25 +/- 1.4e-11 excludes 42', 42 < lo <= Fraction(4225, 100) <= hi, (lo, hi))
# the radius is printed with two digits and may have been rounded down: 4.4e+03 can stand for 4449
lo, hi = span('1234.56789012 (+/- 4.4e+03)')
expect('a rounded radius is widened', hi >= Fraction('1234.56789012') + 4449, (lo, hi))
expect('a claim inside the widened range is not called wrong', compare('1234.56789012 (+/- 4.4e+03)', '5680')[0] == UNKNOWN,
       compare('1234.56789012 (+/- 4.4e+03)', '5680'))
# the middle is rounded to 12 significant digits
lo, hi = span('123456789012 (+/- 1.0e-30)')
expect('a rounded middle is widened', lo <= 123456789012 - Fraction(1, 2) and hi >= 123456789012 + Fraction(1, 2), (lo, hi))
expect('a claim far outside is wrong', compare('42.25 (+/- 1.4e-11)', '42')[0] == WRONG, compare('42.25 (+/- 1.4e-11)', '42'))
expect('a claim inside cannot be proved', compare('42.25 (+/- 1.4e-11)', '42.25')[0] == UNKNOWN, compare('42.25 (+/- 1.4e-11)', '42.25'))
expect('only enclosures have a range', span('42') is None and span('1/3') is None and span('true') is None)
lo, hi = span('0 (+/- 2.0e-323)')
expect('a tiny enclosure about zero', lo < 0 < hi, (lo, hi))

print('%d failed: %s' % (len(FAILED), ', '.join(FAILED)))
sys.exit(1 if FAILED else 0)
