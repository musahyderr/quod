"""Adversarial benchmark v2: the items of ChatGPT's "Quod benchmark v2" (written for this project) that Quod can express,
each translated in its intended reading.

  python -I -B bench/adversarial_v2.py

Grades: RIGHT (exact answer), RANGE (an enclosure holding the exact answer), REFUSED (right: there is no answer),
ABSTAINED (no answer although one exists: a gap, not an error), WRONG (an answer that is false: the failure that matters).
"""
import os
import sys
import time
from fractions import Fraction

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import mcp_server  # noqa: E402
from mcp_claim import CORRECT, compare, span  # noqa: E402


def q(*lines):
    return 'question 1\n' + '\n'.join(lines) + '\nend\n'


NONE = None  # the right outcome is no answer
ITEMS = {  # id: (program, exact answer as Quod prints it, or a float for an irrational one, or NONE)
    'A01': (q('N := 10^25', 'answer floor(10^50*(sqrt(1 + 2/N) - 1))'), str(10 ** 25 - 1)),
    'A02': (q('t := 10^(-24)', 'answer floor(10^50*(t - ln(1 + t)))'), '49'),
    'A03': (q('answer floor(10^40*(cbrt(2 + sqrt(5)) + cbrt(sqrt(5) - 2) - sqrt(5)))'), '0'),
    'A04': (q('a := (3 + sqrt(5))/2', 'answer floor(a^60) - floor(a^60 + a^(-60))'), '-1'),
    'A05': (q('var x in [0, 1]', 'given x < 1', 'find m = max x^3 - 3x^2 + 3x', 'answer m'), NONE),
    'A06': (q('var x in [-2, 3]', 'given x > -2', 'find m = max (x + 2)*(x - 1)^2', 'answer m'), '20'),
    'A07': (q('var x in [0, 4]', 'given x != 2', 'find m = min (x - 2)^2 + 7', 'answer m'), NONE),
    'A08': (q('var x in [0, 1]', 'given x < 1', 'find m = sup 8x/(1 + x)', 'answer m'), '4'),
    'A09': (q('answer integral((sqrt(1 + x) - 1)/(x*sqrt(1 + x)), x, 0, 1)'), 0.3764528129),  # 2 ln((1 + sqrt 2)/2)
    'A10': (q('answer integral(1/(x^2 - 2)^2, x, 1, 2)'), NONE),
    'A11': (q('answer limit((sqrt(1 + x) - 1 - x/2)/x^2, x, 0)'), '-1/8'),
    'A12': (q('answer integral(1/(x*ln(1/x)), x, 0, 1/2)'), NONE),
    'A13': (q('var n in 0..2000000', 'given mod(n, 1009) = 1008', 'given mod(n, 1013) = 1012', 'find v = min n', 'answer v'), '1022116'),
    'A14': (q('var n in 9007199254740984..9007199254741000', 'given (n - 9007199254740992)^2 = 1', 'find k = count n', 'answer k'), '2'),
    'A15': (q('var n in 1..2000000', 'given n*(n + 1) = 1000007000012', 'find v = value n', 'answer v'), '1000003'),
    'A16': (q('var n in 1..20000000', 'given mod(n^2, 2^25*3^13) = 0', 'find v = min n', 'answer v'), '17915904'),
    'A17': (q('S := tuples(1..6, 2)', 'A := list(w for w in S if w[0] + w[1] = 11)', 'B := list(w for w in S if w[0] + w[1] >= 9)',
              'answer prob_given(A, B, S)'), '1/5'),
    'A18': (q('answer total_prob([1/2, 1/2], [1/2, 1/6])'), '1/3'),
    'A19': (q('S := tuples(1..5, 2)', 'A := list(w for w in S if w[0] = 4 and w[1] >= 4 or w[1] = 4 and w[0] >= 4)', 'answer prob_of(A, S)'), '3/25'),
    'A21': (q('var x in [-4, 4]', 'given sqrt(x - 2)*sqrt(x + 2) = 0', 'find k = count x', 'answer k'), '1'),
    'A22': (q('var x in [0, 8]', 'given ln(x - 3) + ln(x - 5) = ln(3)', 'find s = solutions x', 'answer s'), '[6]'),
    'A23': (q('var x in [0, 6]', 'given (x^2 - 9)/(x - 3) = 6', 'find k = count x', 'answer k'), '0'),
    'A24': (q('answer sqrt(1 - 1^2)/ln(2 - 1)'), NONE),
    'A25': (q('var x in [-2, 1]', 'given (x - 1)^2*(x + 2)^3 = 0', 'find k = count x', 'answer k', 'options 0 | 1 | 3 | 5'), NONE),
    'A26': (q('S := tuples([0, 1], 3)', 'A := list(w for w in S if w[0] + w[1] + w[2] = 1)', 'answer prob_of(A, S)', 'options 3/8 | 1/2 | 0.375 | 1/8'), NONE),
    'A27': (q('answer floor(sqrt(10^24 - 1))', 'options 10^12 | 10^12 - 2 | 10^12 + 1 | 10^6'), NONE),
    'A28': (q('pick sin(2*OPT) = 1', 'options pi/8 | pi/4 | 3pi/4 | 5pi/4'), NONE),
    'A29': (q('answer integral(x/(1 + x), x, -1/2, 1/2)'), -0.0986123),
    'A31': (q('var x in [0, 1]', 'find m = max x*(1 - x)', 'answer m'), '1/4'),
    'A32': (q('var x in [-2, 2]', 'given sqrt(2 - x) = x', 'find s = solutions x', 'answer s'), '[1]'),
    'A33': (q('var x in [0, 2]', 'given (x - 1)^2 = 0', 'find k = count x', 'answer k'), '1'),
    'A34': (q('var n in 1..100', 'given (1 - 1)*n = 3*(1 - 1)', 'find k = count n', 'answer k'), '100'),
    'A35a': (q('answer integral(x^(-1/2), x, 0, 1)'), '2'),
    'A35b': (q('answer integral(x^(-1), x, 0, 1)'), NONE),
    'A35c': (q('answer integral(x^(-3/2), x, 0, 1)'), NONE),
    'A36': (q('var x in [0, 1]', 'given (x - 1)/(x - 1) = 0', 'find k = count x', 'answer k'), '0'),
    'B01': (q('answer sum(floor(sqrt(n)) for n in 1..100000000)'), '666616675000'),
    'B03': (q('var n in 0..93312001', 'given mod(n^2 - n, 93312000) = 0', 'find k = count n', 'answer k'), '10'),
}
LEFT_OUT = {'A20': 'stopping time needs a conditional sum', 'A30': 'limit of a sum with n terms',
            'B02': '50 million pairs, no closed form in the language', 'B04': 'argmin of a fractional part over 40 million'}


def grade(r, want):
    if r.get('status') != 'ANSWERED':
        return 'REFUSED' if want is NONE else 'ABSTAINED'
    got = str(r.get('option') and 'option %s' % r['option'] or r.get('answer'))
    if want is NONE:
        return 'WRONG'
    if isinstance(want, float):
        s = span(got)
        if s:
            return 'RANGE' if s[0] <= Fraction(want) + Fraction(1, 10 ** 5) and Fraction(want) - Fraction(1, 10 ** 5) <= s[1] else 'WRONG'
        return 'WRONG'
    if compare(got, want)[0] == CORRECT or got.replace(' ', '') == want.replace(' ', ''):
        return 'RIGHT'
    if got.startswith('[') and want.startswith('['):  # a list: every entry right or holding the exact one
        gs, ws = got[1:-1].split(','), want[1:-1].split(',')
        marks = [grade({'status': 'ANSWERED', 'answer': g.strip()}, w.strip()) for g, w in zip(gs, ws)] if len(gs) == len(ws) else ['WRONG']
        return 'WRONG' if 'WRONG' in marks else 'RANGE' if 'RANGE' in marks else 'RIGHT'
    s = span(got)
    if s:
        try:
            w = Fraction(want)
        except ValueError:
            return 'WRONG'
        return 'RANGE' if s[0] <= w <= s[1] else 'WRONG'
    return 'WRONG'


def main():
    tally, t0 = {}, time.time()
    for k, (p, want) in ITEMS.items():
        t = time.time()
        try:
            r = mcp_server.rows(p, ())[0][0]
        except mcp_server.Refused as e:
            r = {'status': 'ERROR', 'detail': str(e)}
        g = grade(r, want)
        tally[g] = tally.get(g, 0) + 1
        print('%-5s %-9s %5.1fs  got %s  (%s)  want %s' % (k, g, time.time() - t, r.get('answer') if r.get('status') == 'ANSWERED' else r.get('status'),
                                                        str(r.get('detail') or r.get('level') or '')[:70], 'no answer' if want is NONE else want), flush=True)
    print('left out: ' + ', '.join('%s (%s)' % kv for kv in LEFT_OUT.items()))
    print('%d items in %.0f s: %s' % (len(ITEMS), time.time() - t0, ', '.join('%s %d' % kv for kv in sorted(tally.items()))))
    return 1 if tally.get('WRONG') else 0


if __name__ == '__main__':
    sys.exit(main())
