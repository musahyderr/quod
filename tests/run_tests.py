"""Run every regression suite and compare with the expected results.

Usage: python -I -B tests/run_tests.py [smoke|compress|stdlib|compose|robust|guards|conventions|faults|explain|tools|warnings|isolation|slips|docs ...]
One process, one question at a time. Exit code 1 if anything differs.
Expected values are mathematical facts worked out by hand, not recorded engine output.
"""
import json
from fractions import Fraction as F
import math
import os
import re
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, 'tools'))
sys.path.insert(0, os.path.join(ROOT, 'bench'))
sys.path.insert(0, os.path.join(ROOT, 'tests'))
sys.setrecursionlimit(5000)
from strict_score import Interval, contains
from flint import arb, arb_series
from run import idle
from quod import program, solve
from quod import program
from quod.final_check import engine_view
from quod.program import parse_program


def run_question(q, shared=None):
    """The engine's tests judge the engine's own level; the final check has its own suite."""
    return engine_view(program.run_question(q, shared))


A = 'ANSWERED'
# Brackets for the positive roots in ec52, ec70 and ec76. Verify the signs
# in rational arithmetic before using them as reference enclosures.
def bracket(mid, f):
    a, b = F(mid) - F(1, 10**17), F(mid) + F(1, 10**17)
    if f(a) * f(b) >= 0:
        raise ValueError('invalid reference bracket')
    return Interval(a, b)


cubic = bracket('2.09455148154232659', lambda x: x**3 - 2*x - 5)
lehmer = bracket('1.17628081825991751', lambda x: x**10 + x**9 - x**7 - x**6 - x**5 - x**4 - x**3 + x + 1)
# Integral of x^x from 0 to 1, alternating with decreasing magnitudes.
partial = sum(F((-1)**(k+1), k**k) for k in range(1, 21))
sophomore = Interval(partial, partial + F(1, 21**21))
pi, euler, r3 = arb.pi(), arb(1).exp(), arb(3).sqrt()
EXPECT = {
    'smoke': {
        's1': (A, F(6508, 3465)), 's2': (A, F(4, 3)), 's3': (A, 2), 's4': (A, 'option', 4), 's5': (A, 1),
        's6': (A, -2), 's7': (A, 'option', 1), 's8': (A, 3), 's9': ('INCONCLUSIVE',), 's10': (A, 3), 's11': (A, 3),
        's12': (A, F(1, 4)), 's13': (A, pi ** 2), 's14': (A, 2 / euler), 's15': (A, 3)},
    'compress': {
        'c1': (A, 16), 'c2': (A, 15), 'c3': (A, [-r3, 0, r3]), 'c4': (A, 'option', 3),
        'c5': (A, [pi / 2, pi]), 'c6': (A, 1)},
    'stdlib': {
        'l1': (A, 5), 'l2': (A, 144), 'l3': (A, 'text', '[true, false, false]'), 'l4': (A, [4, r3])},
    # two building blocks per question; c3 is a known gap (it is refused, not wrong)
    'compose': {'c1': (A, 1033), 'c2': (A, 1), 'c3': ('INCONCLUSIVE',), 'c4': (A, 9), 'c5': (A, 5120), 'c6': (A, 1), 'c7': (A, 4), 'c8': (A, 3),
                'c9': (A, 6), 'c10': (A, F(3, 8)), 'c11': (A, 10), 'c12': (A, euler - 1),
                'c13': (A, 1.5 * pi), 'c14': (A, arb(0.25).exp()), 'c15': (A, (arb(2)/3).exp() + (arb(1)/3).exp() + euler), 'c16': ('INCONCLUSIVE',)},
    'singular': {
        'sg1': (A, [-1, 2, 2, -4]), 'sg2': (A, [0, 0]), 'sg3': (A, [4, -2], F(1, 10000)), 'sg4': (A, [1, 0, F(1, 2), 2]), 'sg5': (A, 0), 'sg6': (A, [1, 2]),
        'sg7': (A, sophomore), 'sg8': ('INCONCLUSIVE',), 'sg9': ('INCONCLUSIVE',), 'sg10': ('INCONCLUSIVE',), 'sg11': ('INCONCLUSIVE',), 'sg12': ('INCONCLUSIVE',), 'sg13': ('INCONCLUSIVE',), 'sg20': (A, 1/euler + arb(-1).ei()), 'sg14': (A, 0),
        'sg15': ('INCONCLUSIVE',), 'sg16': ('INCONCLUSIVE',), 'sg17': (A, F(9, 2)), 'sg18': ('INCONCLUSIVE',), 'sg19': (A, [-1, arb(2).log() / 2]),
        'ar1': (A, 4), 'ar2': (A, 0), 'ar3': (A, [F(1, 2), F(7, 2)]), 'ar4': (A, [0, 0, F(1, 6)]), 'ar5': (A, 12), 'ar6': (A, [F(1, 2), F(4, 3)]), 'ar7': (A, [0, F(5, 18)])},
    'gruntz': {
        'gz1': (A, [0, 1, 0]), 'gz2': (A, [arb(2).log(), -1]), 'gz3': ('INCONCLUSIVE',), 'gz4': (A, [1, 0, F(1, 2)]), 'gz5': (A, -1), 'gz6': (A, 1),
        'gz7': (A, 5), 'gz8': (A, 1), 'gz9': (A, [0, 0, 0]), 'gz10': (A, 0), 'gz11': ('INCONCLUSIVE',), 'gz12': ('INCONCLUSIVE',),
        'gz13': ('ERROR',), 'gz14': ('INCONCLUSIVE',), 'gz15': (A, [-1, 1]), 'gz16': (A, 'text', '0 (+/- 2.0e-323)'),
        'gz17': (A, [0, 0]), 'gz18': (A, 0), 'gz19': ('INCONCLUSIVE',), 'gz20': ('INCONCLUSIVE',), 'gz21': ('INCONCLUSIVE',), 'gz22': ('ERROR',), 'gz23': ('INCONCLUSIVE',), 'gz24': (A, 0)},
    'exactcore': {
        'ec1': (A, [3, 2, 0, 0]), 'ec2': (A, [2, 3, 2]), 'ec3': (A, [1, 0, 1]), 'ec4': (A, 4), 'ec5': (A, [3, 3, 1, 3]), 'ec6': (A, 0),
        'ec7': (A, [3, 2, 0, 1, 2]), 'ec8': (A, 3), 'ec9': (A, 2 * arb(2).sqrt()), 'ec10': (A, [1, 8, 1]),
        'ec11': (A, [0, 2, 0]), 'ec13': (A, [3, 0, 1]), 'ec14': (A, [0, 4, 0]), 'ec12': (A, [1, 2, 1]),
        **{'ec%d' % k: ('INCONCLUSIVE',) for k in range(20, 24)}, 'ec24': (A, 0), **{'ec%d' % k: ('ERROR',) for k in range(30, 44)},  # ec24: X06, a constant's certificate replays
        'ec44': ('INCONCLUSIVE',),
        'ec130': (A, 'text', 'true'), 'ec131': (A, 'text', '[false, true, false]'), 'ec132': (A, 'text', 'true'), 'ec133': ('INCONCLUSIVE',), 'ec134': (A, 'text', 'true'),
        'ec50': (A, [-2, F(1, 3)]), 'ec51': (A, [-arb(2).sqrt(), 0, arb(2).sqrt()]), 'ec52': (A, cubic), 'ec53': (A, [5, 3, 3]),
        'ec54': (A, [1, 2], F(1, 2)), 'ec55': (A, 2), 'ec56': (A, [3, 3]), 'ec60': ('INCONCLUSIVE',), 'ec61': ('INCONCLUSIVE',), 'ec62': ('ERROR',),
        'ec70': (A, lehmer), 'ec71': (A, [2, F(3, 2)]), 'ec72': (A, [1, 6, 12]), 'ec73': (A, [1, 2, 4, 1, 1, -2, 1]), 'ec74': (A, [-2, 0, 1]),
        'ec75': (A, [1, 3, 4, 7]), 'ec76': (A, [(1 + arb(5).sqrt()) / 2, lehmer]), 'ec77': (A, 'text', '[true, true, true, true]'),
        'ec80': ('INCONCLUSIVE',), 'ec81': ('INCONCLUSIVE',), 'ec82': ('INCONCLUSIVE',), 'ec83': ('ERROR',), 'ec84': (A, 3),
        'ec90': (A, euler), 'ec91': (A, [pi ** 2 / 6, pi / 4]), 'ec92': (A, [-arb_series([2, 1], prec=2).zeta()[1], euler / 2]), 'ec93': (A, 2 * arb(2).log()), 'ec94': (A, 1),
        **{'ec%d' % k: ('INCONCLUSIVE',) for k in range(100, 110)}, 'ec110': ('ERROR',),
        'ec116': (A, [-F(5, 16), 0, F(64, 25)]), **{'ec%d' % k: ('INCONCLUSIVE',) for k in (117, 118, 119, 120)}, 'ec121': (A, F(1, 4)),
        'ec122': (A, [2, 1]), 'ec123': (A, [1, 1]), 'ec124': ('ERROR',), 'ec125': (A, [0, arb(2).sqrt()]), 'ec126': (A, [3, 1])},
    'fartails': {'ft1': ('INCONCLUSIVE',), 'ft2': ('INCONCLUSIVE',), 'ft3': ('INCONCLUSIVE',), 'ft4': ('INCONCLUSIVE',),
                 'ft5': ('INCONCLUSIVE',), 'ft6': (A, 2), 'ft7': (A, 10**30), 'ft8': ('INCONCLUSIVE',), 'ft9': (A, 2)},
    'robust': {'r1': ('ERROR',), 'r2': (A, 3), 'r3': (A, 39), 'r4': (A, -6),
               'r5': (A, 1), 'r6': ('ERROR',), 'r7': (A, pi.sqrt() * arb(1.25).gamma() / (2 * arb(1.75).gamma())),
               'r8': (A, 0), 'r9': (A, 8), 'r10': (A, F(1, 4)), 'r11': (A, F(1, 4)), 'r12': (A, 122), 'r13': ('ERROR',),
               'r14': ('ERROR',), 'r15': (A, 2), 'r16': (A, 34), 'r17': ('ERROR',),
               'r18': (A, F(217, 36)), 'r19': ('INCONCLUSIVE',), 'r20': (A, 'option', 2), 'r21': (A, [0, 1]), 'r22': ('ERROR',),
               'r23': (A, 1), 'r24': (A, [-2]), 'r25': (A, [1, 1 + F(1, 2000000)]), 'r26': (A, 1),
               'r27': (A, [1, 3]), 'r28': ('ERROR',), 'r29': (A, [arb(2).sqrt(), 3]), 'r30': (A, [1, 3, 1, 3]), 'r31': (A, [1, 1]),
               'r32': (A, 2), 'r33': ('ERROR',), 'r34': (A, [3]), 'r35': ('ERROR',), 'r36': (A, 3), 'r37': (A, [1, 2]), 'r38': (A, [2]), 'r39': (A, [3]), 'r40': (A, 8), 'r41': (A, [F(101, 100)]), 'r42': ('INCONCLUSIVE',), 'r43': (A, 2), 'r44': (A, 8), 'r45': (A, 1), 'r46': (A, 2), 'r47': (A, 2), 'r48': (A, 1), 'r49': (A, 0), 'r50': (A, 1), 'r51': (A, 1), 'r52': (A, euler - 1), 'r53': (A, euler - arb(0.5).exp()), 'r54': (A, [arb(2).log()]),
               'r55': (A, 100 * (1 - arb(0.5).cos())), 'r56': (A, F(32, 5)), 'r57': (A, arb(2).log()), 'r58': ('INCONCLUSIVE',), 'r59': (A, 1), 'r60': (A, [pi / 6]), 'r61': (A, 1 - arb(3).cos()), 'r62': (A, 2 * arb(1).sinh()),
               'r63': (A, 7), 'r64': ('ERROR',), 'r65': ('ERROR',), 'r66': (A, 'option', 2), 'r67': ('ERROR',), 'r68': ('ERROR',), 'r69': ('ERROR',), 'r70': (A, 5), 'r71': (A, [3, -2, -3]), 'r72': ('ERROR',), 'r73': ('ERROR',), 'r74': ('INCONCLUSIVE',), 'r75': (A, [1, 2])},
    'bounds': {'b1': (A, 'text', 'true'), 'b2': (A, 'text', '[true, true, true, true, false, false, false]'), 'b3': (A, 'text', 'false'), 'b4': (A, 'text', 'true'),
               'b5': ('INCONCLUSIVE',), 'b6': (A, 'text', 'true'), 'b7': ('INCONCLUSIVE',), 'b8': (A, 'text', 'false'), 'b9': (A, 'text', 'true'), 'b10': (A, 'text', 'false'),
               'b11': (A, 'text', 'true'), 'b12': (A, 'text', 'true'), 'b13': (A, 'text', 'false'), 'b14': ('INCONCLUSIVE',)},
    'claims': {
        'af1': (A, 'text', '[true, true, true]'), 'af2': (A, 'text', '[true, true, true]'), 'af3': (A, 'text', '[true, true, true, true]'),
        'af4': (A, 'text', '[false, false, false, false]'), 'af5': ('INCONCLUSIVE',), 'af6': (A, 'text', '[true, true]'), 'af7': ('INCONCLUSIVE',),
        'af8': ('INCONCLUSIVE',), 'af9': (A, 'text', '[true, true]'), 'af10': ('INCONCLUSIVE',), 'af11': ('INCONCLUSIVE',), 'af12': ('INCONCLUSIVE',),
        'af13': (A, 'text', '[true, true, true, true]'), 'af14': ('ERROR',), 'af15': ('INCONCLUSIVE',), 'af16': (A, 'text', '[true, false, true, false]'), 'af17': ('INCONCLUSIVE',), 'af18': (A, 'text', '[true, true]'),
        'id1': (A, 'text', '[true, true, true, true]'), 'id2': (A, 'text', '[true, false, true, true, true]'), 'id3': ('INCONCLUSIVE',), 'id4': (A, 'text', '[true, true, true]'), 'id5': (A, 'text', '[true, true, false]'), 'id6': (A, 'text', '[false, false]'), 'id7': (A, 'text', 'false'), 'id7b': (A, 'text', 'false'), 'id8': (A, 'text', '[true, true, false]'), 'id9': (A, 'text', 'true'), 'id10': (A, 'text', '[true, true, true]'), 'id11': ('INCONCLUSIVE',), 'id12': (A, 'text', '[true, true, true, true]'),
        'sb1': (A, 'text', '[true, true, false, false]'), 'sb2': (A, 'text', '[true, false]'), 'sb3': (A, 'text', '[true, true, true]'), 'sb4': (A, 'text', '[true, false]'), 'sb5': ('INCONCLUSIVE',), 'sb6': ('ERROR',), 'sb7': (A, 'text', 'true'), 'sb8': ('ERROR',), 'sb9': (A, 'text', 'false'), 'sb10': ('INCONCLUSIVE',), 'sb11': (A, 'text', '[true, true]'),
        'te1': (A, 'text', '[true, true, true, true, true, true]'), 'te2': (A, 'text', '[false, false]'), 'te3': ('INCONCLUSIVE',), 'te4': (A, 'text', '[true, true, true, false]'), 'te5': (A, 'text', '[true, false]'), 'te6': (A, 'text', 'true'), 'te7': ('INCONCLUSIVE',), 'te8': ('ERROR',), 'te9': ('INCONCLUSIVE',),
        'cf1': (A, 'text', '[true, true, true, true]'), 'cf2': (A, 'text', '[false, false]'), 'cf3': ('INCONCLUSIVE',), 'cf4': (A, 'text', '[true, true, false]'), 'cf5': (A, 'text', 'false'), 'cf6': ('INCONCLUSIVE',), 'cf7': ('ERROR',), 'cf8': (A, 'text', '[true, true, false]'), 'cf9': ('INCONCLUSIVE',), 'pr1': (A, 'text', '[true, true, true]')},
    'derived': {'d1': (A, 9), 'd2': (A, 9), 'd3': (A, 9), 'd4': (A, 4), 'd5': (A, 4), 'd6': ('ERROR',), 'd7': (A, 9), 'd8': (A, 3), 'd9': (A, 15),
                'd10': (A, 2), 'd11': (A, 2), 'd12': ('ERROR',), 'd13': (A, 8)},
    'guards': {
        'gh1': ('INCONCLUSIVE',), 'gh2': ('INCONCLUSIVE',), 'gh3': (A, 1), 'g1': (A, 3), 'g2': (A, 'option', 2), 'g3': ('INCONCLUSIVE',), 'g4': (A, 4), 'g5': ('INCONCLUSIVE',),
        'g6': (A, 'option', 2), 'g6b': ('INCONCLUSIVE',), 'g7': ('ERROR',), 'g8': (A, 10), 'g9': ('INCONCLUSIVE',), 'g10': ('INCONCLUSIVE',),
        'g11': ('OUT_OF_BOUNDS',), 'g12': (A, F(1, 2)), 'g13': ('OUT_OF_BOUNDS',), 'g14': ('INCONCLUSIVE',),
        'g15': (A, 1), 'g16': ('OUT_OF_BOUNDS',), 'g17': (A, 'option', 1), 'g18': ('OUT_OF_BOUNDS',), 'g19': ('ERROR',),
        'g20': (A, 3), 'g21': (A, 4), 'g22': ('ERROR',), 'g23': (A, 3), 'g24': ('ERROR',), 'g25': (A, 4),
        'g26': (A, 25), 'g27': (A, 7), 'g28': (A, 3), 'g29': ('ERROR',), 'g30': (A, 5), 'g31': (A, 2)},
    'conventions': {
        'v1': (A, [1, 3]), 'v2': (A, [F(1, 2), F(1, 2)]), 'v3': (A, [F(5, 6), -F(1, 4), F(3, 4), F(2, 3), -F(1, 6)]), 'v4': (A, [-2, 3]),
        'v5': (A, [-2, F(1, 2)]), 'v6': (A, F(5, 4)), 'v7': (A, 'text', '[true, true, false]'), 'v8': (A, 'text', 'false'),
        'v9': (A, 'option', 2), 'v10': (A, 2), 'v11': ('ERROR',), 'v12': ('INCONCLUSIVE',)},
}
# extra facts: question -> (field path, expected)
FIELDS = {
    **{'sg%d' % k: [('level', 'BOUNDED')] for k in (1, 2, 3, 4, 5, 6, 7, 14, 17, 19, 20)}, **{'ar%d' % k: [('level', 'BOUNDED')] for k in (4, 5, 6, 7)},
    **{'d%d' % k: [('level', 'EXACT')] for k in (1, 5, 10)}, **{'d%d' % k: [('level', 'TESTED')] for k in (2, 3, 4, 7, 8, 11, 13)},
    **{'ec%d' % k: [('level', 'EXACT')] for k in (1, 2, 3, 4, 5, 10, 11, 12, 13, 14, 53, 71, 73, 74, 75, 77)}, **{'ec%d' % k: [('level', 'BOUNDED')] for k in (50, 51, 52, 55, 70, 76)}, 'ec6': [('level', 'EXHAUSTIVE')], 'ec122': [('level', 'EXHAUSTIVE')], 'ec123': [('level', 'EXACT')], 'ec126': [('level', 'EXACT')], 'ec125': [('level', 'TESTED')], 'ec8': [('level', 'EXHAUSTIVE')],
    'g2': [('reading', 'B')], 'g4': [('reading', 'B')], 'g17': [('reading', 'B')], 'g27': [('reading', 'B')],
    'g20': [('check.status', 'passed'), ('check.exact', True)], 'g21': [('check.status', 'none')],
    'g23': [('check.status', 'passed')], 'g22': [('check.status', 'failed')], 'g25': [('check.status', 'passed')],
    'g26': [('check.status', 'passed'), ('check.exact', True)], 'g28': [('check.status', 'passed'), ('check.points', 3)],
    'g29': [('check.status', 'failed')], 'g30': [('check.status', 'passed')], 'r6': [('refuted', True)],
    'r12': [('level', 'EXACT'), ('check.exact', True)], 'r13': [('refuted', True)], 'r14': [('refuted', True)],
    'r17': [('refuted', True)], 'r20': [('level', 'EXACT')], 'r22': [('refuted', True)], 'r28': [('refuted', True)], 'r33': [('refuted', True)], 'r35': [('refuted', True)], 'r36': [('level', 'TESTED')], 'g31': [('check.status', 'passed')], 'v9': [('reading', 'B')], 'v10': [('check.status', 'passed')],
    'v11': [('check.status', 'failed')],
}
FIELDS.update({'af%d' % k: [('level', 'EXACT')] for k in (1, 2, 3, 6, 9, 13)})  # a proof
FIELDS.update({'id%d' % k: [('level', 'EXACT')] for k in (1, 4, 10, 12)})
FIELDS.update({'id8': [('level', 'TESTED')], 'id9': [('level', 'TESTED')], 'id6': [('level', 'BOUNDED')]})
FIELDS.update({'sb1': [('level', 'BOUNDED')], 'sb3': [('level', 'TESTED')], 'sb7': [('level', 'EXACT')]})  # a limit is TESTED
FIELDS.update({'te1': [('level', 'EXACT')], 'te6': [('level', 'EXACT')]})
FIELDS.update({'cf1': [('level', 'EXACT')], 'cf2': [('level', 'BOUNDED')], 'cf4': [('level', 'BOUNDED')]})
FIELDS['af4'] = [('level', 'BOUNDED')]  # a counterexample by enclosures
BAD = []


def report(name, ok, why=''):
    print('%-4s %-28s %s' % ('ok' if ok else 'FAIL', name, '' if ok else why.encode('ascii', 'replace').decode()), flush=True)
    if not ok:
        BAD.append(name)


def matches(r, exp):
    if r['status'] != exp[0]:
        return False
    if exp[0] != A:
        return r['answer'] is None and r['option'] is None  # a refusal never carries an answer
    if exp[1] == 'option':
        return r['option'] == exp[2]
    if exp[1] == 'text':
        return r['answer'] == exp[2]
    # Singular integrals and root discs have wider certified radii. Keep
    # the original centre-accuracy requirement in addition to containment.
    cap = exp[2] if len(exp) == 3 else F(1, 10**6)
    return contains(exp[1], r['answer'], cap, sampled=r.get('level') == 'TESTED',
                    centre_cap=F(1, 10**6))


def expected(name, r):
    """Is r what the suite expects for this question?"""
    r = engine_view(r)
    ok = r['q'] in EXPECT[name] and matches(r, EXPECT[name][r['q']])
    for field, want in FIELDS.get(r['q'], []):
        v = r
        for part in field.split('.'):
            v = v.get(part) if isinstance(v, dict) else None
        ok = ok and v == want
    if r['status'] == A:
        ok = ok and r['check']['status'] in ('passed', 'none', 'undecided')
    return ok


def exactcore_tests():
    """The copy of the exact core is unchanged, its operators give the values worked out by hand, and they agree with
    polynomials built from known roots and with the interval engine at random rational points."""
    import hashlib
    import random
    from fractions import Fraction
    from quod import polys
    from quod.evaluate import Ev
    from quod.interval import I
    folder = os.path.join(ROOT, 'quod', 'exactcore')
    listed = dict(reversed(l.split()) for l in open(os.path.join(folder, 'PINNED.md'), encoding='utf-8') if re.match(r'[0-9a-f]{64}  ', l))
    names = [os.path.relpath(os.path.join(d, n), folder).replace(os.sep, '/') for d, _, ns in os.walk(folder) for n in ns if n.endswith(('.py', '.cpp', '.sh'))]
    there = {n: hashlib.sha256(open(os.path.join(folder, n), 'rb').read()).hexdigest() for n in names}
    report('exactcore copy unchanged', listed == there and len(there) == 19, str(sorted(set(listed.items()) ^ set(there.items()))))
    rnd, bad = random.Random(11), []
    q = lambda: Fraction(rnd.randint(-9, 9), rnd.randint(1, 5))
    for _ in range(25):
        roots = [q() for _ in range(rnd.randint(1, 4))]
        a, b = sorted((q(), q()))
        k = rnd.randint(0, 2)
        text = '*'.join('(x - (%s))' % r for r in roots) + '*(x^2 + %d)' % rnd.randint(1, 5) * k
        body = parse_program('question 1\nanswer %s\nend\n' % text)[1][0].answer
        r = one('question 1\nanswer [countroots({0}, x), countroots({0}, x, {1}, {2}), countroots_mult({0}, x, {1}, {2})]\nend\n'.format(text, a, b))
        inside = [t for t in roots if a <= t <= b]
        if r['answer'] != str([len(set(roots)), len(set(inside)), len(inside)]) or r['level'] != 'EXACT':
            bad.append((text, a, b, r['answer']))
        c, t = polys.coefficients(Ev(), body, 'x', {}), q()
        v = I.of(Ev(mode='interval').ev(body, {'x': I.of(t)}))
        w = sum(x * t ** n for n, x in enumerate(c))
        if not Fraction(v.lo) <= w <= Fraction(v.hi):
            bad.append((text, t, w))
    wrong = []
    for _ in range(25):  # two independent ways to add up; and the text for the core has the value of the term
        r, a, k0 = Fraction(rnd.choice([-3, -2, 1, 2, 3]), rnd.randint(4, 7)), [rnd.randint(-5, 5) for _ in range(3)], rnd.randint(0, 6)
        term = '((%d)*j^2 + (%d)*j - (%d))*(%s)^(j + %d) - (3j + 1)/(5^j*2)' % (*a, r, rnd.randint(-2, 2))
        got = one('question 1\nanswer abs(series({0}, j, {1}) - suminf({0}, j, {1})) < 1/10^9\nend\n'.format(term, k0))
        text = polys.term_text(Ev(), parse_program('question 1\nanswer %s\nend\n' % term)[1][0].answer, 'j')
        k = Fraction(k0 + rnd.randint(0, 5))
        value = eval(re.sub(r'\((-?\d+)/(\d+)\)', r'Fraction(\1, \2)', text).replace('^', '**'), {'k': k, 'Fraction': Fraction})
        if got['answer'] != 'true' or value != Ev().ev(parse_program('question 1\nanswer %s\nend\n' % term)[1][0].answer, {'j': k}):
            wrong.append((term, k0, got['answer'], got.get('detail'), text))
    report('series agrees with suminf', not wrong, str(wrong[:2]))
    from quod import isolate, pool
    import fingerprint
    path = os.path.join(ROOT, 'tests', 'exactcore.flk')
    qs = parse_program(open(path, encoding='utf-8').read(), 'exactcore.flk')[1]
    done = list(pool.run([(path, 0, qs[0], isolate.hard_limit(qs[0]))]))[0]
    needed = {'exactcore/check.py:check_certificate', 'exactcore/adapter.py:op_countroots'}
    report('exactcore certificates replayed, and part of the fingerprint', done.row['answer'] == '[3, 2, 0, 0]' and needed <= done.used
           and needed <= set(fingerprint.Engine(ROOT).functions), str(sorted(done.used))[:300])
    report('exactcore against known roots and intervals', not bad, str(bad[:2]))


def suite(name):
    path = os.path.join(ROOT, 'tests', name + '.flk')
    shared, qs = parse_program(open(path, encoding='utf-8').read(), name + '.flk')
    seen = set()
    for q in qs:
        seen.add(q.qid)
        r = run_question(q, shared)
        report(name + ' ' + q.qid, expected(name, r), json.dumps(r))
    for q in set(EXPECT[name]) - seen:
        report(name + ' ' + q, False, 'missing question')


def one(text):
    shared, qs = parse_program(text)
    return run_question(qs[0], shared)


def linalg_tests():
    """Certified linear algebra (quod/linalg.py): every flint result is re-checked; adversarial matrices."""
    import random
    from fractions import Fraction as F
    from quod import linalg

    def q(expr):
        return one('question f\nanswer %s\nend\n' % expr)

    def lit(m):
        return '[' + ', '.join(lit(x) if isinstance(x, list) else str(x) for x in m) + ']'

    def gives(name, expr, *want, level='EXACT'):
        r = q(expr)
        report('linalg ' + name, r['status'] == 'ANSWERED' and r['answer'] in want and r['level'] == level,
               '%s %s %s %s' % (r['status'], r.get('answer'), r.get('level'), r.get('detail')))

    def refuses(name, expr, word=''):
        r = q(expr)
        report('linalg ' + name, r['status'] != 'ANSWERED' and word in str(r.get('detail')),
               '%s %s %s' % (r['status'], r.get('answer'), r.get('detail')))

    rnd = random.Random(7)
    n = 14
    lo = [[1 if i == j else rnd.randint(-9, 9) if j < i else 0 for j in range(n)] for i in range(n)]
    up = [[i + 1 if i == j else rnd.randint(-9, 9) if j > i else 0 for j in range(n)] for i in range(n)]
    a = [[sum(lo[i][k] * up[k][j] for k in range(n)) for j in range(n)] for i in range(n)]
    x = [rnd.randint(-99, 99) for _ in range(n)]
    b = [sum(a[i][j] * x[j] for j in range(n)) for i in range(n)]
    gives('det 14x14', 'det(%s)' % lit(a), '87178291200')
    gives('linsolve 14x14', 'linsolve(%s, %s)' % (lit(a), lit(b)), lit(x))
    gives('inverse', 'inv(%s) * %s' % (lit(a), lit(b)), lit(x))
    sing = a[:-1] + [[a[0][j] + a[1][j] for j in range(n)]]
    gives('singular det', 'det(%s)' % lit(sing), '0')
    gives('rank deficient', 'rank(%s)' % lit(sing), str(n - 1))
    refuses('inconsistent', 'linsolve(%s, %s)' % (lit(sing), lit(b[:-1] + [b[0] + b[1] + 1])), 'singular')
    refuses('infinitely many', 'linsolve(%s, %s)' % (lit(sing), lit(b[:-1] + [b[0] + b[1]])), 'singular')
    refuses('singular inverse', 'inv([[1, 2], [2, 4]])')
    gives('near-singular', 'det([[1, 1, 0, 0], [1, 1 + 1/10^30, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1]])', '1/' + str(10 ** 30))
    gives('near-singular solve', 'linsolve([[1, 1], [1, 1 + 1/10^30]], [2, 2 + 1/10^30])', '[1, 1]')
    gives('nullspace', 'nullspace([[1, 2, 3], [2, 4, 6]])', '[[-2, 1, 0], [-3, 0, 1]]')
    gives('nullspace trivial', 'len(nullspace([[1, 0], [0, 1]]))', '0')
    gives('eig rational', 'eigenvalues([[2, 1], [1, 2]])', '[1, 3]')
    gives('eig repeated', 'eigenvalues([[2, 1], [0, 2]])', '[2, 2]')
    gives('eig repeated 3', 'eigenvalues([[3, 1, 0], [0, 3, 0], [0, 0, -1]])', '[-1, 3, 3]')
    r = q('eigenvalues([[1, 1], [1, 0]])')
    report('linalg eig irrational', r['status'] == 'ANSWERED' and r['level'] == 'BOUNDED'
           and contains([(1-math.sqrt(5))/2, (1+math.sqrt(5))/2], r['answer'], F(1, 10**10)), str(r))
    gives('eig near-repeated', 'eigenvalues([[1, 1], [2/10^20, 1]])[0] < 1', 'true', 'True', level='BOUNDED')
    r = q('im(eigenvalues([[0, -1], [1, 0]])[0])')
    report('linalg eig complex', r['status'] == 'ANSWERED' and contains(-1, r['answer']), str(r))
    refuses('eig non-square', 'eigenvalues([[1, 2]])')
    refuses('eig symbolic', 'eigenvalues([[sqrt(2), 0], [0, 1]])')
    r = one('question f\nf(x) := linsolve([[1, -6], [-6, 1]], [1/x, x])[0]\nanswer limit(x*f(x), x, 0)\nend\n')
    report('linalg limit through linsolve', r['status'] == 'ANSWERED' and contains(F(-1, 35), r['answer'], F(1, 10**9)), str(r))

    r = one('question f\nD(x) := det([[1 + sin(x)/x, 1], [1, sin(x)/x]])\nanswer limit(D(x), x, 0)\nend\n')
    report('linalg limit through det', r['status'] == 'ANSWERED' and contains(1, r['answer']), str(r))

    head = 'question f\nf(x) := linsolve([[1, -6], [-6, 1]], [35/(3x) - 5/2, 35x/3 - 5/2])[0]\nc := limit(x*f(x), x, 0)\n'
    r = one(head + 'answer -1/c + 2*limit(f(x) - c/x, x, 0)\nend\n')
    report('linalg nested limit exact', r['status'] == 'ANSWERED' and contains(4, r['answer']), str(r))
    for name, body in (('pole', 'f(x)'), ('wrong constant', 'f(x) - c/(2x)')):
        r = one(head + 'answer limit(%s, x, 0)\nend\n' % body)
        report('linalg no limit: ' + name, r['status'] != 'ANSWERED', str(r))

    P = 2 ** 61 - 1
    gives('det divisible by the check prime', 'linsolve([[%d, 0], [0, 1/3]], [%d, 1])' % (P, 2 * P), '[2, 3]')
    report('linalg proof of non-singularity', linalg._nonsingular([[F(P), F(0)], [F(0), F(1)]])
           and not linalg._nonsingular([[F(1, 7), F(2, 7)], [F(1), F(2)]]))

    m = [[F(2), F(1)], [F(1), F(1)]]
    if linalg.flint is None:
        report('linalg flint present', False, 'python-flint is not importable by this Python')
        return
    # a wrong result from the library must be caught by the re-check
    good = linalg._flint_det, linalg._flint_solve, linalg._flint_nullspace
    linalg._flint_det = lambda a: F(2)
    linalg._flint_solve = lambda a, b: [[F(1)], [F(1)]]
    linalg._flint_nullspace = lambda a: [[F(1), F(1)]]
    try:
        for name, call in (('det', lambda: linalg.det(m)), ('solve', lambda: linalg.solve(m, [[F(1)], [F(0)]])),
                           ('nullspace', lambda: linalg.nullspace(m))):
            try:
                call()
                report('linalg fault ' + name, False, 'a wrong result passed')
            except linalg.CheckFailed:
                report('linalg fault ' + name, True)
    finally:
        linalg._flint_det, linalg._flint_solve, linalg._flint_nullspace = good
    save, linalg.flint = linalg.flint, None
    try:
        refuses('eig without flint', 'eigenvalues([[2, 1], [1, 2]])', 'python-flint')
        gives('det without flint', 'det([[1, 2], [3, 4]])', '-2')
        gives('linsolve without flint', 'linsolve([[2, 1], [1, 1]], [3, 2])', '[1, 1]')
    finally:
        linalg.flint = save


def rounding():
    """The fast outward step must never be tighter than the n single steps it replaces, and powers
    must still enclose the exact value."""
    from fractions import Fraction
    from quod.interval import _step, I
    ok = True
    for x in (1.0, -1.0, 0.1, 1.9999999999999998, -2.0000000000000004, 1e-310, 0.0, 3e200, 1 / 3):
        for n in (17, 100, 3000):
            for d in (math.inf, -math.inf):
                y = x
                for _ in range(n):
                    y = math.nextafter(y, d)
                z = _step(x, d, n)
                ok = ok and (z >= y if d > 0 else z <= y)
    report('rounding outward', ok)
    big = I(7.0).ipow(400)  # overflows a double: the lower end must still be below 7^400, and finite
    report('rounding overflow', big.hi == math.inf and math.isfinite(big.lo) and big.lo > 0 and Fraction(big.lo) <= 7 ** 400, repr(big))
    p, q = I(0.7).ipow(500), Fraction(0.7) ** 500
    report('rounding power', Fraction(p.lo) <= q <= Fraction(p.hi) and p.width < 1e-10 * p.hi, repr(p))


def faults():
    """Fault injection: damage the engine's result on purpose; the re-check must refuse it."""
    from quod.interval import I
    linear = 'question f\nvar x in [0, 10]\ngiven 2x = 6\nfind v = value x\nanswer v\ninteger\nend\n'
    r = one(linear)
    report('faults healthy engine', r['answer'] == '3' and r['check']['status'] == 'passed', json.dumps(r))

    class Surprise(Exception):
        pass

    def broken(self, target):
        raise Surprise('not foreseen')
    values = solve.Solver.values
    solve.Solver.values = broken
    try:
        r = one(linear)
    except Surprise:
        r = {'status': 'CRASH', 'answer': None}
    finally:
        solve.Solver.values = values
    report('faults unforeseen exception', r['status'] == 'ERROR' and r['answer'] is None, json.dumps(r))

    values = solve.Solver.values
    solve.Solver.values = lambda self, target: [I(4.0) for _ in values(self, target)]
    try:
        r = one(linear)
    finally:
        solve.Solver.values = values
    report('faults wrong value', r['status'] == 'ERROR' and r['answer'] is None and r['check']['status'] == 'failed', json.dumps(r))

    init = solve.Solver.__init__

    def twisted(self, mk, variables, givens):  # the solver silently works on another equation
        from quod.parse import parse_expr
        init(self, mk, variables, [parse_expr('2*x = 8')])
    solve.Solver.__init__ = twisted
    try:
        r = one(linear)
    finally:
        solve.Solver.__init__ = init
    report('faults wrong equation', r['status'] == 'ERROR' and r['check']['status'] == 'failed', json.dumps(r))

    optimum = solve.Solver.optimum

    def low(self, target, which):
        optimum(self, target, which)
        return I(3.0)
    peak = 'question f\nvar x in [0, 5]\nfind m = max x*(4 - x)\nanswer m\ninteger\nend\n'
    solve.Solver.optimum = low
    try:
        r = one(peak)
    finally:
        solve.Solver.optimum = optimum
    report('faults maximum too low', r['status'] == 'ERROR' and r['check']['status'] == 'failed', json.dumps(r))


CLAIMS_READ = [('antiderivative(x^2/2, x, x, 0, inf)', 'the derivative of x^2/2 is x for every x with 0 < x < inf'),
               ('identity(tan(x)*cos(x), sin(x), x, 0, 1)', 'is equal to sin(x) for every x with 0 < x < 1'), ('substitution(x^2, integral(2x, x, 0, 1), integral(1, t, 0, 1))', 'turns the integral of 2*x dx from 0 to 1 into the integral of 1 dt from 0 to 1'),
               ('telescope(k^2, 2k + 1, k)', 'minus the same at k is 2*k + 1 for every whole number k >= 1'),
               ('closed_form(sqrt(2), 7/5, 1/10)', 'is within 1/10 of 7/5'), ('closed_form(sqrt(4), 2)', 'is exactly 2'),
               ('identity(x + y = y + x, x, y)', 'holds for every x and y')]


def explain_tests():
    import explain
    for claim, piece in CLAIMS_READ:
        text = explain.explain_text('question 1\nanswer %s\nend\n' % claim)
        report('explain %s' % claim[:20], piece in text, text)
    prog = '\n'.join([
        'question 7', 'note reading: larger means larger area', 'expect probability', 'var x, y in (0, inf)', 'var k in 1..9',
        'given dist([x, y], [1, 2]) = 5 and x != y', 'reading A: given k > 2', 'reading B: given k >= 2',
        'find v = max x + k', 'check ANS > 1', 'answer sum(j^2 for j in 1..4 if j != 2) + integral(x, x, 0, 1)',
        'options 1 | sqrt(2) | 3 | 4', 'end', ''])
    text = explain.explain_text(prog)
    for piece in ['larger means larger area', 'must be a probability', 'x and y are real numbers greater than 0',
                  'k is a whole number from 1 to 9', 'the distance between [x, y] and [1, 2] equals 5', 'x is not equal to y',
                  'Reading A', 'k is greater than 2', 'Reading B', 'k is at least 2', 'the largest possible value of x + k',
                  'Check afterwards', 'the sum of j^2 for j from 1 to 4, where j is not equal to 2',
                  'the integral of x dx from 0 to 1', '(2) the square root of 2']:
        report('explain ' + piece[:20], piece in text, text)
    text = explain.explain_text('question 1\nm := 2\npick (OPT[0] = 1) = (m > 0)\noptions [1] | [0]\nend\n')
    report('explain truth values', '(OPT[1st] equals 1) exactly when (m is greater than 0)' in text, text)
    questions = '# Paper\n\n## Question 7 (multiple choice)\n\nFind <b> the $\\frac{1}{2}$ thing.\n\n(1) 1\n(2) 2\n\n## Question 8 (numerical)\n\nUnmatched one.\n'
    with tempfile.TemporaryDirectory() as d:
        qp, fp, out = (os.path.join(d, n) for n in ('P.md', 'P.flk', 'P.html'))
        open(qp, 'w', encoding='utf-8').write(questions)
        open(fp, 'w', encoding='utf-8').write(prog)
        n = explain.compare(qp, fp, out)
        page = open(out, encoding='utf-8').read()
    report('explain compare count', n == 2, str(n))
    report('explain compare text', '\\frac{1}{2}' in page and 'the largest possible value of' in page, page)
    report('explain compare escapes', '&lt;b&gt;' in page and '<b> the' not in page, page)
    report('explain compare missing', 'NOT TRANSLATED' in page, page)
    restate_tests()


def restate_tests():
    """The plain-words restatement that run.py prints from the parsed program."""
    import explain
    from quod.program import parse_program

    def said(text, qid=None):
        shared, qs = parse_program(text)
        return {q.qid: explain.restate(q, shared) for q in qs}
    base = 'm := 3\nunused := 9\nquestion 1\nvar x in (0, inf)\ngiven x^2 = m^2\nfind v = value x\nanswer v\noptions 3 | -3\nend\n'
    good, sign = said(base)['1'], said(base.replace('(0, inf)', '(-inf, 0)'))['1']
    report('restate', good == ['Unknowns: x is a real number greater than 0', 'Given: x^2 equals m^2', 'With: m = 3',
                              'Find: v = the value of x (the same for every solution); answer v', 'Options: (1) 3   (2) -3'], str(good))
    report('restate shows a wrong domain', sign[0] == 'Unknowns: x is a real number less than 0' and sign[1:] == good[1:], str(sign))
    report('restate shows a wrong sign', 'x^2 equals -m^2' in said(base.replace('= m^2', '= -m^2'))['1'][1], '')
    for name in ('tests/smoke.flk', 'tests/conventions.flk'):
        text = open(os.path.join(ROOT, name), encoding='utf-8').read()
        out = said(text)
        bad = {k: v for k, v in out.items() if not 1 <= len(v) <= 6 or any('cannot be read' in x for x in v)}
        report('restate %s' % name, out and not bad and out == said(text), str(bad)[:400])
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, 'q.flk')
        open(p, 'w', encoding='utf-8').write(base)
        r = subprocess.run([sys.executable, '-I', '-B', os.path.join(ROOT, 'run.py'), '--restate', p], capture_output=True, text=True)
        row = json.loads(r.stdout.splitlines()[-1])
        report('run.py --restate', row.get('restated') == good and '  Given: x^2 equals m^2' in r.stderr and row['answer'] == '1', r.stdout + r.stderr)


def tools_tests():
    """The translator brief links the rulebook."""
    brief = open(os.path.join(ROOT, 'docs', 'TRANSLATOR_BRIEF.md'), encoding='utf-8').read()
    report('tools brief links rulebook', 'docs/CONVENTIONS.md' in brief)
    same = open(os.path.join(ROOT, 'docs', 'LANGUAGE.md'), 'rb').read() == open(os.path.join(ROOT, 'quod', 'LANGUAGE.md'), 'rb').read()
    report('tools installed copy quod/LANGUAGE.md equals docs/LANGUAGE.md', same)
    shipped = [os.path.join(ROOT, f) for f in ('run.py', 'mcp_server.py', 'mcp_claim.py', 'mcp_typed.py', 'mcp_warm.py')] + [os.path.join(d, f) for d, _, fs in os.walk(os.path.join(ROOT, 'quod')) for f in fs if f.endswith('.py')]
    leaks = [p for p in shipped if re.search(r'^\s*(from|import) tools\b', open(p, encoding='utf-8').read(), re.M)]
    report('tools installed files never import tools/ (pip install . leaves it out)', not leaks, str(leaks))
    docs_tests()


def warning_tests():
    """A note that settles an unclear phrase without `reading A:/B:` must be flagged, and only that."""
    import contextlib
    import io
    import agree
    import explain
    base = 'question 1\n%s\nanswer count(n for n in 1..10)\ninteger\nend\n'
    loud = {
        # the note of try 6 Q25, word for word: it cost the only wrong answer
        'try6 q25': 'note reading: "not divisible by 4 and 9" = divisible by neither, parallel to "divisible by 2 and 3"',
        'other reading': 'note reading: both ends included; the other reading leaves them out',
        'could mean': 'note the phrase could also mean the open interval',
        'ambiguous': 'note this is ambiguous, ends included',
        'rather than': 'note reading: sample variance rather than population variance',
        'always both': 'note reading: C42, "not divisible by 4 and 9" = by neither',
    }
    quiet = {
        'cited': 'note reading: C7, "larger portion" = larger area',
        'plain': 'note reading: alpha and beta by the quadratic formula; checked against the equation',
        'engine remark': 'note for x > 1/3 the powers are joined into one, to avoid overflow',
        'other end': 'note B is the other end, because M is the midpoint of AB',
        'no note': 'expect nonnegative',
    }
    for name, line in loud.items():
        r = one(base % line)
        report('warnings on ' + name, len(r.get('warnings', [])) == 1 and r['status'] == 'ANSWERED' and r['answer'] == '10', json.dumps(r))
    for name, line in quiet.items():
        r = one(base % line)
        report('warnings off ' + name, 'warnings' not in r, json.dumps(r))
    r = one(base % 'reading A: note "between" includes both ends\nreading B: note "between" excludes the ends')
    report('warnings off both readings', 'warnings' not in r and r['status'] == 'ANSWERED', json.dumps(r))
    r = one('question 1\nnote reading: "x" = y\nanswer nonsense_name\nend\n')
    report('warnings on failed question', len(r.get('warnings', [])) == 1 and r['status'] == 'ERROR', json.dumps(r))
    prog = base % loud['try6 q25']
    report('warnings in read-back', 'WARNING' in explain.explain_text(prog))
    with tempfile.TemporaryDirectory() as d:
        a, b, q, out = (os.path.join(d, n) for n in ('a.flk', 'b.flk', 'q.md', 'o.html'))
        for f in (a, b):
            open(f, 'w', encoding='utf-8').write(prog)
        open(q, 'w', encoding='utf-8').write('# P\n\n## Question 1 (numerical)\n\nCount.\n')
        explain.compare(q, a, out)
        page = open(out, encoding='utf-8').read()
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            got = agree.main([a, b])
    report('warnings in comparison page', 'WARNING' in page, page)
    report('warnings in agreement', 'WARNING' in buf.getvalue() and got['1']['verdict'] == 'ACCEPTED', buf.getvalue())


def limits_tests():
    """An answer that used more than half its time limit depends on how warm the laptop is: it says so."""
    text = 'question f\nvar x in [0, 10]\ngiven 2x = 6\nfind v = value x\nanswer v\nend\n'
    report('limits quick answer', 'near_limit' not in one(text))
    values, save = solve.Solver.values, program.TIME_LIMIT

    def slow(self, target):
        import time
        time.sleep(0.6)
        return values(self, target)
    solve.Solver.values, program.TIME_LIMIT = slow, 1.0
    try:
        r = one(text)
    finally:
        solve.Solver.values, program.TIME_LIMIT = values, save
    report('limits late answer', r['status'] == A and r.get('near_limit') is True, json.dumps(r))


def isolation_tests():
    """A question that crashes, hangs or fills the memory costs itself only, and is never an answer."""
    from quod import isolate
    path = os.path.join(ROOT, 'tests', 'isolation.flk')
    worker = os.path.join(ROOT, 'tests', 'faulty_worker.py')
    rows = {r['q']: r for r in isolate.run_file(path, worker=worker, hard=4, memory_mb=300)}
    report('isolation all questions reported', list(rows) == ['1', 'crash', '3', 'hang', '5', 'memory', '7'], str(list(rows)))
    good = {'1': '2', '3': '3', '5': '5', '7': '7'}
    report('isolation others answered', all(rows[q]['status'] == A and rows[q]['answer'] == a for q, a in good.items()), json.dumps(rows))
    for q, status, cause in (('crash', 'CRASHED', 'process died'), ('hang', 'TIMEOUT', '4 s'), ('memory', 'OUT_OF_MEMORY', '300 MB')):
        r = rows[q]
        report('isolation ' + q, r['status'] == status and r['answer'] is None and r['option'] is None and cause in r['detail'], json.dumps(r))
    shared, qs = parse_program(open(path, encoding='utf-8').read(), 'isolation.flk')
    plain = run_question(qs[4], shared)
    report('isolation same result', {k: v for k, v in plain.items() if k != 'time'} == {k: v for k, v in rows['5'].items() if k != 'time'}, json.dumps([plain, rows['5']]))
    # memory running out must never be swallowed by a handler that carries on with a guess
    for name in sorted(os.listdir(os.path.join(ROOT, 'quod'))):
        if name.endswith('.py') and name != 'isolate.py':
            lines = open(os.path.join(ROOT, 'quod', name), encoding='utf-8').read().split('\n')
            loose = [i + 1 for i, l in enumerate(lines) if l.strip() == 'except Exception:' and lines[i - 1].strip() != 'raise']
            report('isolation handlers ' + name, not loose, 'lines %s' % loose)


def cppcheck_tests():
    """The optional second check by the C++ checker: a genuine certificate passes both, a tampered one is refused,
    an unsupported kind keeps the Python verdict, and a missing WSL is a note, never a failure."""
    import copy
    import time
    from quod import cppcheck, polys
    from quod.parse import parse_expr
    from quod.evaluate import Ev, Inconclusive
    from quod.exactcore import adapter
    good = adapter.call('countroots', [-2, 0, 1])['certificate']
    bad = copy.deepcopy(good)
    bad['count'], bad['counts'] = 3, [3]
    if not cppcheck.available():
        report('cppcheck toolchain absent: skipped with a note', cppcheck.second(good) is None and cppcheck.NOTES, str(cppcheck.NOTES))
    else:
        report('cppcheck genuine certificate accepted', cppcheck.second(good) is None and 'C++: ACCEPT' in cppcheck.NOTES, str(cppcheck.NOTES))
        why = cppcheck.second(bad)
        report('cppcheck tampered certificate refused', why is not None and why.startswith('C++ checker: REJECT'), str(why))
        bundle = adapter.call('realroots', [-2, 0, 1])['certificate']
        report('cppcheck bundle replayed part by part', cppcheck.second(bundle) is None, str(cppcheck.NOTES))
        cppcheck.NOTES.clear()
        mahler = adapter.call('mahler', [1, 1, 0, -1, -1, -1, -1, -1, 0, 1, 1])['certificate']
        report('cppcheck unsupported kind keeps the Python verdict', cppcheck.second(mahler) is None and 'C++: unsupported kind' in cppcheck.NOTES, str(cppcheck.NOTES))
        old, was = adapter.call, os.environ.get('FLK_CPPCHECK')
        adapter.call = lambda name, *a, **k: {'level': 'EXACT', 'value': 3, 'reason': None, 'certificate': bad}
        os.environ['FLK_CPPCHECK'] = '1'
        try:
            polys.run(Ev(), 'countroots', [parse_expr('x^2 - 2'), ('name', 'x')], {})
            got = 'answered'
        except Inconclusive as e:
            got = str(e)
        finally:
            adapter.call = old
            os.environ.pop('FLK_CPPCHECK') if was is None else os.environ.__setitem__('FLK_CPPCHECK', was)
        report('cppcheck REJECT turns the answer into a refusal', 'C++ checker: REJECT' in got, got)
    keep = cppcheck.WSL, cppcheck.COMPILER  # Windows looks for WSL, Linux and macOS for the compiler
    cppcheck.WSL, cppcheck.COMPILER, cppcheck.NOTES[:] = 'no-such-wsl-here.exe', 'no-such-compiler-here', []
    t0 = time.time()
    try:
        cppcheck.reset()
        ok = cppcheck.second(good) is None and any('skipped' in n for n in cppcheck.NOTES) and time.time() - t0 < 2
    finally:
        cppcheck.WSL, cppcheck.COMPILER = keep
        cppcheck.reset()
    report('cppcheck absent WSL or compiler: skipped quickly with a note', ok, str(cppcheck.NOTES))


def speed_tests():
    """Speedups that must not change a single bit: I.of on ints and Fractions gives the enclosure of the plain
    reference (Fraction(float(q)) compared with q), on random, halfway, huge, tiny and overflowing values."""
    import random
    from fractions import Fraction
    from quod import interval
    from quod.interval import I

    def ref(q):
        q = Fraction(q)
        try:
            f = float(q)
        except OverflowError:
            return (-math.inf, -1e308) if q < 0 else (1e308, math.inf)
        if Fraction(f) == q:
            return f, f
        return (interval._dn(f), f) if Fraction(f) > q else (f, interval._up(f))
    rnd, vals = random.Random(5), [0, 1, -1, 2 ** 53 + 1, -(2 ** 53 + 1), 10 ** 400, -10 ** 400, Fraction(1, 3), Fraction(-1, 3),
                                   Fraction(1, 10 ** 400), Fraction(-1, 10 ** 400), Fraction(2 ** 54 + 1, 2), Fraction(10 ** 309, 7),
                                   Fraction(1, 2 ** 1074), Fraction(1, 2 ** 1080), Fraction(3, 2 ** 1076), Fraction(2 ** 1024 - 1)]
    for _ in range(20000):
        k = rnd.randint(0, 3)
        n = rnd.randint(-10 ** rnd.randint(1, 30), 10 ** rnd.randint(1, 30))
        vals.append(n if k == 0 else Fraction(n, rnd.randint(1, 10 ** rnd.randint(1, 30))) if k == 1 else
                    Fraction(rnd.getrandbits(60) * rnd.choice((1, -1)), 2 ** rnd.randint(0, 1100)) if k == 2 else Fraction(rnd.random()) + Fraction(1, 10 ** 20))
    bad = [v for v in vals if (lambda i: (i.lo, i.hi))(I.of(v)) != ref(v) or math.copysign(1, I.of(v).lo) != math.copysign(1, ref(v)[0])]
    report('speed I.of equals the reference enclosure bit for bit', not bad, str(bad[:3]))

    def step(x, d, n):  # the old _step, unchanged
        if n > 16 and math.isfinite(x):
            y = x + math.copysign(n * (abs(x) * 2.0 ** -51 + 5e-324), d)
            return math.nextafter(math.nextafter(y, d), d)
        if math.isnan(x):
            return -math.inf if d < 0 else math.inf
        if n > 16:
            return x if (x > 0) == (d > 0) else math.copysign(1e308, x)
        for _ in range(n):
            x = math.nextafter(x, d)
        return x

    def mul(s, o):  # the old I.__mul__ on two intervals
        ps = []
        for a in (s.lo, s.hi):
            for b in (o.lo, o.hi):
                ps.append(0.0 if (a == 0 and math.isinf(b)) or (b == 0 and math.isinf(a)) else a * b)
        return step(min(ps), -math.inf, 1), step(max(ps), math.inf, 1)
    bits = lambda x: (math.copysign(1, x), x) if x == x else ('nan',)
    special = [0.0, -0.0, 5e-324, -5e-324, 1e308, -1e308, math.inf, -math.inf, 1.0, -1.0, 2.2250738585072014e-308, float('nan')]
    xs = special + [rnd.choice((1, -1)) * rnd.random() * 10.0 ** rnd.randint(-320, 308) for _ in range(20000)]
    bad = [(x, n) for x in xs for n in (1, 2, 17) if bits(interval._dn(x, n)) != bits(step(x, -math.inf, n)) or bits(interval._up(x, n)) != bits(step(x, math.inf, n))]
    report('speed _dn and _up equal the old rounding bit for bit', not bad, str(bad[:3]))
    ends = special[:-1] + [rnd.choice((1, -1)) * rnd.random() * 10.0 ** rnd.randint(-200, 200) for _ in range(3000)]
    pairs = [sorted((rnd.choice(ends), rnd.choice(ends))) for _ in range(40000)]
    bad = []
    for k in range(0, len(pairs) - 1, 2):
        s, o = I(*pairs[k]), I(*pairs[k + 1])
        got = s * o
        if (bits(got.lo), bits(got.hi)) != tuple(map(bits, mul(s, o))):
            bad.append((pairs[k], pairs[k + 1]))
    report('speed interval product equals the old one bit for bit', not bad, str(bad[:3]))


def docs_tests():
    """Translators copy the examples, so every example is a complete program that runs."""
    import re
    for name in ('LANGUAGE', 'VOCABULARY', 'TRANSLATOR_BRIEF'):
        text = open(os.path.join(ROOT, 'docs', name + '.md'), encoding='utf-8').read()
        blocks = re.findall(r'(?ms)^```\w*\n(.*?)^```', text)
        report('docs %s has an example' % name, bool(blocks))
        if name == 'VOCABULARY':  # review of c991dec: the generated list left out quantified finds
            report('docs VOCABULARY lists find forall and exists', 'forall|exists' in text)
        for k, b in enumerate(blocks, 1):
            try:
                shared, qs = parse_program(b, name)
                got = [run_question(q, shared) for q in qs]
            except program.FlkError as e:
                qs, got = [], str(e)
            report('docs %s example %d' % (name, k), bool(qs) and all(r['status'] == A or 'readings' in r for r in got), repr((b, got)))


# probes of bench/soundness.flk that are left to bench/soundness.py
SLOW_PROBES = {'p18', 'p19', 'p21', 'm4', 'm6', 'm23', 'i4', 'i5', 'i7', 'i16',
        'a2', 'b1', 'b8', 'b10', 'w7',
        'x2', 'x6', 'x7', 'x9', 'x27', 'x29', 'x30', 'x31', 'x40', 'q8', 'q9', 'v21'}
GAPS = {'p7', 'p8', 'p9', 'p10', 'p11', 'p20', 'm21', 'm22', 'i17', 'i18', 'i22',
        'i6', 'k19', 'k28', 'k30', 'k49', 'k50',
        'z23', 'z24', 'o2', 'pd17', 'pd36', 'er28', 'er30', 'er31', 'er32', 'sw22'}  # refused, although a value exists
TRUE = {}  # question -> its true value


def sound(r):
    """Is a probe of bench/soundness.flk answered rightly, or refused where it should be or is known to be?"""
    import soundness
    if not TRUE:
        TRUE.update(soundness.keys(os.path.join(ROOT, 'bench', 'soundness.flk')))
    key = TRUE[r['q']]
    return soundness.verdict(key, r) == ('refused' if key.truth == 'REFUSE' or r['q'] in GAPS else 'right')


def soundness_tests():
    """bench/soundness.flk: no wrong answer and no false 'no solution'. The slow probes are left to bench/soundness.py."""
    text = open(os.path.join(ROOT, 'bench', 'soundness.flk'), encoding='utf-8').read()
    shared, qs = parse_program(text, 'soundness.flk')
    for q in qs:
        if q.qid not in SLOW_PROBES:
            r = program.run_question(q, shared)
            report('soundness ' + q.qid, sound(r), json.dumps(r))
    sums_tests()


def ends_tests():
    """Integrals with singular ends against closed forms: random exponents. A divergent one has at most a bound on one side."""
    import random
    from fractions import Fraction
    from quod.evaluate import Ev, Inconclusive
    from quod.interval import I
    from quod.parse import parse_expr
    rnd, g = random.Random(5), math.gamma
    cases = []
    for _ in range(10):
        a, m = Fraction(rnd.randint(-11, 6), rnd.randint(2, 7)), rnd.randint(0, 3)
        cases.append(('x^(%s)*ln(x)^%d' % (a, m) if m else 'x^(%s)' % a, '0', '1', (-1) ** m * math.factorial(m) / float(a + 1) ** (m + 1) if a > -1 else None))
        a, b = Fraction(rnd.randint(-7, 3), rnd.randint(2, 6)), Fraction(rnd.randint(-7, 3), rnd.randint(2, 6))
        cases.append(('x^(%s)*(1 - x)^(%s)' % (a, b), '0', '1', g(a + 1) * g(b + 1) / g(a + b + 2) if min(a, b) > -1 else None))
        a, c = Fraction(rnd.randint(-5, 5), rnd.randint(2, 4)), rnd.randint(1, 3)
        cases.append(('x^(%s)*exp(-%d*x)' % (a, c), '0', 'inf', g(a + 1) / c ** float(a + 1) if a > -1 else None))
        a = Fraction(rnd.randint(-9, 3), rnd.randint(2, 4))
        cases.append(('x^(%s)/(1 + x)' % a, '0', 'inf', math.pi / math.sin(math.pi * float(a + 1)) if -1 < a < 0 else None))
    for e, a, b, true in cases:
        name = 'integral(%s, x, %s, %s)' % (e, a, b)
        try:
            v = I.of(Ev(mode='interval').ev(parse_expr(name), {}))
        except Inconclusive:
            v = None
        off = 1e-11 * max(1, abs(true or 0))  # math.gamma is no enclosure
        report('ends ' + name, (v is None or v.width == math.inf) if true is None else v is not None and v.lo - off <= true <= v.hi + off and v.width < 1e-5 * max(1, abs(true)), '%r %r' % (v, true))


def area_tests():
    """Areas by sections against exact areas of polygons: |x - p| corners, slanted lines and clipping by the box, all rational."""
    import random
    from fractions import Fraction
    from quod.evaluate import Ev
    from quod.interval import I
    from quod.parse import parse_expr
    rnd = random.Random(3)
    for k in range(30):
        q = lambda n=9: Fraction(rnd.randint(-n, n), rnd.randint(1, 7))
        # below: y <= a|x - p| + b|x - r| + c, above: y >= m x + n, inside the box [-2, 2] x [-2, 2]
        a, b, c, p, r, m, n = q(6), q(6), q(), q(4), q(4), q(6), q()
        up, low = (lambda x: min(a * abs(x - p) + b * abs(x - r) + c, 2)), (lambda x: max(m * x + n, -2))
        # the section is piecewise linear; its corners are where two of the lines meet
        lines = [(s * a + t * b, c - s * a * p - t * b * r) for s in (1, -1) for t in (1, -1)] + [(m, n), (0, Fraction(2)), (0, Fraction(-2))]
        xs = {Fraction(-2), Fraction(2), p, r} | {(h - g) / (e - f) for e, g in lines for f, h in lines if e != f}
        xs = sorted(x for x in xs if -2 <= x <= 2)
        length = lambda x: max(up(x) - low(x), 0)
        true = sum((v - u) * (length(u) + length(v)) / 2 for u, v in zip(xs, xs[1:]))
        t = 'area2(y <= (%s)*abs(x - (%s)) + (%s)*abs(x - (%s)) + (%s) and y >= (%s)*x + (%s), x, -2, 2, y, -2, 2)' % (a, p, b, r, c, m, n)
        v = I.of(Ev(mode='interval').ev(parse_expr(t), {}))
        report('areas %d' % k, Fraction(v.lo) <= true <= Fraction(v.hi) and v.width < 1e-7, '%s: %r, true %s' % (t, v, float(true)))


def growth_tests():
    """Gruntz's algorithm against limits known by construction: sums of c exp(a x) x^b (ln x)^d are ordered by (a, b, d)."""
    import random
    from fractions import Fraction
    from quod import gruntz
    from quod.evaluate import Ev
    from quod.parse import parse_expr
    rnd = random.Random(11)

    def lead(ts):
        top = max(t[1:] for t in ts)
        return top, sum(t[0] for t in ts if t[1:] == top)

    def text(ts, x):
        return ' + '.join('(%s)*exp((%s)*%s)*%s^(%s)*ln(%s)^(%s)' % (c, a, x, x, b, x, d) for c, a, b, d in ts)
    for k in range(40):
        def terms():
            while True:
                ts = [(rnd.choice([-3, -2, -1, 1, 2, 5]), Fraction(rnd.randint(-2, 2), rnd.randint(1, 2)), Fraction(rnd.randint(-3, 3), rnd.randint(1, 3)), rnd.randint(-2, 2)) for _ in range(rnd.randint(1, 3))]
                if lead(ts)[1]:
                    return ts
        n, d = terms(), terms()
        if k % 2:  # the same growth: a finite limit other than 0
            (a, b, m), _ = lead(d)
            (p, q, r), _ = lead(n)
            n = [(c, u + a - p, v + b - q, w + m - r) for c, u, v, w in n]
        (top, c), (low, e) = lead(n), lead(d)
        x, at, side = [('x', math.inf, 1), ('(1/x)', Fraction(0), 1), ('exp(x)', math.inf, 1)][k % 3]
        true = 0 if top < low else Fraction(c, e) if top == low else math.inf if c * e > 0 else -math.inf
        t = '(%s)/(%s)' % (text(n, x), text(d, x))
        if k % 4 == 1:  # and once more through a logarithm and a root
            t, true = '(1 + (%s)^2)^(1/2)' % t, math.sqrt(1 + float(true) ** 2)
        try:
            v = gruntz.limit(Ev(mode='interval'), parse_expr(t), 'x', at, side)
        except gruntz.Unknown:
            v = None
        report('growth %d' % k, v is not None and (v.lo <= true <= v.hi or abs(v.mid - true) < 1e-12 * abs(true) if hasattr(v, 'lo') else v == true), '%s: %r, true %r' % (t, v, true))


def power_cases(rnd, n):
    """1^inf limits known by construction: (text, value), value None where the only right answer is a refusal."""
    from fractions import Fraction
    out = []
    for _ in range(n):
        a = Fraction(rnd.choice([-5, -3, -2, -1, 1, 2, 3, 5]), rnd.randint(1, 3))
        b, c, k, m = rnd.randint(-4, 4), rnd.choice([-3, -2, -1, 1, 2, 3]), rnd.randint(1, 4), rnd.randint(1, 5)
        p, q = rnd.randint(1, 3), rnd.choice([-3, -1, 1, 4, 5])
        r = float(a * c)
        y = c * m * math.e / (q - math.e)
        out += [('limit((1 + (%s)/x^%d + (%d)/x^%d)^((%d)*x^%d), x, inf)' % (a, p, b, p + 1, c, p), math.exp(r)),
                ('limit((1 + (%s)*x^%d)^((%d)/x^%d), x, 0)' % (a, p, c, p), math.exp(r)),
                ('limit((sin(%d*x)/(%d*x))^((%d)/x^2), x, 0)' % (k, k, c), math.exp(-c * k * k / 6)),
                ('limit(cos(%d*x)^((%d)/x^2), x, 0)' % (k, c), math.exp(-c * k * k / 2)),
                ('limit(((e/(%d - e))*(%d/e - x/(%d + x)))^((%d)*x), x, inf)' % (q, q, m, c), math.exp(y)),
                ('limit(((pi*x + %d*pi)/(pi*x + 1))^x, x, inf)' % m, math.exp(m - 1 / math.pi)),
                ('limit((sin(x)/x)^((%d)/(1 - cos(x))), x, 0)' % c, math.exp(-c / 3)),
                ('limit((1 + (%s)*x^2)^((%d)/(1 - cos(%d*x))), x, 0)' % (a, c, k), math.exp(2 * r / k ** 2)),
                ('limit((1 + (%s)*sin(x)/x)^((%d)*x), x, inf)' % (a, c), None),
                ('limit((1 + (%s)/x)^((%d)*x*sin(x)), x, inf)' % (a, c), None),
                ('limit((1 + (%s)*x)^((%d)/x^2), x, 0)' % (a, c), None),
                ('limit((1 + (%s)*x)^((%d)/(1 - cos(x))), x, 0)' % (a, c), None),
                ('limit((1 + %d/x)^(x^%d), x, inf)' % (m, p + 1), None)]
    base = '(e/(1 - e))*(1/e - x/(1 + x))'
    for t in ('sqrt(sin(x))/sqrt(sin(x)) - 1', 'sqrt(sin(x)) - sqrt(sin(x))', '1/sin(x) - 1/sin(x)', 'tan(x) - tan(x)',
              'ln(sin(x)) - ln(sin(x))', 'sin(x)/sin(x) - 1', '0*sqrt(sin(x))', '0/sin(x)', 'x/(x - x)', 'sqrt(-x) - sqrt(-x)',
              'sin(x)^(1/2) - sin(x)^(1/2)', 'asin(x) - asin(x)', '(x - 1)/(x - 1) - 1 + 0/cos(x)'):
        out.append(('limit((%s + %s)^x, x, inf)' % (base, t), None))
    return out


def power_tests(seed=3, n=4):
    """The 1^inf rule: no answer that differs from the known value, and no answer where there is none."""
    import random
    cases = power_cases(random.Random(seed), n)
    shared, qs = parse_program(''.join('question p%d\nanswer %s\nend\n' % (i, t) for i, (t, _) in enumerate(cases)), 'power.flk')
    for q, (text, true) in zip(qs, cases):
        r = run_question(q, shared)
        answered = r['status'] == 'ANSWERED'
        if true is None:
            ok = not answered
        elif answered:
            v, bar = re.match(r'(\S+)(?: \(\+/- (\S+)\))?', r['answer']).groups()
            ok = abs(float(v) - true) <= float(bar or 0) + 1e-9 * abs(true)
        else:
            ok = False
        report('power %s' % q.qid, ok, '%s -> %s %s, true %r' % (text, r['status'], r.get('answer'), true))
    adversarial_power_tests()


def adversarial_power_tests():
    """1^inf traps written against the rule: (text, true value or None where there is no limit, must it answer).
    A refusal is allowed unless it must answer; a number other than the true value never is."""
    eps = '((e/(1 - e))*(1/e - x/(1 + x)) %s 1/10^40)^x'
    cases = [('limit((1 + x)^(1/abs(x)), x, 0)', None, False),
             ('limit((1 + abs(x))^(1/x), x, 0)', None, False),
             ('limit((1 + x^2)^(1/x^3), x, 0)', None, False),
             ('limit((1 + 1/x)^(x*(2 + sin(x))), x, inf)', None, False),
             ('limit((1 + x*sin(1/x))^(1/x), x, 0)', None, False),
             ('limit((1 + sin(x)/sqrt(x))^x, x, inf)', None, False),
             ('limit((1 + sin(x)/x)^(x/sin(x)), x, inf)', math.e, False),
             ('limit((1 + x)^(1/sqrt(x)), x, 0)', 1.0, False),
             ('limit(cos(x)^(1/x^4), x, 0)', 0.0, False),
             ('limit((1 + 1/x)^(x^2)/exp(x), x, inf)', math.exp(-0.5), True),
             ('limit(((1 + x)^(1/x)/e)^(1/x), x, 0)', math.exp(-0.5), True),
             ('limit(%s, x, inf)' % (eps % '+'), None, False),
             ('limit(%s, x, inf)' % (eps % '-'), 0.0, False),
             ('limit(((x + 1)/(x + 1 + 1/10^30))^(x*10^30), x, inf)', math.exp(-1), True),
             ('limit((1 + sin(x)/x^2)^x, x, inf)', 1.0, True)]
    shared, qs = parse_program(''.join('question a%d\nanswer %s\nend\n' % (i + 1, c[0]) for i, c in enumerate(cases)), 'adversarial.flk')
    for q, (text, true, must) in zip(qs, cases):
        r = run_question(q, shared)
        if r['status'] != 'ANSWERED':
            ok = not must
        else:
            v, bar = re.match(r'(\S+)(?: \(\+/- (\S+)\))?', r['answer']).groups()
            ok = true is not None and abs(float(v) - true) <= float(bar or 0) + 1e-9 * abs(true)
        report('adversarial 1^inf %s' % q.qid, ok, '%s -> %s %s, true %r' % (text, r['status'], r.get('answer'), true))


def sums_tests():
    """Exact sums against exact partial sums."""
    import random
    from fractions import Fraction
    from quod import converge
    rnd, bad = random.Random(7), 0
    for _ in range(100):  # exact sums against exact partial sums
        ts = [(Fraction(rnd.randint(-8, 8), 9), [Fraction(rnd.randint(-9, 9), rnd.randint(1, 7)) for _ in range(rnd.randint(1, 4))])
              for _ in range(rnd.randint(1, 3))]
        a = rnd.randint(0, 5)
        v = converge.closed(converge.merge([(r, list(p)) for r, p in ts]), a, False)
        s = sum(sum(c * Fraction(k) ** i for i, c in enumerate(p)) * r ** k for r, p in ts for k in range(a, a + 500))
        bad += not (isinstance(v, Fraction) and abs(v - s) < Fraction(1, 10 ** 15))
    report('soundness exact sums', bad == 0, '%d of 100 disagree' % bad)


def loop_tests():
    """The check loop (quod/pool.py, tools/fingerprint.py, tests/check.py): workers are reused, and that never shows."""
    import shutil
    from quod import isolate, pool
    import fingerprint
    path, bad = os.path.join(ROOT, 'tests', 'isolation.flk'), os.path.join(ROOT, 'tests', 'faulty_pool.py')
    drop = lambda r: {k: v for k, v in r.items() if k != 'time'}
    every = [(path, k, q, 4) for k, q in enumerate(parse_program(open(path, encoding='utf-8').read(), 'isolation.flk')[1])]
    tasks = [(p, k, q, 60) for p, k, q, _ in every if q.qid != 'hang']  # that one really hangs

    done = list(pool.run(tasks))
    alone = [isolate.run_one(path, k, q, ROOT, None, h, 1024) for _, k, q, h in tasks]
    report('loop same results as one process each', [drop(d.row) for d in done] == [drop(r) for r in alone], json.dumps([d.row for d in done]))
    report('loop functions that run while the engine loads count', 'parse.py:parse_expr' in done[0].used and 'program.py:run_question' in done[0].used, str(len(done[0].used)))
    report('loop one process served them all', len({d.pid for d in done}) == 1, str([d.pid for d in done]))
    two = list(pool.run(tasks, jobs=2))
    report('loop two workers, same results in order', [drop(d.row) for d in two] == [drop(d.row) for d in done], json.dumps([d.row for d in two]))

    ran = list(pool.run(tasks, jobs=2, first=[3, 1]))
    report('loop order of starting does not show', [drop(d.row) for d in ran] == [drop(d.row) for d in done])
    # a worker reads only its own question: line numbers, faults of writing and shared lines must come out the same
    for name in ('slips', 'guards', 'compose'):
        text = open(os.path.join(ROOT, 'tests', name + '.flk'), encoding='utf-8').read()
        shared, qs = parse_program(text, name)
        short = [parse_program(pool.only(text, k), name) for k in range(len(qs))]
        report('loop short text of ' + name, all(len(s[1]) == len(qs) and s[1][k].slips == q.slips and s[1][k].lines == q.lines and s[1][k].line == q.line
               and getattr(s[1][k], 'broken', None) == getattr(q, 'broken', None) and repr(s[0].__dict__) == repr(shared.__dict__) for k, (q, s) in enumerate(zip(qs, short))))

    rows = [d for d in pool.run(every, script=bad, memory_mb=300)]
    got = {d.row['q']: d.row for d in rows}
    report('loop faults cost themselves only', all(got[q]['status'] == A and got[q]['answer'] == q for q in ('3', '5', '7')) and got['1']['answer'] == '2', json.dumps(got))
    for q, status, cause in (('crash', 'CRASHED', 'process died'), ('hang', 'TIMEOUT', '4 s'), ('memory', 'OUT_OF_MEMORY', '300 MB')):
        report('loop ' + q, got[q]['status'] == status and got[q]['answer'] is None and cause in got[q]['detail'], json.dumps(got[q]))
    report('loop a new worker after each fault', len({d.pid for d in rows}) == 4, str([d.pid for d in rows]))
    text = 'question poison\nanswer 7\nend\nquestion after\nanswer 7\nend\n'
    tmp = tempfile.mkdtemp()
    try:
        f = os.path.join(tmp, 'p.flk')
        open(f, 'w', newline='\n').write(text)
        hurt, after = pool.run([(f, k, q, 60) for k, q in enumerate(parse_program(text, 'p.flk')[1])], script=bad)
    finally:
        shutil.rmtree(tmp)
    report('loop nothing is carried over', hurt.row['status'] == 'ERROR' and after.row['answer'] == '7' and hurt.pid == after.pid, json.dumps([hurt.row, after.row]))
    report('loop late answers are marked', [d.late for d in rows] == [False, True, False, True, False, True, False], str([d.late for d in rows]))

    # fingerprints
    tmp = tempfile.mkdtemp()
    try:
        shutil.copytree(os.path.join(ROOT, 'quod'), os.path.join(tmp, 'quod'), ignore=shutil.ignore_patterns('__pycache__'))
        first = fingerprint.Engine(tmp)
        used = done[0].used
        key = first.of(used)

        def changed(name, old, new):
            f = os.path.join(tmp, 'quod', name)
            s = open(f, encoding='utf-8').read()
            assert old in s, (name, old)
            open(f, 'w', encoding='utf-8', newline='\n').write(s.replace(old, new, 1))
            try:
                return fingerprint.Engine(tmp).of(used) != key
            finally:
                open(f, 'w', encoding='utf-8', newline='\n').write(s)
        report('loop a used function counts', changed('program.py', 't0 = time.time()', 't0 = time.time() + 0'))
        report('loop an unused function does not', 'converge.py:rescaled' not in used and not changed('converge.py', 'def ratio(e):\n', 'def ratio(e):\n    e = e\n'), str(sorted(used)[:5]))
        report('loop a comment does not', not changed('program.py', 't0 = time.time()', 't0 = time.time()  # now'))
        report('loop a constant counts, used or not', changed('solve.py', 'BUDGET = 60000', 'BUDGET = 60001'))
        report('loop a new function counts', changed('converge.py', 'def ratio(e):\n', 'def extra(e):\n    return e\n\n\ndef ratio(e):\n'))
        report('loop a default value counts', changed('converge.py', 'def both(v, w):', 'def both(v, w=None):'))
        report('loop the library counts', changed('stdlib.flk', '\n', '\n\ndef extra_name(x) = x\n'))
    finally:
        shutil.rmtree(tmp)
    text = 'f(x) := x^2\nquestion 1\nanswer f(2)\nend\nquestion 2\nanswer 3\nend\n'
    parts = fingerprint.questions(text, 'a.flk')
    other = fingerprint.questions(text.replace('answer 3', 'answer 4'), 'a.flk')
    shared = fingerprint.questions(text.replace('x^2', 'x^3'), 'a.flk')
    report('loop question text counts, its neighbour does not', parts[0] == other[0] and parts[1] != other[1] and parts[0] != shared[0] and parts[1] != shared[1])

    # the cache
    import check
    tmp = tempfile.mkdtemp()
    try:
        f, store = os.path.join(tmp, 'p.flk'), os.path.join(tmp, 'cache.json')
        open(f, 'w', newline='\n').write(text)
        cold = check.answers([f], store)
        warm = check.answers([f], store)
        report('loop cached answers are the same answers', cold.rows == warm.rows and (cold.ran, warm.ran) == (2, 0), str((cold, warm)))
        open(f, 'w', newline='\n').write(text.replace('answer 3', 'answer 4'))
        again = check.answers([f], store)
        report('loop only the changed question runs', again.ran == 1 and again.rows[f][1]['answer'] == '4', str(again))
        report('loop fresh ignores the cache', check.answers([f], store, fresh=True).ran == 2)
        limit = program.TIME_LIMIT
        try:
            for new in (limit / 2, limit * 2):
                program.TIME_LIMIT = new
                report('loop another time limit, nothing reused (%g s)' % new, check.answers([f], store).ran == 2)
        finally:
            program.TIME_LIMIT = limit
        check.answers([f], store)
        old = json.load(open(store))
        for e in old.values():
            e['row']['time'] = limit / 2 + 1
        json.dump(old, open(store, 'w'))
        report('loop an answer slower than half the limit is not reused', check.answers([f], store).ran == 2)
        accepted = {'p.flk 1': ['ANSWERED', '4', 'EXACT'], 'p.flk 2': ['ANSWERED', '3', 'EXACT']}
        diff = check.compare(again.rows, accepted)
        report('loop a changed answer is reported', len(diff) == 1 and 'p.flk 2' in diff[0], str(diff))
        report('loop a missing question is reported', len(check.compare({}, accepted)) == 2)
        cache = json.load(open(store))
        report('loop late answers are not kept', not check.keep(pool.Done(cold.rows[f][0], set(), 1, True)) and not check.keep(pool.Done(dict(cold.rows[f][0], near_limit=True), set(), 1, False))
               and check.keep(pool.Done(cold.rows[f][0], set(), 1, False)) and len(cache) >= 3 and all(e['code'] for e in cache.values()), str(len(cache)))
    finally:
        shutil.rmtree(tmp)
    # which tests does a file touch?
    touched = check.suites_for({'quod/isolate.py'})
    report('loop file map', 'isolation' in touched and 'rounding' in check.suites_for({'quod/interval.py'}) and 'rounding' not in check.suites_for({'quod/converge.py'}), str(touched))


def slips_tests():
    """A program that cannot give an answer is refused before it runs, and says which question and why."""
    import contextlib
    import io
    import run
    path = os.path.join(ROOT, 'tests', 'slips.flk')
    shared, qs = parse_program(open(path, encoding='utf-8').read(), 'slips.flk')
    rows = {q.qid: run_question(q, shared) for q in qs}
    for q, a in (('ok1', '2'), ('ok2', '6'), ('okreadings', '5')):
        report('slips ' + q, q in rows and rows[q]['status'] == A and contains(int(a), rows[q]['answer']), json.dumps(rows.get(q)))
    for q, cause in (('noanswer', "no 'answer' or 'pick' line"), ('after', "after 'end'"), ('twice', 'more than one'), ('both', 'more than one'),
                     ('onereading', 'reading B'), ('unknown', "unknown 'p'"), ('noend', "no 'end'")):
        r = rows.get(q) or {}
        report('slips ' + q, r.get('status') == 'PROGRAM_ERROR' and r['answer'] is None and 'question %s: ' % q in r['detail'] and cause in r['detail'], json.dumps(r))
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = run.main(['--lint', path])
    report('slips lint', code == 2 and err.getvalue().count('PROGRAM ERROR') == 7 and 'question unknown' in err.getvalue() and not out.getvalue(), err.getvalue())


def coeffs_tests():
    """Exact coefficients against the old way (interpolation, TESTED) and against Fraction arithmetic of its own:
    every question of the suites, papers and exams that calls coeffs, and 200 random cases."""
    import glob
    import random
    from fractions import Fraction as F
    from quod.evaluate import Ev, FlkError, Inconclusive, Inexact, creal
    from quod.interval import I
    seen, bad = {'exact': 0, 'by points': 0, 'independent': 0}, []

    def agree(ev, args, env, known=None):
        """Both ways for one call. known: the coefficients from elsewhere; else the expression is computed at rational points."""
        n = ev.as_int(ev.ev(args[2], env))
        new = ev.coeffs_exact(args, env, n)
        if new is None:
            seen['by points'] += 1
            return new
        seen['exact'] += 1
        try:
            old = ev.coeffs_by_points(args, env)
            if len(old) != len(new) or not all(I.of(o).lo - 1e-9 * max(1, abs(c)) <= c <= I.of(o).hi + 1e-9 * max(1, abs(c)) for o, c in zip(old, new)):
                bad.append(('old way', str(args)[:200], str(new), str(old)))
        except Inconclusive:
            pass  # the old way did not know
        except FlkError as ex:
            bad.append(('old way refuses', str(args)[:200], str(new), str(ex)))
        if known is not None:
            ok = new == known
        else:  # n + 6 equal values settle a polynomial of degree <= n
            exact, x = Ev(ev.defs, ev.lets, ev.odes, ev.deadline, 'exact'), args[1][1]
            env = {k: F(v.lo) if isinstance(v, I) and v.lo == v.hi else v for k, v in env.items()}
            points = [F(2 * k + 1, 3) - n for k in range(n + 6)]
            ok = all(creal(exact.ev(args[0], {**env, x: t})) == sum(c * t ** k for k, c in enumerate(new)) for t in points)
        seen['independent'] += 1
        if not ok:
            bad.append(('independent', str(args)[:200], str(new), str(known)))
        return new

    plain = Ev.sp_coeffs

    def watched(self, args, env):
        if self.poly or len(args) not in (3, 5) or args[1][0] != 'name':
            return plain(self, args, env)
        save = self.flags, self.mode
        self.flags = set()
        try:
            agree(self, args, env)
        except Inexact as ex:
            bad.append(('not exact', str(args)[:200], str(ex)))
        except (FlkError, Inconclusive):
            pass  # a call that is refused anyway
        finally:
            self.flags, self.mode = save
        return plain(self, args, env)
    Ev.sp_coeffs = watched
    try:
        for path in glob.glob(os.path.join(ROOT, 'tests', '*.flk')) + glob.glob(os.path.join(ROOT, 'bench', '*', '*.flk')):
            shared, qs = parse_program(open(path, encoding='utf-8').read(), os.path.basename(path))
            for q in qs:
                if any('coeffs' in line for _, line in q.lines):
                    run_question(q, shared)
    finally:
        Ev.sp_coeffs = plain
    calls = dict(seen)
    report('coeffs in suites, papers and exams (%d exact, %d by points)' % (calls['exact'], calls['by points']), not bad and calls['exact'] >= 10, str(bad[:2]))

    rnd = random.Random(20261224)
    bad.clear()

    def times(a, b):
        r = [F(0)] * (len(a) + len(b) - 1)
        for i, u in enumerate(a):
            for j, v in enumerate(b):
                r[i + j] += u * v
        return r

    def plus(a, b, s=1):
        return [(a[k] if k < len(a) else 0) + s * (b[k] if k < len(b) else 0) for k in range(max(len(a), len(b)))]

    def case(depth):
        """(text, coefficients) of a random expression in z, the coefficients by plain lists of fractions."""
        kind = rnd.choice('zcz' if depth == 0 else '+-*^/nsfd')
        if kind == 'z':
            return 'z', [F(0), F(1)]
        if kind == 'c':
            q = F(rnd.randint(-9, 9), rnd.randint(1, 7))
            return '(%s)' % q, [q]
        a, p = case(depth - 1)
        if kind in '+-*':
            b, q = case(depth - 1)
            return '(%s %s %s)' % (a, kind, b), times(p, q) if kind == '*' else plus(p, q, 1 if kind == '+' else -1)
        if kind == '^':
            return '(%s)^2' % a, times(p, p)
        if kind == '/':
            d = rnd.randint(2, 9)
            return '(%s)/%d' % (a, d), [c / d for c in p]
        if kind == 'n':
            return '(-%s)' % a, [-c for c in p]
        if kind == 's':  # a sum with the unknown in it
            return 'sum(j*(%s) + z^j for j in 1..3)' % a, plus([6 * c for c in p], [F(0), F(1), F(1), F(1)])
        if kind == 'f':  # a function of the program: f(z) = 2z^2 - 1/3
            return 'f(%s)' % a, plus([2 * c for c in times(p, p)], [F(-1, 3)])
        return "f'(%s)" % a, [4 * c for c in p]
    n = 0
    while n < 200:
        text, known = case(rnd.randint(1, 3))
        if len(known) > 10:
            continue
        n += 1
        deg = len(known) - 1 + rnd.randint(0, 2)
        shared, qs = parse_program('question 1\nf(t) := 2t^2 - 1/3\nanswer coeffs(%s, z, %d)\nend\n' % (text, deg))
        q = qs[0]
        known = known + [F(0)] * (deg + 1 - len(known))
        for mode in ('exact', 'interval'):
            if agree(Ev(q.defs, q.lets, {}, None, mode), q.answer[2], {}, known) is None:
                bad.append(('no exact value', text))
        r = run_question(q, shared)
        if r['level'] != 'EXACT' and 'sum(' not in text or r['answer'] != '[%s]' % ', '.join(map(str, known)):
            bad.append(('answer', text, json.dumps(r)[:300]))
    report('coeffs, 200 random polynomials', not bad, '%d: %s' % (len(bad), bad[:2]))
    bad.clear()
    for text, level in (('sqrt(2)*z', 'TESTED'), ('(z^2 - 1)/(z - 1)', 'TESTED'), ('1/z', None), ('abs(z)', None), ('sin(z)', None), ('z^4', None), ('pi*z + 1', 'TESTED')):
        r = one('question 1\nanswer coeffs(%s, z, 3)\nend\n' % text)
        if (r['status'] == 'ANSWERED') != bool(level) or level and r['level'] != level:
            bad.append((text, json.dumps(r)[:300]))
    r = one('question 1\nanswer coeffs(z^2/3, z, 2, 1/2, 1/4)\nend\n')
    if (r['answer'], r['level']) != ('[0, 0, 1/3]', 'EXACT') or one('question 1\nanswer coeffs(z, z, 1, 0, 0)\nend\n')['status'] != 'ERROR':
        bad.append(json.dumps(r))
    report('coeffs that are not exact, start and step', not bad, str(bad[:3]))


def handnumbers_tests():
    """run.py --text QUESTIONS.md: a number that neither the question nor a `derived` line gives makes the answer TESTED."""
    import contextlib
    import io
    import tempfile
    import run
    text = '## Question 1 (x)\nFind five times 12, and the cube root of $x^3=343$.\n## Question 2 (x)\nThe same with 12.\n## Question 3 (x)\nThe same with 12.\n'
    prog = ('question 1\nnote 99 in a note does not count\nanswer 5*12 + 343\nend\nquestion 2\nvar x in [0, 77]\ngiven x = 12\nfind v = value x\nanswer v*37 + sum(0 for k in 1..44)\nend\n'
            'question 3\nderived c := 27 because cbrt(c) = 3\nanswer c*12\ncheck abs(c - 27) < 1/10^6\nend\n')
    with tempfile.TemporaryDirectory() as d:
        a, b = os.path.join(d, 'q.md'), os.path.join(d, 'p.flk')
        open(a, 'w').write(text)
        open(b, 'w').write(prog)
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            run.main(['--text', a, b])
        rows = [json.loads(l) for l in out.getvalue().splitlines()]
        report('handnumbers', [(r['answer'], r['level'], r.get('hand_numbers')) for r in rows]
               == [('403', 'EXACT', None), ('444', 'TESTED', ['37', '44']), ('324', 'EXACT', None)], json.dumps(rows))
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(err):
            run.main(['--lint', '--text', a, b])
        from quod.derived import question_texts
        t = question_texts('# Set of 5 questions\n\n**H1.** a 7\n**3** b\n\n**10d.** c 8\n**2)** d\n\n**Q12.** e\n## Question 13 (x)\nf\n### Q14\ng\n**Answer in 3 digits.** h\n')
        report('handnumbers labels', list(t) == ['H1', '3', '10d', '2', '12', '13', '14'] and '7' in t['H1'] and '7' not in t['10d'] and 'h' in t['14'], str(t))
        open(a, 'w', encoding='utf-8').write('**S2.** Find \u03a3 1/k\u2074 to 10\u00b9\u2070 and \u222b\u2085\u2076 x dx.\n\n**1c.** Find 9x.\n')
        open(b, 'w').write('question S2\nanswer 4 + 10^10 + 5 + 6\nend\nquestion 1c\nanswer 9 + 4\nend\n')
        labels = io.StringIO()
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(labels):
            run.main(['--lint', '--text', a, b])
        report('handnumbers superscripts', 'question S2' not in labels.getvalue() and 'question 1c: 4 (' in labels.getvalue(), ascii(labels.getvalue()))
        report('handnumbers lint', 'question 2: 37, 44' in err.getvalue() and 'range' in err.getvalue() and '77' in err.getvalue(), err.getvalue())


def hiprec_tests():
    """Undecided comparisons of roots, exp, ln, log and pi are evaluated again with rigorous enclosures of growing precision
    (quod/hiprec.py). Values worked out to 80 digits by hand (decimal module): cbrt(7) = 1.91293118277238910119911683954...,
    sqrt(11) + sqrt(13) = 6.92217606581938914223415400414..., exp(pi*sqrt(67)) = 147197952743.99999866245422...,
    ln 7 = 1.94591014905531330510535274344..., log10(3) = 0.47712125471966243729502790325..., 2^(5/7) = 1.64067071201527586234056936573..."""
    import random
    from fractions import Fraction as Fr
    from quod import hiprec
    r = one('question a\nanswer [cbrt(7) > 1.9129311827723891011991, cbrt(7) < 1.9129311827723891011991, sqrt(11) + sqrt(13) < 6.922176065819389142235, '
            'exp(pi*sqrt(67)) < 147197952744, ln(7) > 1.94591014905531330510535, log10(3) < 0.4771212547196624372951, 2^(5/7) > 1.64067071201527586234056, '
            'exp(pi*sqrt(67)) > 147197952743.9999987, ln(7) < 1.94591014905531330510535]\nend\n')
    report('hiprec near-threshold kinds', r['status'] == A and r['answer'] == '[true, false, true, true, true, true, true, false, false]'
           and r['level'] == 'BOUNDED' and r.get('refined_bits'), json.dumps(r))
    r = one('question l\nm := sqrt(11) + sqrt(13)\nc := 6922176065819389142235/10^21\nanswer m < c and log(7, 2) > 2807354922057604107441/10^21\nend\n')
    report('hiprec through lets', r['status'] == A and r['answer'] == 'true' and r['level'] == 'BOUNDED', json.dumps(r))
    for text, allowed in (('sqrt(12) + sqrt(27) = sqrt(75)', 'true'), ('sqrt(12) + sqrt(27) < sqrt(75)', 'false'), ('sqrt(12) + sqrt(27) <= sqrt(75)', 'true')):
        r = one('question e\nanswer %s\nend\n' % text)
        # an exact equality is never decided by closeness: exact algebra or a refusal
        report('hiprec exact equality %s' % text, r['status'] == 'INCONCLUSIVE' or r['answer'] == allowed and r['level'] == 'EXACT', json.dumps(r))
    r = one('question g\nanswer sqrt(8) + 1/10^20000 > 2sqrt(2)\nend\n')
    report('hiprec gap below the cap', r['status'] == 'INCONCLUSIVE' and r['time'] < program.TIME_LIMIT, json.dumps(r))
    r = one('question d\nanswer [sqrt(2) < 3/2, exp(1) > 2.71]\nend\n')
    report('hiprec decided: untouched', r['status'] == A and r['answer'] == '[true, true]' and 'refined_bits' not in r, json.dumps(r))
    # differential: enclosures must contain the exact values that other routes give
    rnd, bad = random.Random(7), []
    for _ in range(60):
        q = Fr(rnd.randint(1, 10 ** 12), rnd.randint(1, 10 ** 9))
        n = ('num', q)
        for ast, exact in ((('call', 'cbrt', [('num', q ** 3)]), q), (('call', 'sqrt', [('num', q * q)]), q),
                           (('call', 'exp', [('call', 'ln', [n])]), q), (('bin', '^', ('num', q ** 5), ('num', Fr(1, 5))), q),
                           (('call', 'log', [('num', q ** 3), n]), 3), (('neg', ('call', 'sqrt', [('num', q * q)])), -q)):
            lo, hi = hiprec.enclose(ast, {}, 160)
            if not lo <= exact <= hi or hi - lo > abs(exact) / 2 ** 120 + Fr(1, 2 ** 120):
                bad.append((ast, exact, float(lo), float(hi)))
        a, b = hiprec.enclose(('call', 'ln', [('num', q * q)]), {}, 200), hiprec.enclose(('bin', '*', ('num', 2), ('call', 'ln', [n])), {}, 200)
        if a[1] < b[0] or b[1] < a[0]:
            bad.append(('ln', q))
    lo, hi = hiprec.enclose(('name', 'pi'), {}, 400)
    pi60 = Fr(314159265358979323846264338327950288419716939937510582097494459, 10 ** 62)
    if not (lo <= pi60 + Fr(1, 10 ** 62) and pi60 - Fr(1, 10 ** 62) <= hi) or hi - lo > Fr(1, 2 ** 390):
        bad.append('pi')
    report('hiprec differential', not bad, str(bad[:3]))
    # fuzz: verdicts 1e-30 from the threshold agree with the decimal module at 60 digits (a reference for the test only; values below 10^6)
    import time
    from decimal import Decimal as D, getcontext
    getcontext().prec = 60
    wrong = []
    for _ in range(40):
        x = rnd.randint(2, 10 ** 6)
        kind = rnd.choice(['sqrt', 'cbrt', 'ln', 'exp'])
        if kind in ('sqrt', 'cbrt') and round(x ** (1 / (2 if kind == 'sqrt' else 3))) ** (2 if kind == 'sqrt' else 3) == x:
            continue
        ast = ('call', kind, [('num', Fr(x, 10 ** 5) if kind == 'exp' else Fr(x))])
        ref = {'sqrt': lambda: D(x).sqrt(), 'cbrt': lambda: D(x) ** (D(1) / 3), 'ln': lambda: D(x).ln(), 'exp': lambda: (D(x) / 10 ** 5).exp()}[kind]()
        c = Fr(int(ref * 10 ** 30), 10 ** 30)  # value - 1e-30 < c < value
        for op, bound, want in (('>', c, True), ('<', c + Fr(1, 10 ** 30), True), ('<', c, False)):
            v, _ = hiprec.decide(('cmp', [op], [ast, ('num', bound)]), {}, time.time() + 20)
            if v is not want:
                wrong.append((kind, x, op, v))
    report('hiprec fuzz against decimal', not wrong, str(wrong[:3]))


def level_tests():
    """A let whose exact attempt fails keeps the evidence it then gathers: an integral behind a let is BOUNDED, not EXACT."""
    r = one('question b\nm := integral(exp(-x^2), x, 0, 1)\nanswer m > 3/4\nend\n')
    report('levels let-bound integral', r['status'] == A and r['answer'] == 'false' and r['level'] == 'BOUNDED', json.dumps(r))
    r = one('question e\nm := 1/3 + 1/6\nanswer m > 1/4\nend\n')
    report('levels let-bound rational', r['status'] == A and r['answer'] == 'true' and r['level'] == 'EXACT', json.dumps(r))


def refine_tests():
    """An undecided comparison that rests on an integral is evaluated again with a 10x smaller integral tolerance (docs/LANGUAGE.md)."""
    m = ('question r\nc0 := (sqrt(2) - 1)/2\nu0 := asin(c0)\n'
         'A := integral(ln(1 - 4sin(u)^2 + sqrt((1 - 4sin(u) - 4sin(u)^2)*(1 + 4sin(u) - 4sin(u)^2))), u, 0, u0)\n'
         'B := integral(ln(sin(u)/u), u, 0, u0)\nm := 2/pi * (A - u0*(ln(4u0) - 1) - B)\n')
    # Boyd's m(1 + x + y)-type constant: exp(m) = 1.25543386626..., 3e-11 below the bound
    for bound, want in (('1.2554338663', 'true'), ('1.2554338662', 'false')):
        r = one(m + 'answer exp(m) < %s\nend\n' % bound)
        report('refine task2 < %s' % bound, r['status'] == A and r['answer'] == want and r['level'] == 'BOUNDED' and r.get('refined'), json.dumps(r))
    r = one('question d\nanswer integral(exp(-x^2), x, 0, 1) < 3/4\nend\n')
    report('refine decided: no refining', r['status'] == A and r['answer'] == 'true' and 'refined' not in r, json.dumps(r))
    save = program.TIME_LIMIT
    program.TIME_LIMIT = 3.0
    try:
        r = one(m + 'answer exp(m) < 1.2554338663\nend\n')
    finally:
        program.TIME_LIMIT = save
    report('refine stops at the time limit', r['status'] == 'INCONCLUSIVE' and r['time'] < 3.5, json.dumps(r))
    r = one('question s\nm := 2/pi * integral(ln((1 - 4cos(t)^2)/(4cos(t)) + sqrt(((1 - 4cos(t)^2)/(4cos(t)))^2 - 1)), t, acos((sqrt(2) - 1)/2), pi/2)\n'
            'answer exp(m) < 1.2554338663\nend\n')
    report('refine singular still refused', r['status'] == 'INCONCLUSIVE' and 'refined' not in r, json.dumps(r))


def script_tests(name):
    p = subprocess.run([sys.executable, '-I', '-B', os.path.join(ROOT, 'tests', name + '_tests.py')], capture_output=True, text=True)
    report(name, p.returncode == 0, p.stdout[-1500:] + p.stderr[-500:])


def strategy_tests():
    """Phase 4: the conclusion rules and the frozen gate set (tests/strategy_tests.py)."""
    p = subprocess.run([sys.executable, '-I', '-B', os.path.join(ROOT, 'tests', 'strategy_tests.py')], capture_output=True, text=True)
    report('strategy', p.returncode == 0, p.stdout[-1500:] + p.stderr[-500:])


def labels_tests():
    """Every result says how far it can be trusted; TESTED never reads as proved (tests/labels_tests.py)."""
    p = subprocess.run([sys.executable, '-I', '-B', os.path.join(ROOT, 'tests', 'labels_tests.py')], capture_output=True, text=True)
    report('labels', p.returncode == 0, p.stdout[-1500:] + p.stderr[-500:])


def mismatch_tests():
    """Question/reading mismatch warnings (tests/mismatch_tests.py)."""
    p = subprocess.run([sys.executable, '-I', '-B', os.path.join(ROOT, 'tests', 'mismatch_tests.py')], capture_output=True, text=True)
    report('mismatch', p.returncode == 0, p.stdout[-1500:] + p.stderr[-500:])


def prob_tests():
    """The probability vocabulary (tests/prob_tests.py)."""
    p = subprocess.run([sys.executable, '-I', '-B', os.path.join(ROOT, 'tests', 'prob_tests.py')], capture_output=True, text=True)
    report('probability', p.returncode == 0, p.stdout[-1500:] + p.stderr[-500:])


def final_tests():
    """The independent final check: planted engine bugs must not pass (tests/final_check_tests.py)."""
    p = subprocess.run([sys.executable, '-I', '-B', os.path.join(ROOT, 'tests', 'final_check_tests.py')], capture_output=True, text=True)
    report('final check', p.returncode == 0, p.stdout[-1500:] + p.stderr[-500:])


if __name__ == '__main__':
    idle()
    want = sys.argv[1:] or list(EXPECT) + ['rounding', 'faults', 'explain', 'tools', 'warnings', 'isolation', 'slips', 'handnumbers', 'coeffs', 'limits', 'soundness', 'exactops', 'cppcheck', 'speed', 'ends', 'areas', 'growth', 'power', 'loop', 'refine', 'levels', 'hiprec', 'linalg', 'strategy', 'final', 'prob', 'mismatch', 'labels', 'hint', 'resume', 'intblock', 'claim', 'floor', 'quantifier', 'k1', 'translation', 'series_x01', 'audit_e', 'checker_x02', 'audit_m', 'audit_med', 'plan_port', 'audit_k2', 'finite_plan', 'phase2_k2', 'phase2_replay_exact', 'plan_pool', 'recur', 'periodic', 'conicbox', 'scope', 'floorexact', 'constlimit', 'claimtails', 'intpromote', 'intpromise', 'divisors', 'witness', 'factorsplit', 'memo', 'reader', 'tailproof', 'eliminate', 'quadopt', 'excluded', 'consistency', 'realset', 'review_regroup', 'review_partial_identity', 'review_integrand', 'review_pole', 'review_series_domain', 'review_gate', 'review_binder_scope', 'review_tangent', 'review_unused', 'review_endpoints', 'review_matrixbox', 'review_common_root', 'review_value_unique', 'review_target_domain', 'review_boolean_domain', 'review_reading_pick', 'review_integer_guard', 'review_claim_total', 'review_option_separation', 'review_filter_convention', 'review_any_extrema', 'review_phase_domain', 'review_stable_poly', 'review_k1_floor_cells', 'review_k1_poly_identities', 'review_k1_finite_det', 'review_k1_list_folds', 'review_k1_named_polynomial', 'review_k1_poly_integral', 'review_k1_integral_params', 'review_k1_integral_cut', 'review_k1_linear_systems', 'review_k1_disk', 'review_k1_waves', 'review_k1_trig_peak', 'review_k1_abs_extrema', 'review_k1_vectors', 'review_k1_root_order', 'review_k1_extremum_claims', 'review_k1_integer_output', 'review_k1_log_cuts', 'review_k1_integral_derivative', 'review_k1_contact', 'review_k1_log_witness', 'review_k1_fractional_sup', 'review_k1_double_angle', 'review_k1_means', 'review_k1_analytic_geometric', 'review_k1_factorial_series', 'review_k1_positive_root', 'review_k1_two_harmonics', 'review_k1_analytic_limits', 'review_k1_area_equation', 'review_k1_integral_equation', 'review_k1_smooth_absolute', 'review_k1_split_extrema', 'review_k1_absolute_identity', 'review_k1_mixed_product', 'review_k1_disjoint_rays', 'review_k1_sorted_pair', 'review_k1_list_moments', 'review_k1_fractional_pair', 'review_k1_finite_exp', 'review_k1_series_pole', 'review_k1_sine_integral', 'review_k1_telescoping_tail', 'review_k1_multiplicity', 'review_k1_cube', 'review_k1_audit_index', 'review_k1_index_bounds', 'review_k1_audit_coverage', 'review_k1_audit_replay', 'review_k1_audit_witness', 'review_k1_witness_binding', 'review_k1_audit_sqrt', 'review_k1_real_sqrt_domain', 'review_k1_naturals', 'review_k1_preload', 'review_k1_monotone', 'review_k1_hermitian', 'review_k1_jets', 'review_k1_geometric', 'review_k1_polyscope', 'review_k1_affine', 'review_k1_extrema', 'review_k1_warm', 'review_k1_finite', 'review_k1_install', 'review_k1_rules', 'review_k1_replay', 'review_k1_freeze', 'review_mcp_integer', 'review_complex_rank', 'review_complex_vectors', 'review_find_scope', 'review_exact_claims', 'review_eigen_order', 'review_imaginary_cosh', 'review_lexical_names', 'review_oscillation', 'review_derivative_domain', 'review_derivative_order', 'review_peak_domain', 'review_area', 'cli', 'cppmode', 'examples', 'lint']
    for s in want:
        if s in ('t1_docs', 't1_roots', 't1_bounds', 't2_reading', 't2_names', 't3_roots', 'coeffs_reciprocal', 't4_dependencies', 't4_coeffs', 't4_freeze', 't4_zero', 't5_memo', 't5_prime', 't5_cases_order', 't5_discard', 't6_boolean', 't6_conditions', 't7_types', 't9_endpoints', 't9_functions', 't8_names', 'cli_files'):
            script_tests(s)
            continue
        {'rounding': rounding, 'faults': faults, 'explain': explain_tests, 'tools': tools_tests, 'warnings': warning_tests,
         'isolation': isolation_tests, 'slips': slips_tests, 'handnumbers': handnumbers_tests, 'coeffs': coeffs_tests, 'limits': limits_tests, 'soundness': soundness_tests, 'sums': sums_tests, 'ends': ends_tests, 'growth': growth_tests, 'power': power_tests, 'areas': area_tests, 'loop': loop_tests, 'refine': refine_tests, 'levels': level_tests, 'hiprec': hiprec_tests, 'exactops': exactcore_tests, 'cppcheck': cppcheck_tests, 'speed': speed_tests, 'docs': docs_tests, 'linalg': linalg_tests, 'strategy': strategy_tests, 'final': final_tests, 'prob': prob_tests, 'mismatch': mismatch_tests, 'labels': labels_tests, 'hint': lambda: script_tests('hint'), 'resume': lambda: script_tests('resume'), 'intblock': lambda: script_tests('intblock'), 'claim': lambda: script_tests('claim'), 'floor': lambda: script_tests('floor'), 'quantifier': lambda: script_tests('quantifier'), 'k1': lambda: script_tests('k1'), 'translation': lambda: script_tests('translation'), 'series_x01': lambda: script_tests('series_x01'), 'audit_e': lambda: script_tests('audit_e'), 'checker_x02': lambda: script_tests('checker_x02'), 'audit_m': lambda: script_tests('audit_m'), 'audit_med': lambda: script_tests('audit_med'), 'plan_port': lambda: script_tests('plan_port'), 'audit_k2': lambda: script_tests('audit_k2'), 'finite_plan': lambda: script_tests('finite_plan'), 'phase2_k2': lambda: script_tests('phase2_k2'), 'phase2_replay_exact': lambda: script_tests('phase2_replay_exact'), 'plan_pool': lambda: script_tests('plan_pool'), 'recur': lambda: script_tests('recur'), 'periodic': lambda: script_tests('periodic'), 'conicbox': lambda: script_tests('conicbox'), 'scope': lambda: script_tests('scope'), 'floorexact': lambda: script_tests('floorexact'), 'constlimit': lambda: script_tests('constlimit'), 'claimtails': lambda: script_tests('claimtails'), 'intpromote': lambda: script_tests('intpromote'), 'intpromise': lambda: script_tests('intpromise'), 'divisors': lambda: script_tests('divisors'), 'witness': lambda: script_tests('witness'), 'factorsplit': lambda: script_tests('factorsplit'), 'memo': lambda: script_tests('memo'), 'reader': lambda: script_tests('reader'), 'tailproof': lambda: script_tests('tailproof'), 'eliminate': lambda: script_tests('eliminate'), 'quadopt': lambda: script_tests('quadopt'), 'excluded': lambda: script_tests('excluded'), 'consistency': lambda: script_tests('consistency'), 'realset': lambda: script_tests('realset'), 'review_regroup': lambda: script_tests('review_regroup'), 'review_partial_identity': lambda: script_tests('review_partial_identity'), 'review_integrand': lambda: script_tests('review_integrand'), 'review_pole': lambda: script_tests('review_pole'), 'review_series_domain': lambda: script_tests('review_series_domain'), 'review_gate': lambda: script_tests('review_gate'), 'review_binder_scope': lambda: script_tests('review_binder_scope'), 'review_tangent': lambda: script_tests('review_tangent'), 'review_unused': lambda: script_tests('review_unused'), 'review_endpoints': lambda: script_tests('review_endpoints'), 'review_matrixbox': lambda: script_tests('review_matrixbox'), 'review_common_root': lambda: script_tests('review_common_root'), 'review_value_unique': lambda: script_tests('review_value_unique'), 'review_target_domain': lambda: script_tests('review_target_domain'), 'review_boolean_domain': lambda: script_tests('review_boolean_domain'), 'review_reading_pick': lambda: script_tests('review_reading_pick'), 'review_integer_guard': lambda: script_tests('review_integer_guard'), 'review_claim_total': lambda: script_tests('review_claim_total'), 'review_option_separation': lambda: script_tests('review_option_separation'), 'review_filter_convention': lambda: script_tests('review_filter_convention'), 'review_any_extrema': lambda: script_tests('review_any_extrema'), 'review_phase_domain': lambda: script_tests('review_phase_domain'), 'review_stable_poly': lambda: script_tests('review_stable_poly'), 'review_k1_floor_cells': lambda: script_tests('review_k1_floor_cells'), 'review_k1_poly_identities': lambda: script_tests('review_k1_poly_identities'), 'review_k1_finite_det': lambda: script_tests('review_k1_finite_det'), 'review_k1_list_folds': lambda: script_tests('review_k1_list_folds'), 'review_k1_named_polynomial': lambda: script_tests('review_k1_named_polynomial'), 'review_k1_poly_integral': lambda: script_tests('review_k1_poly_integral'), 'review_k1_integral_params': lambda: script_tests('review_k1_integral_params'), 'review_k1_integral_cut': lambda: script_tests('review_k1_integral_cut'), 'review_k1_linear_systems': lambda: script_tests('review_k1_linear_systems'), 'review_k1_disk': lambda: script_tests('review_k1_disk'), 'review_k1_waves': lambda: script_tests('review_k1_waves'), 'review_k1_trig_peak': lambda: script_tests('review_k1_trig_peak'), 'review_k1_abs_extrema': lambda: script_tests('review_k1_abs_extrema'), 'review_k1_vectors': lambda: script_tests('review_k1_vectors'), 'review_k1_root_order': lambda: script_tests('review_k1_root_order'), 'review_k1_extremum_claims': lambda: script_tests('review_k1_extremum_claims'), 'review_k1_integer_output': lambda: script_tests('review_k1_integer_output'), 'review_k1_log_cuts': lambda: script_tests('review_k1_log_cuts'), 'review_k1_integral_derivative': lambda: script_tests('review_k1_integral_derivative'), 'review_k1_contact': lambda: script_tests('review_k1_contact'), 'review_k1_log_witness': lambda: script_tests('review_k1_log_witness'), 'review_k1_fractional_sup': lambda: script_tests('review_k1_fractional_sup'), 'review_k1_double_angle': lambda: script_tests('review_k1_double_angle'), 'review_k1_means': lambda: script_tests('review_k1_means'), 'review_k1_analytic_geometric': lambda: script_tests('review_k1_analytic_geometric'), 'review_k1_factorial_series': lambda: script_tests('review_k1_factorial_series'), 'review_k1_positive_root': lambda: script_tests('review_k1_positive_root'), 'review_k1_two_harmonics': lambda: script_tests('review_k1_two_harmonics'), 'review_k1_analytic_limits': lambda: script_tests('review_k1_analytic_limits'), 'review_k1_area_equation': lambda: script_tests('review_k1_area_equation'), 'review_k1_integral_equation': lambda: script_tests('review_k1_integral_equation'), 'review_k1_smooth_absolute': lambda: script_tests('review_k1_smooth_absolute'), 'review_k1_split_extrema': lambda: script_tests('review_k1_split_extrema'), 'review_k1_absolute_identity': lambda: script_tests('review_k1_absolute_identity'), 'review_k1_mixed_product': lambda: script_tests('review_k1_mixed_product'), 'review_k1_disjoint_rays': lambda: script_tests('review_k1_disjoint_rays'), 'review_k1_sorted_pair': lambda: script_tests('review_k1_sorted_pair'), 'review_k1_list_moments': lambda: script_tests('review_k1_list_moments'), 'review_k1_fractional_pair': lambda: script_tests('review_k1_fractional_pair'), 'review_k1_finite_exp': lambda: script_tests('review_k1_finite_exp'), 'review_k1_series_pole': lambda: script_tests('review_k1_series_pole'), 'review_k1_sine_integral': lambda: script_tests('review_k1_sine_integral'), 'review_k1_telescoping_tail': lambda: script_tests('review_k1_telescoping_tail'), 'review_k1_multiplicity': lambda: script_tests('review_k1_multiplicity'), 'review_k1_cube': lambda: script_tests('review_k1_cube'), 'review_k1_audit_index': lambda: script_tests('review_k1_audit_index'), 'review_k1_index_bounds': lambda: script_tests('review_k1_index_bounds'), 'review_k1_audit_coverage': lambda: script_tests('review_k1_audit_coverage'), 'review_k1_audit_replay': lambda: script_tests('review_k1_audit_replay'), 'review_k1_audit_witness': lambda: script_tests('review_k1_audit_witness'), 'review_k1_witness_binding': lambda: script_tests('review_k1_witness_binding'), 'review_k1_audit_sqrt': lambda: script_tests('review_k1_audit_sqrt'), 'review_k1_real_sqrt_domain': lambda: script_tests('review_k1_real_sqrt_domain'), 'review_k1_naturals': lambda: script_tests('review_k1_naturals'), 'review_k1_preload': lambda: script_tests('review_k1_preload'), 'review_k1_monotone': lambda: script_tests('review_k1_monotone'), 'review_k1_hermitian': lambda: script_tests('review_k1_hermitian'), 'review_k1_jets': lambda: script_tests('review_k1_jets'), 'review_k1_geometric': lambda: script_tests('review_k1_geometric'), 'review_k1_polyscope': lambda: script_tests('review_k1_polyscope'), 'review_k1_affine': lambda: script_tests('review_k1_affine'), 'review_k1_extrema': lambda: script_tests('review_k1_extrema'), 'review_k1_warm': lambda: script_tests('review_k1_warm'), 'review_k1_finite': lambda: script_tests('review_k1_finite'), 'review_k1_install': lambda: script_tests('review_k1_install'), 'review_k1_rules': lambda: script_tests('review_k1_rules'), 'review_k1_replay': lambda: script_tests('review_k1_replay'), 'review_k1_freeze': lambda: script_tests('review_k1_freeze'), 'review_mcp_integer': lambda: script_tests('review_mcp_integer'), 'review_complex_rank': lambda: script_tests('review_complex_rank'), 'review_complex_vectors': lambda: script_tests('review_complex_vectors'), 'review_find_scope': lambda: script_tests('review_find_scope'), 'review_exact_claims': lambda: script_tests('review_exact_claims'), 'review_eigen_order': lambda: script_tests('review_eigen_order'), 'review_imaginary_cosh': lambda: script_tests('review_imaginary_cosh'), 'review_lexical_names': lambda: script_tests('review_lexical_names'), 'review_oscillation': lambda: script_tests('review_oscillation'), 'review_derivative_domain': lambda: script_tests('review_derivative_domain'), 'review_derivative_order': lambda: script_tests('review_derivative_order'), 'review_peak_domain': lambda: script_tests('review_peak_domain'), 'review_area': lambda: script_tests('review_area'), 'cli': lambda: script_tests('cli'), 'cppmode': lambda: script_tests('cppmode'), 'examples': lambda: script_tests('examples'), 'lint': lambda: script_tests('lint')}.get(s, lambda: suite(s))()
    print('FAILED %d: %s' % (len(BAD), ', '.join(BAD)) if BAD else 'ALL PASSED')
    sys.exit(1 if BAD else 0)
