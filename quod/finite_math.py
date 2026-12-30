"""Bounded arithmetic for finite reductions. No solver or planner imports."""
from fractions import Fraction as F
import re


class Unsupported(ValueError):
    pass


def need(ok):
    if not ok:
        raise Unsupported('receipt not proved')


def checked(x):
    if type(x) is int:
        need(x.bit_length() <= 4096)
        return x
    need(max(x.numerator.bit_length(), x.denominator.bit_length()) <= 4096)
    return x


def number(s):
    need(type(s) is str and 0 < len(s) <= 2500)
    need(re.fullmatch(r"-?[0-9]+(?:/[1-9][0-9]*)?", s))
    x = checked(F(int(s)) if "/" not in s else F(s))
    need(str(x) == s)
    return x


def literal(e):
    if e[0] == 'neg' and e[1][0] == 'num':
        return -literal(e[1])
    need(e[0] == 'num')
    return checked(e[1] if type(e[1]) is F else F(e[1]))


def evaluate(e, name, x):
    if e[0] == 'num':
        v = literal(e)
        return v.numerator if v.denominator == 1 else v
    if e[0] == 'name':
        need(e[1] == name)
        return x if type(x) is int else F(x)
    if e[0] == 'neg':
        return -evaluate(e[1], name, x)
    need(e[0] == 'bin')
    a, b = evaluate(e[2], name, x), evaluate(e[3], name, x)
    if e[1] == '+':
        return checked(a+b)
    if e[1] == '-':
        return checked(a-b)
    if e[1] == '*':
        return checked(a*b)
    if e[1] == '/':
        return checked(F(a,b))
    need(e[1] == '^' and e[3][0] == 'num' and 1 <= b <= 12)
    return checked(a**int(b))


def away(slope, intercept, lo, hi):
    # No zeros at integer indices. A nonintegral pole between them is fine.
    if not slope:
        need(intercept != 0)
        return
    z = -F(intercept) / slope
    need(z.denominator != 1 or not lo <= z <= hi)


def degrees(e, k, a, b):
    """Upper bounds for numerator and denominator degrees. For every
    division, prove nonvanishing before allowing any cancellation."""
    if e[0] == 'num':
        return 0, 0
    if e[0] == 'name':
        need(e[1] == k)
        return 1, 0
    if e[0] == 'neg':
        return degrees(e[1], k, a, b)
    need(e[0] == 'bin')
    _, op, l, r = e
    u, v = degrees(l, k, a, b)
    if op == '/':
        # Only products of linear polynomials are accepted as divisors.
        stack, denom_degree = [r], 0
        while stack:
            f = stack.pop()
            if f[:2] == ('bin', '*'):
                stack.extend(f[2:])
            else:
                i, j = degrees(f, k, a, b)
                denom_degree += i
                need(i <= 1 and j == 0)
                c = evaluate(f, k, 0)
                away(evaluate(f, k, 1)-c, c, a, b)
        return u, v+denom_degree
    w, z = degrees(r, k, a, b)
    if op in ('+', '-'):
        return max(u+z, v+w), v+z
    if op == '*':
        return u+w, v+z
    need(op == '^' and r[0] == 'num' and 1 <= r[1] <= 12)
    return int(r[1])*u, int(r[1])*v


def integer_poly(e, k):
    if e[0] == 'num':
        return
    if e[0] == 'name':
        need(e[1] == k)
        return
    if e[0] == 'neg':
        return integer_poly(e[1], k)
    need(e[0] == 'bin' and e[1] in ('+', '-', '*', '^'))
    if e[1] == '^':
        need(e[3][0] == 'num' and 1 <= e[3][1] <= 12)
    integer_poly(e[2], k)
    integer_poly(e[3], k)


def finite_range(e):
    """Pure, unfiltered one-index aggregations. Validate again on replay."""
    need(e[4] is None and len(e[3]) == 1)
    k, it = e[3][0]
    need(isinstance(k, str) and k not in ('pi', 'e', 'inf', 'i', 'true', 'false'))
    need(it[0] == 'range' and len(it) == 3)
    a, b = literal(it[1]), literal(it[2])
    need(a.denominator == b.denominator == 1 and a <= b)
    return k, a.numerator, b.numerator
