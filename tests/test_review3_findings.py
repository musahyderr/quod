"""Review 3 regressions for the maths branch at f3d13c5.

Run one case with python -I -B tests/test_review3_findings.py NearEqual.test_q111
"""
from fractions import Fraction as Q
from pathlib import Path
import re
import sys
import unittest

from flint import arb, ctx

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE.parent / 'bench')]
from quod import program
from strict_score import Key, verdict


# Enclose the exact distance independently of the engine precision.
with ctx.workprec(180):
    SQRT17 = arb(17).sqrt()


class ReviewCase(unittest.TestCase):
    def assertAnswer(self, qid, truth, *, control_for=None):
        # Controls share a file with their finding. Parse and run only the requested block.
        path = HERE / 'review3' / f'q{control_for or qid}.flk'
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


class NearEqual(ReviewCase):

    def test_q111(self):
        self.assertAnswer('111', 'false')

    def test_q112(self):
        self.assertAnswer('112', 'true', control_for='111')

    def test_q114(self):
        self.assertAnswer('114', 'false')

    def test_q115(self):
        self.assertAnswer('115', 'false')

    def test_q117(self):
        self.assertAnswer('117', 'true', control_for='115')

    def test_q116(self):
        self.assertAnswer('116', 'false')

    def test_q118(self):
        self.assertAnswer('118', 'false')

    def test_q120(self):
        self.assertAnswer('120', 'true', control_for='118')

    def test_q119(self):
        self.assertAnswer('119', 'false')

    def test_q123(self):
        self.assertAnswer('123', 1)

    def test_q124(self):
        self.assertAnswer('124', 1, control_for='123')

    def test_q210(self):
        self.assertAnswer('210', 'false')

    def test_q211(self):
        self.assertAnswer('211', 'false')

    def test_q410(self):
        self.assertAnswer('410', 'false')

    def test_q412(self):
        self.assertAnswer('412', 'false')


class IntegerExtrema(ReviewCase):

    def test_q110(self):
        self.assertAnswer('110', [0, 1])

    def test_q206(self):
        self.assertAnswer('206', [0, 4])

    def test_q207(self):
        self.assertAnswer('207', 4, control_for='206')

    def test_q208(self):
        self.assertAnswer('208', [0, 4], control_for='206')

    def test_q209(self):
        self.assertAnswer('209', [1, 4])

    def test_q212(self):
        self.assertAnswer('212', 1, control_for='209')

    def test_q213(self):
        self.assertAnswer('213', 8)

    def test_q306(self):
        self.assertAnswer('306', [1, SQRT17])

    def test_q309(self):
        self.assertAnswer('309', SQRT17, control_for='306')

    def test_q406(self):
        self.assertAnswer('406', [0, 16])

    def test_q407(self):
        self.assertAnswer('407', 0, control_for='406')

    def test_q413(self):
        self.assertAnswer('413', 'true')

    def test_q512(self):
        self.assertAnswer('512', [Q(7, 3), 4])

    def test_q509(self):
        self.assertAnswer('509', Q(7, 3), control_for='512')

    def test_q513(self):
        self.assertAnswer('513', [0, Q(25, 4)])

    def test_q514(self):
        self.assertAnswer('514', 0, control_for='513')

    def test_q612(self):
        self.assertAnswer('612', ['true', 'true', 'false'])

    def test_q615(self):
        self.assertAnswer('615', 'false', control_for='612')


if __name__ == '__main__':
    unittest.main()
