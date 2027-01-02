from fractions import Fraction
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from t5_cases import CASES, WARNING, Review, run
from quod.evaluate import Ev, _memo_key
from quod.interval import I
from quod.parse import parse_expr
from quod import polys


def value(text):
    return Ev().ev(parse_expr(text), {})


def evaluations(args):
    body = parse_expr('v')

    class Count(Ev):
        calls = 0

        def ev(self, e, env):
            if e is body:
                self.calls += 1
            return super().ev(e, env)

    ev = Count({'keep': (['v'], body)})
    call = parse_expr('keep(arg)')
    for v in args:
        ev.ev(call, {'arg': v})
    return ev.calls


class HelperKeys(Review):
    def test_distinct_roots(self):
        self.answer(run(CASES['M1']), '[true, false]', 'EXACT')
        reverse = CASES['M1'].replace('f(a),f(b)', 'f(b),f(a)')
        self.answer(run(reverse), '[false, true]', 'EXACT')

    def test_count(self):
        self.answer(run(CASES['M2']), '1', 'EXHAUSTIVE')

    def test_refusal(self):
        self.refused(run(CASES['M3']))

    def test_warning(self):
        row = run(CASES['M4'])
        self.answer(row, '[7, 0]', 'EXACT')
        self.assertEqual(row.get('warnings'), [WARNING])

    def test_calls(self):
        a = value('realroots(3*x-1,x)[0]')
        b = value('realroots(x-1/3-1/10^17,x)[0]')
        self.assertEqual((a.lo, a.hi), (b.lo, b.hi))
        self.assertEqual(b.exact - a.exact, Fraction(1, 10**17))
        neg, pos = value('realroots(x^2-2,x)')
        near = Fraction(14142135623730951, 10**16)
        sqrt2 = Ev(mode='interval').ev(parse_expr('sqrt(2)'), {})
        for v in (pos, sqrt2):
            self.assertLessEqual(max(v.lo, I.of(near).lo), min(v.hi, I.of(near).hi))
        for name, args, expected in [
                ('equal rational', [Fraction(1, 3)]*4, 1),
                ('single point', [I(1.25)]*4, 1),
                ('same known', [a]*4, 1),
                ('two known', [a, b, b, a], 2),
                ('nested known', [[[a]], [[b]], [[b]], [[a]]], 2),
                ('irrational roots', [neg, pos, pos, neg], 4),
                ('sqrt and rational', [sqrt2, near, sqrt2, near], 3),
                ('nested interval', [[pos], [pos]], 2)]:
            with self.subTest(name=name):
                got = evaluations(args)
                print(name, len(args), 'calls,', got, 'evaluations')
                self.assertEqual(got, expected)

    def test_uncertain(self):
        class Other(I):
            pass
        for v in [*value('realroots(x^2-2,x)'), I(1., 2.), I(float('inf')), Other(2.), polys.Known(0.)]:
            with self.subTest(v=v):
                self.assertIsNone(_memo_key(v))
                self.assertIsNone(_memo_key([[v]]))


if __name__ == '__main__':
    unittest.main(verbosity=2)
