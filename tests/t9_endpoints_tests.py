"""Search boxes may overlap an endpoint. A solution needs proven membership."""
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from quod import program


def run(src):
    shared, (q,) = program.parse_program('question demo\n' + src + '\nend')
    return program.run_question(q, shared)


class Domains(unittest.TestCase):
    def test_review(self):
        shared, qs = program.parse_program((ROOT/'tests/review/t9.quod').read_text(encoding='utf8'))
        expected = dict(N1='0', N2='false', N3='[]', N4='true', N5='0', N6=None, N7='1')
        self.assertEqual({q.qid for q in qs if q.qid.startswith('N')}, set(expected))
        for q in qs:
            if q.qid in expected:
                with self.subTest(q=q.qid):
                    r = program.run_question(q, shared)
                    self.assertEqual(r['answer'], expected[q.qid], r)
                    if q.qid == 'N6':
                        self.assertIn('no solution', r['detail'])
                    elif q.qid == 'N7':
                        self.assertEqual((r['option'], r['value']), (1, '0'))

    def test_controls(self):
        for domain, given, answer in [
                ('[0,pi)', 'sin(x)=0', '1'), ('(0,pi]', 'cos(x)=-1', '1'),
                ('[0,sqrt(2))', 'x^2=2', '0'), ('[0,sqrt(2)]', 'x=1.4142135623730950', '1'),
                ('[0,ln(e)]', 'x=1', '1'), ('[0,1/3]', 'x=1/3', '1'),
                ('(sqrt(2),2]', 'x=1.4142135623730950', '0')]:
            with self.subTest(domain=domain):
                r = run(f'var x in {domain}\ngiven {given}\nfind n = count x\nanswer n')
                self.assertEqual(r['answer'], answer, r)
                if domain == '[0,pi)':
                    self.assertEqual(r['level'], 'TESTED')

    def test_cluster(self):
        for kind in ('count x', 'solutions x', 'value x'):
            with self.subTest(kind=kind):
                r = run(f'var x in [0,sqrt(2)]\ngiven x^2=2.0000000000000001\nfind n = {kind}\nanswer n')
                self.assertEqual(r['status'], 'INCONCLUSIVE', r)

    def test_uncertain(self):
        for kind in ('count x', 'solutions x', 'value x'):
            r = run(f'var x in [0,pi]\ngiven x=3.1415926535897933\nfind n = {kind}\nanswer n')
            self.assertIn((r['status'], r.get('answer')), [('INCONCLUSIVE', None), ('ERROR', None),
                          ('ANSWERED', '0'), ('ANSWERED', '[]')], r)


if __name__ == '__main__':
    unittest.main(verbosity=2)
