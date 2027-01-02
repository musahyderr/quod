from fractions import Fraction
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from t6_cases import CASES, Ev, parse_expr, reduce, run, symdiff
from quod import explain, program
from quod.evaluate import FlkError, _memo_key


class BooleanUnrolling(unittest.TestCase):
    def test_used_and_unused(self):
        for name in ('B1n', 'B2', 'B3', 'B4', 'B5', 'B6'):
            with self.subTest(name=name):
                row = run(name)
                self.assertEqual((row['status'], row['answer']), ('ANSWERED', '1'), row)
                warnings = ['Real roots only. This polynomial also has non-real roots.']
                self.assertEqual(row.get('warnings', []), warnings if name == 'B2' else [])

    def test_empty_all_ignores_user_true(self):
        # An empty 'all' is the truth value true, never the user's name 'true'.
        self.assertEqual(reduce(parse_expr('all(j=0 for j in [1] if j=0)')), ('const', True))
        body = 'var x in [0,2]\ngiven x=sum(cases(k,sqrt(2),3) for k in [all(j=0 for j in [1] if j=0)])\nfind c = count x\nanswer c\nend'
        shared, (q,) = program.parse_program('question plain\n' + body)
        row = program.run_question(q, shared)
        self.assertEqual((row['status'], row['answer']), ('ANSWERED', '1'), row)
        # Since ledger entry 56, redefining true is itself an error.
        shared, (q,) = program.parse_program('question shadow\ntrue := false\n' + body)
        row = program.run_question(q, shared)
        self.assertEqual((row['status'], row['answer']), ('ERROR', None), row)

    def test_live_refusal(self):
        row = run('B1')
        self.assertEqual(row['status'], 'INCONCLUSIVE', row)
        self.assertIsNone(row['answer'])
        self.assertIn('This polynomial has non-real roots.', row['detail'])

    def test_invalid_comparison(self):
        row = run('B7')
        self.assertIn(row['status'], ('ERROR', 'INCONCLUSIVE'), row)
        self.assertIsNone(row['answer'])
        self.assertFalse(row.get('k1_mark'))
        tree = parse_expr('sum(cases(k=1,1,2) for k in [true])')
        for e in (tree, reduce(tree)):
            with self.assertRaisesRegex(FlkError, 'truth value is compared with a number'):
                Ev().ev(e, {})

    def test_sources_and_filter(self):
        _, (q,) = program.parse_program('question letlist\nr := [true, false]\nanswer 1\nend')
        for source, expected in [('[true]', 1), ('[false]', 4), ('[1=1, 2=3]', 5),
                                 ('r', 5), ('[true, false] if k', 1)]:
            with self.subTest(source=source):
                tree = parse_expr('sum(cases(k,1,4) for k in ' + source + ')')
                reduced = reduce(tree, q.lets)
                self.assertNotEqual(tree, reduced)
                for e in (tree, reduced):
                    self.assertEqual(Ev(lets=q.lets).ev(e, {}), expected)

    def test_types_survive(self):
        tree = parse_expr('list(k for k in [true,1,false,0])')
        folded = reduce(tree)
        self.assertEqual(folded[0], 'list')
        for mode in ('exact', 'interval'):
            items = Ev(mode=mode).ev(folded, {'true': False, 'false': True})
            self.assertIs(items[0], True)
            self.assertIs(items[2], False)
            for v, n in zip(items[::2], items[1::2]):
                self.assertEqual(_memo_key(v), ('b', v))
                self.assertNotEqual(_memo_key(v), _memo_key(n))
        self.assertNotEqual(_memo_key(True), _memo_key(Fraction(1)))

    def test_non_rational_items(self):
        tree = parse_expr('sum(cases(1=1,k,2) for k in [1,[2]])')
        seen = []
        self.assertEqual(symdiff.peval(tree, lambda e: seen.append(e) or ('ok', Ev().ev(e, {}))), tree)
        self.assertEqual(seen, [tree[3][0][1]])

    def test_no_numeric_shortcuts(self):
        for s in ('[7,8][true]', 'sum([7,8][k] for k in [true])'):
            with self.subTest(source=s), self.assertRaisesRegex(FlkError, 'expected an integer'):
                Ev().ev(reduce(parse_expr(s)), {})
        tree = ('call', 'cases', [('cmp', ['='], [('num', True), symdiff.ONE]), symdiff.ONE, symdiff.ZERO])
        self.assertEqual(symdiff.peval(tree, lambda e: ('ok', True)), tree)

    def test_display(self):
        for name, src in CASES.items():
            if name.startswith('B'):
                with self.subTest(name=name):
                    shared, (q,) = program.parse_program(src)
                    views = (run(name), explain.restate(q, shared), explain.explain_text(src, set()))
                    self.assertNotIn("'const',", str(views))


if __name__ == '__main__':
    unittest.main(verbosity=2)
