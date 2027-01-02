from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from t4_cases import CASES, Review, run
from quod.evaluate import Ev, _let_deps, _def_free
from quod.parse import parse_expr
from quod.program import _on_integral


class Dependencies(Review):
    def test_roots(self):
        for name in ('R1', 'R2', 'R3', 'R4', 'Rcontrol'):
            with self.subTest(name=name):
                self.refused(run(CASES[name]))
        self.answer(run(CASES['R5']), '[2, []]', 'EXACT')

    def test_helper_memo(self):
        # The same call g(0) is reached under two different values of x.
        r = run("question q\nf(z) := z*x^2\ng(k) := f'(k)\nh(x) := g(0)\nanswer [h(2),h(3)]\nend")
        self.answer(r, '[4, 9]', 'EXACT')

    def test_scans(self):
        for call in ("f'(0)", "f''(0)", "f'''(0)", "deriv(f(z),z,0)", "slope__(f(z),z,0)"):
            with self.subTest(call=call):
                defs = {'f': (['z'], parse_expr('x*z^3')), 'g': (['k'], parse_expr(call))}
                lets = {'a': parse_expr('g(0)')}
                self.assertIn('x', _let_deps('a', lets, defs))
                self.assertIn('x', _def_free('g', lets, defs))

    def test_unresolved(self):
        for call in ("missing(0)", "missing'(0)", "missing''(0)"):
            with self.subTest(call=call):
                defs = {'g': (['t'], parse_expr(call))}
                self.assertIsNone(_let_deps('a', {'a': parse_expr('g(0)')}, defs))
                self.assertIsNone(_def_free('g', {}, defs))

    def test_integral(self):
        defs = {'f': (['z'], parse_expr('integral(t^2,t,0,z)'))}
        self.assertTrue(_on_integral(parse_expr("f''(3)"), defs, {}))

    def test_independent_once(self):
        class Counter(Ev):
            count = 0

            def ev(self, e, env):
                if e is self.lets['a']:
                    self.count += 1
                return super().ev(e, env)

        ev = Counter({'f': (['z'], parse_expr('z*3'))}, {'a': parse_expr("f'(0)+abs(-2)")})
        self.assertEqual([ev.name('a', {'x': v}) for v in (1, 2, 3, 4)], [5]*4)
        self.assertEqual(ev.count, 1)


if __name__ == '__main__':
    unittest.main(verbosity=2)
