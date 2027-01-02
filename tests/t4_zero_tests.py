from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from t4_cases import CASES, Review, run
from quod import factorsplit


class ConstantGiven(Review):
    def test_no_givens(self):
        src = 'question q\nvar x in R\nfind m = min x^2 - 2x + 4\nanswer m = 3\nend'
        self.answer(run(src), 'true', 'EXACT')

    def test_identity(self):
        self.refused(run(CASES['N5']))

    @unittest.skipIf(factorsplit.flint is None, 'optional FLINT')
    def test_zero(self):
        ctx = factorsplit.flint.fmpq_mpoly_ctx.get(('x',), 'lex')
        self.assertEqual(factorsplit.solved_for(ctx.from_dict({}), ['x']), [])

    def test_other_givens(self):
        for name in ('N1', 'N2', 'N3'):
            with self.subTest(name=name):
                row = run(CASES[name])
                self.answer(row, '0', 'TESTED')
                self.assertFalse(row.get('k1_mark') or row.get('elimination'))
        self.refused(run(CASES['N4']))

    def test_nonliteral_is_kept(self):
        src = CASES['N5'].replace('1=1', '1/x=1/x')
        row = run(src)
        self.assertNotIn('This polynomial has non-real roots.', row.get('detail', ''))
        self.assertNotIn('engine fault', row.get('detail', ''))


if __name__ == '__main__':
    unittest.main(verbosity=2)
