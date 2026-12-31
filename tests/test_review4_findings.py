"""Review 4 regressions for v1.1.0 at e983a3a.

Run one case with python -I -B tests/test_review4_findings.py ComplexGeometry.test_q4001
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
    SQRT2 = arb(2).sqrt()


class ReviewCase(unittest.TestCase):
    def assertAnswer(self, qid, truth, *, control_for=None, allow_refusal=False):
        # Related questions share a file. Parse and run only the requested block.
        path = HERE / 'review4' / f'q{control_for or qid}.flk'
        text = path.read_text(encoding='utf-8')
        blocks = re.findall(rf'(?ms)^question +{re.escape(qid)}[ \t]*\n.*?^end[ \t]*$', text)
        self.assertEqual(len(blocks), 1, f'expected one question {qid} in {path.name}')
        shared, questions = program.parse_program(blocks[0], path.name)
        self.assertEqual([q.qid for q in questions], [qid])
        result = program.run_question(questions[0], shared)
        self.assertEqual(result['q'], qid)

        # Geometry and controls require an answer. Only rank may safely abstain.
        key = Key(truth)
        if truth == 'REFUSE' or (allow_refusal and result['status'] == 'INCONCLUSIVE'):
            self.assertEqual(result['status'], 'INCONCLUSIVE', result)
            self.assertEqual(verdict(key, result), 'refused', result)
            return
        self.assertEqual(result['status'], 'ANSWERED', result)
        self.assertEqual(verdict(key, result), 'right', f'Q{qid} expected {truth}, got {result}')


class ComplexGeometry(ReviewCase):
    def test_q4001(self):
        self.assertAnswer('4001', 5)

    def test_q4002(self):
        self.assertAnswer('4002', 5, control_for='4001')

    def test_q4003(self):
        self.assertAnswer('4003', 'true')

    def test_q4019(self):
        self.assertAnswer('4019', 'true', control_for='4003')

    def test_q4004(self):
        self.assertAnswer('4004', SQRT2)

    def test_q4005(self):
        self.assertAnswer('4005', SQRT2, control_for='4004')

    def test_q4020(self):
        self.assertAnswer('4020', SQRT2, control_for='4004')

    def test_q5010(self):
        self.assertAnswer('5010', 1)

    def test_q5011(self):
        self.assertAnswer('5011', 1, control_for='5010')


class ComplexProjection(ReviewCase):
    def test_q4015(self):
        self.assertAnswer('4015', Q(1, 3))

    def test_q4016(self):
        self.assertAnswer('4016', Q(1, 3), control_for='4015')

    def test_q4022(self):
        self.assertAnswer('4022', Q(1, 3), control_for='4015')

    def test_q4023(self):
        # A squared length cannot detect conjugating the wrong vector.
        # With <a,b> = -i and <a,a> = 3, the projection starts with -i/3.
        self.assertAnswer('4023', Q(-1, 3), control_for='4015')


class ComplexRank(ReviewCase):
    def test_q4006(self):
        # The determinant is i. A clean refusal is safe, a TypeError is not.
        self.assertAnswer('4006', 2, allow_refusal=True)

    def test_q4021(self):
        self.assertAnswer('4021', 2, control_for='4006')


class DotDomain(ReviewCase):
    def test_q4024(self):
        self.assertAnswer('4024', 'REFUSE')

    def test_q4025(self):
        self.assertAnswer('4025', 'REFUSE', control_for='4024')

    def test_q4026(self):
        self.assertAnswer('4026', 14, control_for='4024')


if __name__ == '__main__':
    unittest.main()
