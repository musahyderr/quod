from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from t4_cases import CASES, Review, run

WARNING = 'Real roots only. This polynomial also has non-real roots.'


class LazyRoots(Review):
    def test_skipped(self):
        for name in ('F1', 'Fcontrol'):
            with self.subTest(name=name):
                self.answer(run(CASES[name]), '1', 'EXHAUSTIVE')

    def test_taken(self):
        src = CASES['F1'].replace('cases(true,1,len(r))', 'cases(false,1,1+len(r))')
        self.refused(run(src))
        noted = src.replace('question F1', 'question F1\nnote reading: real roots only')
        self.answer(run(noted), '1', 'EXHAUSTIVE')

    def test_counter_warning(self):
        for op in ('countroots', 'countroots_mult'):
            for take in (False, True):
                with self.subTest(op=op, take=take):
                    src = CASES['F1'].replace('realroots', op).replace('len(r)', '1+r')
                    row = run(src.replace('true', 'false') if take else src)
                    self.answer(row, '1', 'EXHAUSTIVE')
                    self.assertEqual(row.get('warnings', []), [WARNING] if take else [])

    def test_indirect_expensive(self):
        src = CASES['F1'].replace('r := realroots(z^2+1,z)',
                                  'g(y) := realroots(z^2+y,z)\na := g(1)\nr := len(a)' + '+0'*30)
        src = src.replace('len(r)', '1+r')
        self.answer(run(src), '1', 'EXHAUSTIVE')
        self.refused(run(src.replace('true', 'false')))


if __name__ == '__main__':
    unittest.main(verbosity=2)
