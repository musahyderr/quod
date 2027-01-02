from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from t5_cases import CASES, WARNING, Review, run
from quod import program
from quod import symdiff
from quod.evaluate import Ev
from quod.interval import I
from quod.parse import parse_expr


class OrderedCases(Review):
    def test_skipped(self):
        for name in ('S1', 'S2', 'S3', 'S4'):
            with self.subTest(name=name):
                row = run(CASES[name])
                self.answer(row, '1', 'EXHAUSTIVE')
                self.assertFalse(row.get('warnings'))

    def test_taken(self):
        for name in ('S1', 'S2', 'S3', 'S4'):
            for cond in ('false', '1=2'):
                with self.subTest(name=name, condition=cond):
                    src = CASES[name].replace('cases(true,', 'cases(' + cond + ',')
                    row = run(src)
                    if name in ('S1', 'S2'):
                        self.refused(row)
                        noted = src.replace('\n', '\nnote reading: real roots only\n', 1)
                        if name == 'S1':
                            # A name can be shadowed, so leave 'false' to runtime.
                            # Its empty sum is exhaustive. A literal 1=2 can be
                            # folded and then the unrolled sum is exactly zero.
                            _, (q,) = program.parse_program(noted)
                            ev = Ev(q.defs, q.lets)
                            self.assertEqual(ev.ev(q.givens[0][2][1], {}), 0)
                            self.assertEqual(ev.level(), 'EXHAUSTIVE')
                            self.answer(run(noted), '0', ev.level() if cond == 'false' else 'EXACT')
                        else:
                            self.answer(run(noted), '1', 'EXHAUSTIVE')
                    else:
                        self.answer(row, '1', 'EXHAUSTIVE')
                        self.assertEqual(row.get('warnings'), [WARNING])

    def test_runtime_agreement(self):
        # The second condition can itself be evaluated during specialization.
        # It must not be probed once the first condition stops the scan.
        for cond, value in (('1=1', 7), ('1=2', 9), ('true', 7), ('false', 9),
                            ('x>0', None), ('1/0=0', None)):
            with self.subTest(cond=cond):
                tree = parse_expr('cases(' + cond + ',7,1=1,9,11)')
                env = {'x': I(-1., 1.)}
                seen = []

                def closed(e):
                    seen.append(e)
                    try:
                        return 'ok', Ev().ev(e, env)
                    except Exception:
                        return None

                def runtime(e):
                    try:
                        return 'value', Ev().ev(e, env)
                    except Exception as error:
                        return type(error).__name__, str(error)

                reduced = symdiff.peval(tree, closed)
                self.assertEqual(runtime(reduced), runtime(tree))
                if value is None:
                    self.assertEqual(reduced, tree)
                    self.assertNotIn(tree[2][2], seen)
                    self.assertEqual(runtime(tree)[0], 'Inexact' if cond == 'x>0' else 'NoValue')
                else:
                    self.assertEqual(runtime(tree), ('value', value))
                    if cond in ('1=1', '1=2'):
                        self.assertEqual(reduced, parse_expr(str(value)))

    def test_no_speculation(self):
        for cond in ('true', '1=1', 'x>0', '1/0=0'):
            with self.subTest(cond=cond):
                tree = parse_expr('cases(' + cond + ',7,sum(k for k in 1..3))')
                seen = []

                def closed(e):
                    seen.append(e)
                    try:
                        return 'ok', Ev().ev(e, {})
                    except Exception:
                        return None

                symdiff.peval(tree, closed)
                self.assertNotIn(tree[2][2][3][0][1], seen)

    def test_runtime_only(self):
        # A call could be sampled. Even a Boolean reply from a probe is
        # insufficient to remove either arm of an unproved condition.
        for source in ('cases(p(0),1,2)', 'cases(1/0=0,1,2)', 'cases(x>0,1,2)'):
            with self.subTest(source=source):
                tree = parse_expr(source)
                self.assertEqual(symdiff.peval(tree, lambda e: ('ok', True)), tree)

    def test_shadowed_and_unknown(self):
        tree = parse_expr('cases(true,1,2)')
        folded = symdiff.peval(tree, lambda e: ('ok', True))
        self.assertEqual(Ev().ev(folded, {'true': False}), 2)
        tree = parse_expr('cases(1=2,7,2=2,9,11)')
        for unresolved in (None, ('ok', None), ('ok', 0)):
            with self.subTest(reply=unresolved):
                self.assertEqual(symdiff.peval(tree, lambda e: unresolved), tree)


if __name__ == '__main__':
    unittest.main(verbosity=2)
