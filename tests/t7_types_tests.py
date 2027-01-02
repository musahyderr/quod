"""Chat 2's final 1.4.0 review: truth values made by shortcuts, bound variables, and type checks."""
from pathlib import Path
import re
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from quod import bounds, program
from quod.parse import parse_expr

source = (ROOT / 'tests/review/t7.quod').read_text(encoding='utf8')
CASES = {block.split()[1]: block for block in re.findall(r'(?ms)^question .*?^end$', source)}


def run_text(text):
    shared, (q,) = program.parse_program(text)
    return program.run_question(q, shared)


def refused(row):
    return row['status'] in ('ERROR', 'INCONCLUSIVE') and row['answer'] is None


class TruthNames(unittest.TestCase):
    def test_true_and_false_cannot_be_redefined(self):
        for name in ('E1', 'E2', 'E3', 'E4'):
            with self.subTest(name=name):
                row = run_text(CASES[name])
                self.assertEqual(row['status'], 'ERROR', row)
                self.assertIn('true and false', row['detail'])

    def test_every_binding_form(self):
        for body in ('true := 1\nanswer 1', 'f(false) := 1\nanswer f(2)', 'var true in 0..1\nfind c = count true\nanswer c',
                     'answer sum(1 for true in [1])', 'answer integral(1, false, 0, 1)'):
            with self.subTest(body=body):
                row = run_text('question q\n%s\nend' % body)
                self.assertEqual(row['status'], 'ERROR', row)

    def test_shortcuts_give_truth_values(self):
        # The bound shortcut must produce a truth value, never a name to look up again.
        e = bounds.settled(parse_expr('m=0'), {'m': lambda c: True}, {}, {})
        self.assertEqual(e, ('const', True))
        e = bounds.settled(parse_expr('m!=0'), {'m': lambda c: True}, {}, {})
        self.assertEqual(e, ('const', False))

    def test_plain_true_still_works(self):
        for text, answer in (('answer [true, false, 1=1]', '[true, false, true]'), ('answer all(k>0 for k in [1,2])', 'true')):
            with self.subTest(text=text):
                row = run_text('question q\n%s\nend' % text)
                self.assertEqual(row['answer'], answer, row)


class BoundVariables(unittest.TestCase):
    def test_integral_variable_is_its_own(self):
        row = run_text(CASES['L1'])
        self.assertEqual(row['status'], 'ANSWERED', row)
        first, second = row['answer'].strip('[]').split(', ', 1)
        self.assertEqual(first, 'true')
        self.assertTrue(second.startswith('0'), row)

    def test_renamed_control(self):
        row = run_text(CASES['L1'].replace('cases(m=0,1,0),m,1,2', 'cases(t=0,1,0),t,1,2'))
        self.assertTrue(row['answer'].startswith('[true, 0'), row)


class ExpansionTypes(unittest.TestCase):
    def test_single_term_keeps_type_check(self):
        for name in ('U1', 'U2', 'U3'):
            with self.subTest(name=name):
                self.assertTrue(refused(run_text(CASES[name])), run_text(CASES[name]))

    def test_valid_single_terms(self):
        for given, want in (('sum(k for k in [1])=1', '1'), ('prod(k for k in [2])=2', '1'),
                            ('all(k=1 for k in [1])=true', '1'), ('sum(k for k in [5])=1', '0')):
            with self.subTest(given=given):
                row = run_text('question q\nvar x in 1..1\ngiven %s\nfind c = count x\nanswer c\nend' % given)
                self.assertEqual((row['status'], row['answer']), ('ANSWERED', want), row)


class NumbersAreNotTruth(unittest.TestCase):
    def test_interval_retry(self):
        for name in ('N1', 'N2'):
            with self.subTest(name=name):
                self.assertTrue(refused(run_text(CASES[name])), run_text(CASES[name]))

    def test_exact_mode_too(self):
        for text in ('all(k for k in [0])', 'all(k for k in [2])', 'sum(1 for k in [0] if k)', 'sum(1 for k in [3] if k)'):
            with self.subTest(text=text):
                self.assertTrue(refused(run_text('question q\nanswer %s\nend' % text)))

    def test_truth_values_still_fine(self):
        for text, want in (('[sqrt(2), all(k>0 for k in [0])]', 'false'), ('[sqrt(2), sum(1 for k in [0] if k=0)]', '1')):
            with self.subTest(text=text):
                row = run_text('question q\nanswer %s\nend' % text)
                self.assertEqual(row['status'], 'ANSWERED', row)
                self.assertTrue(row['answer'].endswith(want + ']'), row)


if __name__ == '__main__':
    unittest.main()
