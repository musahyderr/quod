"""Phase 4: a conclusion rule applies only what the claim verifiers prove; the frozen gate set.

  python -I -B tests/strategy_tests.py            rules (seconds) and the gate (minutes)
  python -I -B tests/strategy_tests.py rules
"""
import math
import os
import re
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.setrecursionlimit(5000)
from quod import conclude
from quod.evaluate import Ev
from quod.parse import parse_expr

P = parse_expr
N = 10 ** 6
KEYS = {  # by hand
    'g1': 10 ** 7 / (10 ** 7 + 1) + 4999999.75,
    'g2': math.sqrt(10 ** 7) - 1,
    'g3': (1.5 - 1 / (N + 1) - 1 / (N + 2)) / 2,
    'g4': math.log(N + 1) + 10 ** 8 * (10 ** 8 + 1) * (2 * 10 ** 8 + 1) / 6 / 10 ** 20,
    'g5': math.pi ** 2 / 4,
    'g6': math.pi / 4 + math.pi * math.log(2) / 8,
    'g7': 7 * math.pi / 16,
    'g8': 3 * math.pi ** 2 / 16,
    'g9': 5e8 + 1 - 1 / (10 ** 9 + 2),
    'g10': math.pi / 4,
}

SUM = 'sum(%s for k in 1..100)'
INT = 'integral(%s, x, %s, %s)'
GOOD = [
    ('telescope', SUM % '1/(k*(k+1))', ['-1/k']),
    ('reflect', INT % ('sin(x)^4/(sin(x)^4 + cos(x)^4)', 0, 'pi/2'), ['1']),
    ('reflect', INT % ('x*sin(x)', 0, 'pi'), ['pi*sin(x)']),
    ('antiderivative', INT % ('sin(x)^2', 0, 'pi'), ['x/2 - sin(2x)/4']),
    ('periodic', SUM % 'cos(pi*k/3)', ['6']),
    ('rewrite', INT % ('sin(x)^2', 0, 'pi'), ['(1 - cos(2x))/2']),
    ('substitution', INT % ('cos(x)/(1 + sin(x)^2)', 0, 'pi/2'), ['sin(x)', 'integral(1/(1 + t^2), t, 0, 1)']),
]
# every one is false, or true without the side condition that the conclusion needs: none may be applied
BAD = [
    ('telescope', SUM % '1/(k*(k+1))', ['1/k']),
    ('telescope', SUM % '1/(k*(k+1))', ['-1/k + 1/10^30*k']),
    ('telescope', 'sum(1/(k*(k+1)) for k in 1..100 if k > 3)', ['-1/k']),
    ('telescope', 'sum(1/((k-5)*(k-4)) for k in 1..100)', ['-1/(k-5)']),  # a pole in the range
    ('reflect', INT % ('sin(x)^4/(sin(x)^4 + cos(x)^4)', 0, 'pi/2'), ['2']),
    ('reflect', INT % ('1/x - 1/(1 - x)', 0, 1), ['0']),      # the identity holds; the integral does not exist
    ('reflect', INT % ('tan(x)', 0, 'pi'), ['0']),            # the same, at an inner point
    ('antiderivative', INT % ('sin(x)^2', 0, 'pi'), ['x/2 - sin(2x)/2']),
    ('antiderivative', INT % ('1', 0, 1), ['x + floor(x)']),  # F' = f inside, F jumps at an end
    ('antiderivative', INT % ('1/x^2', -1, 1), ['-1/x']),
    ('antiderivative', INT % ('x', 0, 1), ['integral(x, x, 0, 1)']),
    ('periodic', SUM % 'cos(pi*k/3)', ['3']),
    ('periodic', SUM % 'k', ['1']),
    ('periodic', SUM % 'cos(pi*k/3)', ['0']),
    ('rewrite', INT % ('sin(x)^2', 0, 'pi'), ['(1 - cos(2x))/2 + 1/10^30']),
    ('rewrite', SUM % 'k', ['k + sin(pi*k)']),                # equal at the terms, not proved on the reals
    ('substitution', INT % ('cos(x)/(1 + sin(x)^2)', 0, 'pi/2'), ['sin(x)', 'integral(1/(1 + t^2), t, 0, 2)']),
    ('nonsense', INT % ('x', 0, 1), ['x']),
]


def apply(rule, target, params):
    ev = Ev({}, {}, {}, time.time() + 20, 'interval')
    return conclude.apply(ev, rule, P(target), [P(p) for p in params])


def rules():
    bad = 0
    for rule, target, params in GOOD + BAD:
        good = (rule, target, params) in GOOD
        out = apply(rule, target, params)
        if (out is not None) != good:
            bad += 1
            print('FAIL %s %s %s -> %s' % (rule, target, params, out))
    # a letter that is bound in the sum and also named by the question: written in, it would change the sum
    ev = Ev({}, {'k': P('3')}, {}, time.time() + 20, 'interval')
    if conclude.apply(ev, 'periodic', P(SUM % 'k'), [P('1')]) is not None:
        bad += 1
        print('FAIL a let overwrote the letter of a sum')
    # an operator that reads its arguments as written is never rewritten inside
    from quod import strategy
    for text in ('substitution(sin(x), integral(cos(x), x, 0, 1), integral(1, t, 0, 1))', 'identity(sum(k for k in 1..3), 6, x)'):
        if list(strategy.targets(P(text))):
            bad += 1
            print('FAIL a target inside %s' % text)
    print('rules: %d true proposals, %d false ones, %d wrong' % (len(GOOD), len(BAD), bad))
    return bad


def number(text):
    """The value shown in an answer: a fraction, a decimal, with or without (+/- e)."""
    m = re.match(r'^(-?[\d.eE+-]+?)(?:/(\d+))?(?: \(\+/- ([\d.e+-]+)\))?$', text)
    v = int(m[1]) / int(m[2]) if m[2] else float(m[1])
    return v, float(m[3] or 0)


def gate():
    from quod import strategy
    right, wrong, levels = 0, 0, []
    for r in strategy.run_file(os.path.join(ROOT, 'tests', 'strategy.flk')):
        ok = False
        if r['status'] == 'ANSWERED':
            v, err = number(r['answer'])
            ok = abs(v - KEYS[r['q']]) <= err + 1e-9 * abs(KEYS[r['q']])
            right, wrong = right + ok, wrong + (not ok)
        print('%s %s %s %s %s %.1fs %s' % ('ok  ' if ok else 'FAIL', r['q'], r['level'], r['answer'] or r['status'],
              [s[0] for s in r.get('strategies', [])], r['time'], r.get('detail') or ''), flush=True)
    print('gate: %d of %d solved, %d wrong' % (right, len(KEYS), wrong))
    return len(KEYS) - right


if __name__ == '__main__':
    bad = rules()
    if sys.argv[1:] != ['rules']:
        bad += gate()
    sys.exit(1 if bad else 0)
