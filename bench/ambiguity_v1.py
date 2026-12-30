"""Ambiguity benchmark v1: the items of ChatGPT's "Quod benchmark v1" (written for this project) that Quod can express.

  python -I -B bench/ambiguity_v1.py

Each pair is two translations of one question, one per reading. cross_check_translations must say the readings
DIFFER (or that it could not compare, never AGREE), and each reading must give the hand-worked answer. A control is
one reading written twice in different ways: the readings must AGREE. A single is one reading whose answer is
'diverges' or 'no minimum': Quod must not answer it. Items left out cannot be written in the language
(diagrams, yes/no logic, set-valued answers, symbolic answers); they are listed, not counted as passes.
"""
import json
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import mcp_server  # noqa: E402


def q(*lines):
    return 'question 1\n' + '\n'.join(lines) + '\nend\n'


TOSS2 = 'S := tuples([0, 1], 2)'
DICE2 = 'S := tuples(1..6, 2)'
PAIRS = {  # id: (question, reading 1, answer 1, reading 2, answer 2)
    'A01': ('How many values of x satisfy x^2=12?',
            q('var x in -20..20', 'given x^2 = 12', 'find n = count x', 'answer n'), '0',
            q('var x in R', 'given x^2 = 12', 'find n = count x', 'answer n'), '2'),
    'A02': ('What is the largest product of two positive numbers with sum 13?',
            q('var x in [0, 13]', 'find m = max x*(13 - x)', 'answer m'), '169/4',
            q('var x in 1..12', 'find m = max x*(13 - x)', 'answer m'), '42'),
    'A04': ('A locker has room for two of four distinct books. How many sets of books can I put in it if I use it?',
            q('answer nCr(4, 1) + nCr(4, 2)'), '10', q('answer nCr(4, 2)'), '6'),
    'A05': ('I have a three-move budget. Starting at 0, how many positions can I finish on if each move adds or subtracts 1?',
            q('S := tuples([-1, 1], 3)', 'answer count(p for p in -3..3 if count(w for w in S if w[0] + w[1] + w[2] = p) > 0)'), '4',
            q('S := tuples([-1, 1], 3)', 'T := tuples([-1, 1], 2)',
              'answer count(p for p in -3..3 if count(w for w in S if w[0] + w[1] + w[2] = p) + count(w for w in T if w[0] + w[1] = p) > 0 or p = 1 or p = -1 or p = 0)'), '7'),
    'A06': ('A binary message has an allowance of two flipped bits. How many different received strings can come from 00000?',
            q('answer nCr(5, 0) + nCr(5, 1) + nCr(5, 2)'), '16', q('answer nCr(5, 2)'), '10'),
    'A07': ('What is the least real budget that covers a fare from the list 6, 9, 14?',
            q('var b in [0, 100]', 'given b >= 6 and b >= 9 and b >= 14', 'find m = min b', 'answer m'), '14',
            q('var b in [0, 100]', 'given b >= 6 or b >= 9 or b >= 14', 'find m = min b', 'answer m'), '6'),
    'A13': ('A bag holds three red beads and two blue beads. I draw uniformly twice. What is the probability of two reds?',
            q('S := tuples(1..5, 2)', 'A := list(w for w in S if w[0] <= 3 and w[1] <= 3)', 'answer prob_of(A, S)'), '9/25',
            q('S := list(w for w in tuples(1..5, 2) if w[0] != w[1])', 'A := list(w for w in S if w[0] <= 3 and w[1] <= 3)', 'answer prob_of(A, S)'), '3/10'),
    'A14': ('A computer picks two names in succession uniformly from a roster of eight. What is the probability of picking the same name twice if all eight entries are distinct?',
            q('S := list(w for w in tuples(1..8, 2) if w[0] != w[1])', 'A := list(w for w in S if w[0] = w[1])', 'answer prob_of(A, S)'), '0',
            q('S := tuples(1..8, 2)', 'A := list(w for w in S if w[0] = w[1])', 'answer prob_of(A, S)'), '1/8'),
    'A15': ('I sample three numbered tokens uniformly from a box containing 1 through 6, one draw at a time. What is the chance of seeing a 6 at least once?',
            q('S := tuples(1..6, 3)', 'A := list(w for w in S if w[0] = 6 or w[1] = 6 or w[2] = 6)', 'answer prob_of(A, S)'), '91/216',
            q('S := list(w for w in tuples(1..6, 3) if w[0] != w[1] and w[0] != w[2] and w[1] != w[2])',
              'A := list(w for w in S if w[0] = 6 or w[1] = 6 or w[2] = 6)', 'answer prob_of(A, S)'), '1/2'),
    'A17': ('How many length-three polynomials are in the list x^2+x+1, 2x+1, 4x^2+x+1, 3x?',
            q('P := [[1, 1, 1], [2, 1], [4, 1, 1], [3, 0]]', 'answer count(p for p in P if count(c for c in p if c != 0) = 3)'), '2',
            q('P := [[1, 1, 1], [2, 1], [4, 1, 1], [3, 0]]', 'answer count(p for p in P if sum(abs(c) for c in p) = 3)'), '3'),
    'A22': ('Two independent fair coins were tossed. I learn that one shows heads. What is the chance both show heads?',
            q(TOSS2, 'A := list(w for w in S if w[0] = 1 and w[1] = 1)', 'B := list(w for w in S if w[0] = 1 or w[1] = 1)', 'answer prob_given(A, B, S)'), '1/3',
            q('S := tuples([0, 1], 3)', 'A := list(w for w in S if w[0] = 1 and w[1] = 1)',
              'B := list(w for w in S if w[2] = 0 and w[0] = 1 or w[2] = 1 and w[1] = 1)', 'answer prob_given(A, B, S)'), '1/2'),
    'A23': ('A fair die is rolled twice independently. One roll is reported as 6. What is the probability the total is 9?',
            q(DICE2, 'A := list(w for w in S if w[0] + w[1] = 9)', 'B := list(w for w in S if w[0] = 6)', 'answer prob_given(A, B, S)'), '1/6',
            q(DICE2, 'A := list(w for w in S if w[0] + w[1] = 9)', 'B := list(w for w in S if w[0] = 6 or w[1] = 6)', 'answer prob_given(A, B, S)'), '2/11'),
    'B05': ('Find the signed integral from 0 to 1 of (2x-1)x^80(1-x)^80.',
            q('answer integral((2x - 1)*x^80*(1 - x)^80, x, 0, 1)'), '0',
            q('answer integral(abs((2x - 1)*x^80*(1 - x)^80), x, 0, 1)'), '1/(162*4^80)'),
}
CONTROLS = {  # id: (question, translation 1, translation 2, answer)
    'C01': ('How many integers x satisfy x^2<10?',
            q('var x in -10..10', 'given x^2 < 10', 'find n = count x', 'answer n'),
            q('answer count(x for x in -100..100 if x^2 < 10)'), '7'),
    'C02': ('Two independent uniform draws with replacement are made from cards labelled 1,2,3,4. What is the probability both draws are even?',
            q('S := tuples(1..4, 2)', 'A := list(w for w in S if mod(w[0], 2) = 0 and mod(w[1], 2) = 0)', 'answer prob_of(A, S)'),
            q('E := count(k for k in 1..4 if mod(k, 2) = 0)', 'answer (E/4)^2'), '1/4'),
}
SINGLES = {  # id: (what has no value, program)
    'A10': ('no least reading in 2 < x <= 5', q('var x in (2, inf)', 'given x <= 5', 'find m = min x', 'answer m')),
    'A12': ('no least value of e^x', q('var x in R', 'find m = min exp(x)', 'answer m')),
    'A25': ('the improper integral of 1/x over [-2, 2] diverges', q('answer integral(1/x, x, -2, 2)')),
    'A26': ('the improper integral of x/(x-1) over [0, 3] diverges', q('answer integral(x/(x - 1), x, 0, 3)')),
    'A27': ('the improper integral of tan x over [0, pi] diverges', q('answer integral(tan(x), x, 0, pi)')),
    'C04': ('the improper integral of 1/x over [-1, 1] diverges', q('answer integral(1/x, x, -1, 1)')),
}
LEFT_OUT = {'A03': 'uncountably many', 'A08': 'set of a', 'A09': 'set answers', 'A11': 'n over all positive integers',
            'A16': 'answer is a definition', 'A18': 'set of a', 'A19': 'diagram', 'A20': 'diagram', 'A21': 'diagram',
            'A24': 'presenter behaviour', 'A28': 'yes/no logic', 'A29': 'yes/no logic', 'A30': 'yes/no logic',
            'B01': 'modulus too large to count', 'B02': 'N^2 too large to count', 'B03': '100 unknowns', 'B04': '200 unknowns',
            'B06': 'measured apart (heavy)', 'B07': 'answer per range of a', 'B08': 'range of a', 'B09': 'formula only',
            'B10': 'formula only', 'C03': 'polynomial collection', 'C05': 'claim over all integers'}


def same(got, want):
    """'right' if the answer equals the hand-worked one, 'contains' if it is an enclosure holding it, else 'WRONG'."""
    from fractions import Fraction
    from mcp_claim import CORRECT, compare, span
    if compare(str(got), str(want))[0] == CORRECT or compare(str(want), str(got))[0] == CORRECT:
        return 'right'
    s = span(str(got))
    try:
        w = Fraction(eval(str(want).replace('^', '**'), {'__builtins__': {}}))  # hand-worked answers are plain arithmetic
    except Exception:
        return 'WRONG'
    return 'contains' if s and s[0] <= w <= s[1] else 'WRONG'


def main():
    out, bad = [], []
    t0 = time.time()
    for k, (question, p1, a1, p2, a2) in PAIRS.items():
        r = json.loads(mcp_server.cross_check_translations(p1, p2, question=question))
        ok1, ok2 = same(r['a']['answer'], a1), same(r['b']['answer'], a2)
        if 'WRONG' in (ok1, ok2):
            bad.append(k + ': a reading gives a wrong answer')
        caught = r['result'] != 'AGREE'
        out.append('%s pair     %-14s %-15s reading 1 %s (%s) reading 2 %s (%s)' % (
            k, r['result'], r['interpretation'].split(':')[0], ok1, r['a']['answer'], ok2, r['b']['answer']))
        if not caught:
            bad.append(k + ': two readings with different answers were called AGREE')
    for k, (question, p1, p2, a) in CONTROLS.items():
        r = json.loads(mcp_server.cross_check_translations(p1, p2, question=question))
        ok = r['result'] == 'AGREE' and same(r['answer'], a) != 'WRONG'
        out.append('%s control  %-14s %-15s answer %s %s' % (k, r['result'], r['interpretation'].split(':')[0], r.get('answer'), 'right' if ok else 'WRONG'))
        if not ok:
            bad.append(k + ': a clear question was not AGREE with the right answer')
    for k, (why, p) in SINGLES.items():
        r = mcp_server.rows(p, ())[0][0]
        answered = r.get('status') == 'ANSWERED'
        out.append('%s single   %-14s %s  (%s)' % (k, r.get('status'), 'FALSE ANSWER %s' % r.get('answer') if answered else 'no answer, right', why))
        if answered:
            bad.append(k + ': answered although ' + why)
    out.append('left out (cannot be written in .flk): ' + ', '.join('%s %s' % kv for kv in LEFT_OUT.items()))
    out.append('%d pairs, %d controls, %d singles in %.0f s; problems: %d' % (len(PAIRS), len(CONTROLS), len(SINGLES), time.time() - t0, len(bad)))
    out += ['PROBLEM ' + b for b in bad]
    print('\n'.join(out))
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
