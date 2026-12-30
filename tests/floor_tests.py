"""Exact floors (ChatGPT's spec v3, part 4): floor and ceil of a closed expression are decided by rigorous high-precision
enclosures (quod/hiprec.py), never by displayed decimals. Expected values are ChatGPT's hand derivations, checked by hand.

  python -I -B tests/floor_tests.py
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.setrecursionlimit(5000)
from quod import program  # noqa: E402

FAILED = []


def run(*lines):
    shared, qs = program.parse_program('question 1\n' + '\n'.join(lines) + '\nend\n', 't.flk')
    return program.run_question(qs[0], shared)


def expect(name, cond, got=None):
    print('%s %s' % ('PASS' if cond else 'FAIL', name), '' if cond else got)
    if not cond:
        FAILED.append(name)


EXACT = {  # name: (lines, the floor)
    'F04 floor(sqrt(10^80 + 2 10^40))': (['answer floor(sqrt(10^80 + 2*10^40))'], 10 ** 40),
    'F05 floor(-sqrt(10^70 + 1))': (['answer floor(-sqrt(10^70 + 1))'], -10 ** 35 - 1),
    'F06 floor(10^30 sqrt 2)': (['answer floor(10^30*sqrt(2))'], 1414213562373095048801688724209),
    'F07 2N(sqrt(N^2+1) - N) just below 1': (['N := 10^32', 'answer floor(2N*(sqrt(N^2 + 1) - N))'], 0),
    'F08 2N(N - sqrt(N^2-1)) just above 1': (['N := 10^27', 'answer floor(2N*(N - sqrt(N^2 - 1)))'], 1),
    'F09 N^3 (1/N - ln(1 + 1/N))': (['N := 10^24', 'answer floor(N^3*(1/N - ln(1 + 1/N)))'], 5 * 10 ** 23 - 1),
    'F11 (2 + sqrt 3)^50': (['answer floor((2 + sqrt(3))^50)'], 39571031999226139563162735373),
    'F12 (1 + sqrt 2)^61': (['answer floor((1 + sqrt(2))^61)'], 223520214536501891817202),
    'F13 golden ratio^120': (['answer floor(((1 + sqrt(5))/2)^120)'], 11981655542024930675232001),
    'F15 2 10^60 (exp(t) - 1 - t)': (['t := 10^(-30)', 'answer floor(2*10^60*(exp(t) - 1 - t))'], 1),
    'F16 N ln(1 + 1/N)': (['N := 10^35', 'answer floor(N*ln(1 + 1/N))'], 0),
    'F21 10! e': (['answer floor(3628800*e)'], 9864101),
    'F23 10^24 (sqrt(10^48 + 10^24) - 10^24)': (['answer floor(10^24*(sqrt(10^48 + 10^24) - 10^24))'], 5 * 10 ** 23 - 1),
    'F24 10^24 sqrt(1 - 10^-48)': (['answer floor(10^24*sqrt(1 - 10^(-48)))'], 10 ** 24 - 1),
    'v2 A01': (['N := 10^25', 'answer floor(10^50*(sqrt(1 + 2/N) - 1))'], 10 ** 25 - 1),
    'v2 A02': (['t := 10^(-24)', 'answer floor(10^50*(t - ln(1 + t)))'], 49),
    'ceil(10^30 sqrt 2)': (['answer ceil(10^30*sqrt(2))'], 1414213562373095048801688724210),
}
for name, (lines, k) in EXACT.items():
    r = run(*lines)
    expect(name, r.get('status') == 'ANSWERED' and r.get('answer') == str(k), {x: r.get(x) for x in ('status', 'answer', 'level', 'detail')})

# exactly an integer: decided by exact arithmetic with one square root (a + b sqrt d, rational a and b)
for name, lines, k in (('F18 denesting: sqrt(7 + 4 sqrt 3) = 2 + sqrt 3, so exactly 0',
                        ['answer floor(10^35*(sqrt(7 + 4sqrt(3)) - sqrt(7 - 4sqrt(3)) - 2sqrt(3)))'], 0),
                       ('v2 A04 a^60 + a^-60 is an integer, so the floors differ by 1',
                        ['a := (3 + sqrt(5))/2', 'answer floor(a^60) - floor(a^60 + a^(-60))'], -1),
                       ('F14 (3 + 2 sqrt 2)^40 + (3 - 2 sqrt 2)^40', ['answer floor((3 + 2sqrt(2))^40 + (3 - 2sqrt(2))^40)'], 4188464385881858665384054620674),
                       ('sqrt 2 sqrt 8 = 4 exactly', ['answer floor(sqrt(2)*sqrt(8))'], 4),
                       ('ceil of an exact integer', ['answer ceil(sqrt(2)*sqrt(8))'], 4),
                       ('(sqrt 2 - 1)(sqrt 2 + 1) - 1 = 0 exactly', ['answer floor((sqrt(2) - 1)*(sqrt(2) + 1) - 1)'], 0)):
    r = run(*lines)
    expect(name, r.get('status') == 'ANSWERED' and r.get('answer') == str(k), {x: r.get(x) for x in ('status', 'answer', 'detail')})
# exact integers out of reach of one square root: refused, naming both floors
for name, lines, bins in (('two different square roots: (sqrt 2 + sqrt 3)^2 - 2 sqrt 6 = 5', ['answer floor((sqrt(2) + sqrt(3))^2 - 2sqrt(6))'], ('4', '5')),
                          ('v2 A03 Cardano identity is exactly 0 (cube roots)', ['answer floor(10^40*(cbrt(2 + sqrt(5)) + cbrt(sqrt(5) - 2) - sqrt(5)))'], ('-1', '0'))):
    r = run(*lines)
    expect(name, r.get('status') == 'INCONCLUSIVE' and all(b in str(r.get('detail')) for b in bins), {x: r.get(x) for x in ('status', 'answer', 'detail')})
# no value: refused, never a number
for name, lines in (('F29 0/0 at x = 2', ['x := 2', 'answer floor((x^2 - 4)/(x - 2))']), ('F30 ln of a negative number', ['answer floor(ln(1 - sqrt(4)))'])):
    r = run(*lines)
    expect(name, r.get('status') != 'ANSWERED', {x: r.get(x) for x in ('status', 'answer', 'detail')})
# exact rationals stay exact and fast
for name, lines, k in (('F01 10^36/37', ['answer floor(10^36/37)'], 27027027027027027027027027027027027),
                       ('F22 (N + 1)^2/(N + 2)', ['N := 10^20', 'answer floor((N + 1)^2/(N + 2))'], 10 ** 20)):
    r = run(*lines)
    expect(name, r.get('answer') == str(k) and r.get('level') == 'EXACT', {x: r.get(x) for x in ('status', 'answer', 'level')})

# sin, cos and arctan (|x| <= 1 for sin and cos, |x| <= 1/2 for arctan); expected values computed separately with flint's arb
TRIG = {
    'F10 6 10^75 (t - sin t) just below 1': (['t := 10^(-25)', 'answer floor(6*10^75*(t - sin(t)))'], 0),
    'F17 10^60 (1 - cos t) just below 1/2': (['answer floor(10^60*(1 - cos(10^(-30))))'], 0),
    'sin 1': (['answer floor(10^30*sin(1))'], 841470984807896506652502321630),
    'cos 1': (['answer floor(10^30*cos(1))'], 540302305868139717400936607442),
    'arctan 1/2': (['answer floor(10^30*atan(1/2))'], 463647609000806116214256231461),
    'sin -0.7 (negative argument)': (['answer floor(10^30*sin(-7/10))'], -644217687237691053672614351399),
}
for name, (lines, k) in TRIG.items():
    r = run(*lines)
    expect(name, r.get('status') == 'ANSWERED' and r.get('answer') == str(k), {x: r.get(x) for x in ('status', 'answer', 'detail')})
r = run('answer floor(10^25*(atan(1/2) + atan(1/3) - pi/4))')
expect('F19 an exact identity (0) is refused naming -1 and 0', r.get('status') == 'INCONCLUSIVE' and all(b in str(r.get('detail')) for b in ('-1', '0')), {x: r.get(x) for x in ('status', 'answer', 'detail')})

# the exact sign of x + y sqrt d, where the two parts have opposite signs
from fractions import Fraction as Fr  # noqa: E402
from quod import quadratic  # noqa: E402
fld = quadratic.Field()
fld.d = Fr(2)
for (x, y), want in (((1, -1), -1), ((2, -1), 1), ((-3, 2), -1), ((3, -2), 1), ((0, -1), -1), ((-1, 0), -1)):
    expect('sign of %s + %s sqrt 2' % (x, y), fld.sign((Fr(x), Fr(y))) == want, fld.sign((Fr(x), Fr(y))))

print('%d failed: %s' % (len(FAILED), ', '.join(FAILED)))
sys.exit(1 if FAILED else 0)
