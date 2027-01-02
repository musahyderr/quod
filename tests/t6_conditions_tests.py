from fractions import Fraction
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from t6_cases import CASES, Ev, parse_expr, reduce, run, symdiff
from quod.evaluate import Inconclusive, MemoEv, NoValue
from quod.interval import I
from quod import program, root_scope


class RationalConditions(unittest.TestCase):
    def test_solver(self):
        for name in ('I1', 'I2'):
            with self.subTest(name=name):
                row = run(name)
                self.assertEqual((row['status'], row['answer']), ('ANSWERED', '1'), row)
                self.assertFalse(row.get('warnings'))

    def test_direct(self):
        for name in ('I3', 'I4'):
            with self.subTest(name=name):
                row = run(name)
                self.assertEqual((row['status'], row['level']), ('ANSWERED', 'BOUNDED'), row)
                mid, radius = row['answer'].rstrip(')').split(' (+/- ')
                m, r = Fraction(mid), Fraction(radius)
                self.assertGreater(m - r, 0)
                self.assertLessEqual((m - r)**2, 2)
                self.assertGreaterEqual((m + r)**2, 2)
                self.assertLess(r, Fraction(1, 10**8))
                self.assertFalse(row.get('warnings'))

    def test_selected_arm(self):
        for cond, value in [('1/3=1/3', 7), ('1/3>0.333333333333333333', 7),
                            ('1/3!=1/3', 9), ('-1=-1', 7), ('-(1/3)=-1/3', 7),
                            ('(1/3+1/6)*2-1=0', 7), ('2^(-3)=1/8', 7),
                            ('1/3<=1/3<2^3', 7), ('2^256>1', 7),
                            ('not (1/3=1/3) or 1=2', 9), ('1/3=1/3 and 2>1', 7)]:
            with self.subTest(cond=cond):
                tree = parse_expr('cases(' + cond + ',7,9)')
                self.assertEqual(reduce(tree), parse_expr(str(value)))
                self.assertEqual(Ev().ev(tree, {}), value)
                for ev in (Ev(mode='interval'), MemoEv(Ev(mode='interval'))):
                    v = ev.ev(tree, {})
                    self.assertEqual((v.lo, v.hi, ev.mode), (value, value, 'interval'))

    def test_runtime_only(self):
        # The callback must never run for unchecked or undefined arithmetic.
        for cond in ('1/0=0', '0^(-1)=0', '0^0=1', '0^0', '0*(1/0)=0',
                     '1=2 and 1/0=0', '1=1 or 1/0=0', '2^100000>0', '10^(10^6)>0',
                     '2^257>0', '2^(-257)>0', '10^256>0', '(1/10)^256>0',
                     '1' + '0'*32 + '^1>0', '4^(1/2)=2', 'x>0', 'f(1)=1'):
            with self.subTest(cond=cond):
                tree = parse_expr('cases(' + cond + ',7,9)')
                self.assertEqual(symdiff.peval(tree, lambda e: self.fail(str(e))), tree)

    def test_unchanged_runtime(self):
        for cond in ('1/0=0', '0^(-1)=0', '0*(1/0)=0', '1=2 and 1/0=0', '1=1 or 1/0=0'):
            with self.subTest(cond=cond), self.assertRaises(NoValue):
                Ev().ev(reduce(parse_expr('cases(' + cond + ',7,9)')), {})
        for cond, result in [('0^0=1', 7), ('0^0', 9), ('2^100000>0', 7), ('10^(10^6)>0', 7)]:
            with self.subTest(cond=cond):
                self.assertEqual(Ev().ev(reduce(parse_expr('cases(' + cond + ',7,9)')), {}), result)

    def test_possible_arm_retained(self):
        tree = parse_expr('cases(x>0,7,1/3=1/3,9,1/0)')
        self.assertEqual(symdiff.peval(tree, lambda e: self.fail(str(e))), tree)
        v = Ev(mode='interval').ev(tree, {'x': I(-1., 1.)})
        self.assertEqual((v.lo, v.hi), (7, 9))

    def test_live_root_checks(self):
        for name in ('I3', 'I4'):
            for condition in ('1/3!=1/3', 'x>0', '0>1/3'):
                with self.subTest(name=name, condition=condition):
                    src = CASES[name].replace('1/3=1/3', condition)
                    _, (q,) = program.parse_program(src)
                    scope = root_scope.Scope(q)
                    token = root_scope.current.set(scope)
                    try:
                        ev = Ev(mode='interval')
                        env = {'x': I(-1., 1.)}
                        if name == 'I3':
                            with self.assertRaises(Inconclusive):
                                ev.ev(q.answer, env)
                            self.assertEqual(scope.failure, root_scope.REFUSAL)
                        else:
                            ev.ev(q.answer, env)
                            self.assertEqual(scope.warning, root_scope.WARNING)
                    finally:
                        root_scope.current.reset(token)


if __name__ == '__main__':
    unittest.main(verbosity=2)
