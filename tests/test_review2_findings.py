"""Review 2 regressions for the maths branch at 9ed20a6.

Run one case with python -I -B tests/test_review2_findings.py NameClashes.test_q109
"""
from fractions import Fraction as Q
from pathlib import Path
import re
import sys
import unittest

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE.parent / 'bench')]
from quod import program
from strict_score import Key, verdict


class ReviewCase(unittest.TestCase):
    def assertAnswer(self, qid, truth, *, control_for=None):
        # Each rename lives beside its finding. Parse and run only the requested block.
        path = HERE / 'review2' / f'q{control_for or qid}.flk'
        text = path.read_text(encoding='utf-8')
        blocks = re.findall(rf'(?ms)^question +{re.escape(qid)}[ \t]*\n.*?^end[ \t]*$', text)
        self.assertEqual(len(blocks), 1, f'expected one question {qid} in {path.name}')
        shared, questions = program.parse_program(blocks[0], path.name)
        self.assertEqual([q.qid for q in questions], [qid])
        result = program.run_question(questions[0], shared)
        self.assertEqual(result['q'], qid)

        # An explicit refusal is safe for a finding. Errors and lost controls fail.
        key = Key(truth)
        if control_for is None and result['status'] == 'INCONCLUSIVE':
            self.assertEqual(verdict(key, result), 'refused', result)
            return
        self.assertEqual(result['status'], 'ANSWERED', result)
        self.assertEqual(verdict(key, result), 'right', f'Q{qid} expected {truth}, got {result}')


class NameClashes(ReviewCase):
    def test_q109(self):
        self.assertAnswer('109', 7)

    def test_q110(self):
        self.assertAnswer('110', 7, control_for='109')

    def test_q209(self):
        self.assertAnswer('209', 2)

    def test_q210(self):
        self.assertAnswer('210', 2, control_for='209')

    def test_q306(self):
        self.assertAnswer('306', Q(1, 2))

    def test_q307(self):
        self.assertAnswer('307', Q(1, 2), control_for='306')

    def test_q308(self):
        self.assertAnswer('308', 12)

    def test_q309(self):
        self.assertAnswer('309', 12, control_for='308')

    def test_q408(self):
        self.assertAnswer('408', 4)

    def test_q409(self):
        self.assertAnswer('409', 4, control_for='408')

    def test_q508(self):
        self.assertAnswer('508', 6)

    def test_q509(self):
        self.assertAnswer('509', 6, control_for='508')

    def test_q609(self):
        self.assertAnswer('609', 2)

    def test_q610(self):
        self.assertAnswer('610', 2, control_for='609')


class ImaginaryCosh(ReviewCase):
    def test_q401(self):
        self.assertAnswer('401', 'true')

    def test_q406(self):
        self.assertAnswer('406', 3)


class EigenvalueOrder(ReviewCase):
    def test_q501(self):
        # Equal real parts give imaginary parts -1, 0, 1 in that order.
        self.assertAnswer('501', 0)


if __name__ == '__main__':
    unittest.main()
