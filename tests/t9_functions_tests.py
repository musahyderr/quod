"""User functions have ordinary arguments, including names of built-ins."""
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from quod import program


def run(body):
    shared, (q,) = program.parse_program('question q\n' + body + '\nend')
    return program.run_question(q, shared)


class Functions(unittest.TestCase):
    def test_review(self):
        shared, qs = program.parse_program((ROOT/'tests/review/t9.quod').read_text(encoding='utf8'))
        want = dict(U1=3, U2=7, U3=7, U4=7, U5=3, U6=3)
        self.assertEqual({q.qid for q in qs if q.qid.startswith('U')}, set(want))
        for q in qs:
            if q.qid in want:
                with self.subTest(q=q.qid):
                    r = program.run_question(q, shared)
                    self.assertEqual(r['status'], 'ANSWERED', r)
                    self.assertEqual(float(r['answer']), want[q.qid], r)

    def test_names(self):
        for name in sorted(set(program.Ev.SPECIAL) | program.RULED_NAMES |
                           {n[2:] for n in dir(program.Ev) if n.startswith('b_')}):
            with self.subTest(name=name):
                r = run(f'{name}(x) := x+5\nanswer {name}(2)')
                self.assertEqual((r['answer'], r['level']), ('7', 'EXACT'), r)

    def test_generated_derivative(self):
        # An explicit call uses the helper. Prime syntax still differentiates.
        r = run("deriv(a,b,c) := 7\nf(t) := t^2\nanswer [deriv(1,2,3),f'(3)]")
        self.assertEqual(r['answer'], '[7, 6]', r)

    def test_direct_dispatch(self):
        defs = {'closed_form': (['a', 'b'], program.parse_expr('a+b'))}
        ev = program.Ev(defs)
        self.assertEqual(ev.ev(program.parse_expr('closed_form(1,2)'), {}), 3)

    def test_symbolic(self):
        for name in ('exp', 'sqrt', 'sin', 'det', 'closed_form', 'cases'):
            with self.subTest(name=name):
                r = run(f"{name}(x) := x^2\nf(t) := {name}(t)\nanswer f'(3)")
                self.assertEqual(r['answer'], '6', r)

    def test_contexts(self):
        for body, expected in [
                ('sqrt(x) := x+1\nvar x in [0,sqrt(3)]\ngiven x=4\nfind n = count x\nanswer n', '1'),
                ('exp(x) := -1\nanswer exp(2)>0', 'false'),
                ('sum(x) := x+1\nanswer sum(sum(k) for k in 1..2)', '5'),
                ('cases(x,y,z) := x+y+z\nanswer cases(1,2,3)', '6'),
                ('eigenvalues(x) := x\nfind call = count x\nvar x in 1..2\nanswer call', '2'),
                ('reading A: ln(t) := t\nreading A: answer ln(0)\nreading B: answer ln(1)', '0')]:
            with self.subTest(body=body):
                self.assertEqual(run(body)['answer'], expected)
        sh, (q,) = program.parse_program('sin(x) := x+1\nquestion q\nanswer sin(2)\nend')
        self.assertEqual(program.run_question(q, sh)['answer'], '3')

    def test_diagnostic(self):
        for name in ('localmaxima', 'localminima'):
            r = run(f'answer {name}(2)')
            self.assertIn(name + '(', r['detail'], r)


if __name__ == '__main__':
    unittest.main(verbosity=2)
