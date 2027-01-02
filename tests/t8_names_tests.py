"""T8 review of reserved names, declarations and helper calls."""
from pathlib import Path
import re
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from quod import program

source = (ROOT / 'tests/review/t8.quod').read_text(encoding='utf8')
CASES = {block.split()[1]: block for block in re.findall(r'(?ms)^question .*?^end$', source)}


def run(text):
    shared, (q,) = program.parse_program(text)
    return program.run_question(q, shared)


class Review(unittest.TestCase):
    def reserved(self, text, name):
        row = run(text)
        self.assertEqual(row['status'], 'ERROR', row)
        self.assertIsNone(row['answer'])
        self.assertFalse(row.get('k1_mark') or row.get('elimination'))
        self.assertIn(name, row['detail'])
        self.assertIn('cannot be used as names', row['detail'])

    def answer(self, text, answer, level):
        row = run(text)
        self.assertEqual((row['status'], row['answer'], row['level']), ('ANSWERED', answer, level), row)
        return row


class Constants(Review):
    def test_series_and_extrema(self):
        for q in ('S1', 'S2', 'S3', 'S4', 'L2', 'L3', 'L4'):
            with self.subTest(q=q):
                self.reserved(CASES[q], 'pi' if q == 'L3' else 'e')

    def test_declarations(self):
        for name in ('e', 'pi', 'inf'):
            for body in ('@ := 1', '@(x) := x', 'f(@) := 1', 'derived @ := 1',
                         'var @ in R', 'find @ = value 1', 'a := sum(1 for @ in [1])',
                         'a := sum(1 for x,@ in [[1,2]])', 'a := coeffs(1,@,2)',
                         'a := integral(1,@,0,1)', 'a := identity(1,1,@)'):
                with self.subTest(name=name, body=body):
                    self.reserved('question q\n' + body.replace('@', name) + '\nanswer 1\nend', name)

    def test_values_and_legal_names(self):
        self.answer('question q\nanswer sum(i for i in 1..3)\nend', '6', 'EXHAUSTIVE')
        self.answer('question q\nf(i) := i+1\nanswer f(2)\nend', '3', 'EXACT')
        self.answer('question q\ne1 := 1\npie := 2\ninfinite := 4\nanswer e1+pie+infinite\nend', '7', 'EXACT')
        r = run('question q\nanswer [e>2,pi>3,integral(1,t,0,pi)>3]\nend')
        self.assertEqual(r['answer'], '[true, true, true]', r)


class Overrides(Review):
    def test_derivative(self):
        for name in ('classify', 'realroots', 'countroots', 'coeffs', 'roots'):
            with self.subTest(name=name):
                self.answer(CASES['D1'].replace('classify', name), '[3, 1]', 'EXACT')

    def test_ordinary_arguments(self):
        for name in ('classify', 'realroots', 'countroots', 'coeffs', 'roots'):
            with self.subTest(name=name):
                self.answer(CASES['R2'].replace('classify', name), '7', 'EXACT')
        self.answer('classify(a,b) := a\nquestion q\nanswer classify(7,true)\nend', '7', 'EXACT')
        r = run('question q\nclassify(a,b) := b\nanswer classify(7,pi)>3\nend')
        self.assertEqual((r['status'], r['answer']), ('ANSWERED', 'true'), r)
        self.reserved('question q\nanswer classify(1,pi)\nend', 'pi')

    def test_nested_scope(self):
        from quod import bounds, symdiff
        from quod.parse import parse_expr
        defs = {'classify': (['a', 'b'], parse_expr('b'))}
        call = parse_expr('classify(0,t)')
        self.assertEqual(symdiff._binder_positions(call, defs), [])
        self.assertEqual(symdiff._binder_positions(call), [1])
        self.assertEqual(symdiff.subst(call, {'t': symdiff.ONE}, defs), parse_expr('classify(0,1)'))
        self.assertEqual(symdiff.subst(call, {'t': symdiff.ONE}), call)
        defs['f'] = (['t'], call)
        self.assertEqual(symdiff.inline(parse_expr('f(1)'), defs, {}), symdiff.ONE)
        self.assertEqual(bounds.settled(parse_expr('f(m)=0'), {'m': lambda c: True}, defs, {}), ('const', True))
        self.answer("question q\nclassify(a,b) := b\nf(i) := classify(0,i)\nanswer [f(3),f'(3)]\nend",
                    '[3, 1]', 'EXACT')
        self.answer('question q\nclassify(a,b) := b\nvar x in 3..3\n'
                    'given x=sum(classify(0,k) for k in [1,2])\nfind n = count x\nanswer n\nend',
                    '1', 'EXHAUSTIVE')


class Generators(Review):
    def test_generator_named_comp(self):
        row = self.answer(CASES['R1'], '1', 'EXHAUSTIVE')
        self.assertEqual(row.get('k1_status'), 'ACCEPT', row)
        self.assertTrue(row.get('k1_mark'))

    def test_generator_shapes(self):
        for name in ('comp', 'call', 'name', 'list'):
            with self.subTest(name=name):
                self.answer(CASES['R1'].replace('comp', name), '1', 'EXHAUSTIVE')
        self.answer('question q\nanswer sum(comp+x for comp,x in [[1,2]])\nend', '3', 'EXHAUSTIVE')
        self.reserved('question q\nanswer sum(comp for comp in [sum(pi for pi in [1])])\nend', 'pi')

    def test_lint_before_running(self):
        from run import lint_file
        from tempfile import TemporaryDirectory
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / 'r1.quod'
            path.write_text(CASES['R1'], encoding='utf8')
            self.assertEqual(lint_file(str(path)), 0)


class BindingSites(Review):
    def test_review(self):
        for q, name in [('T1', 'true'), ('T2', 'true'), ('T3', 'false')]:
            with self.subTest(q=q):
                self.reserved(CASES[q], name)

    def test_other_positions(self):
        for name in ('true', 'false', 'e', 'pi', 'inf'):
            for body in ('var x in sum(1 for @ in [1])..2', 'var x in [0,sum(1 for @ in [1])]',
                         'var x in (sum(@ for @ in [1]),inf)', "ode @(t): @' = 1, @(0) = 0",
                         "ode y(@): y' = 1, y(0) = 0", "ode y(t): y' = sum(1 for @ in [1]), y(0) = 0",
                         "ode y(t): y' = 1, y(sum(1 for @ in [0])) = 0",
                         "ode y(t): y' = 1, y(0) = sum(1 for @ in [0])",
                         'derived a := 1 because sum(1 for @ in [1])=1',
                         'expect in [0,sum(1 for @ in [1])]', 'expect positive of sum(1 for @ in [1])',
                         'bound @ in -2..2 because not (@^2<=4)',
                         'bound n in -2..2 because not (sum(1 for @ in [1])=1)'):
                with self.subTest(name=name, body=body):
                    self.reserved('question q\n' + body.replace('@', name) + '\nanswer 1\nend', name)

    def test_readings_and_shared(self):
        for name, body in [('e', 'reading A: e := 1'), ('pi', 'reading A: f(pi) := 1'),
                           ('inf', 'reading B: var x in 1..sum(1 for inf in [1])'),
                           ('true', 'reading B: derived a := 1 because sum(1 for true in [1])=1')]:
            with self.subTest(body=body):
                self.reserved('question q\n' + body + '\nreading A: answer 1\nreading B: answer 1\nend', name)
        for line in ('f(pi) := 1', 'derived a := 1 because sum(1 for pi in [1])=1',
                     'ode y(pi): y\' = 1, y(0) = 0', 'var x in 1..sum(1 for pi in [1])'):
            with self.subTest(line=line):
                self.reserved(line + '\nquestion q\nanswer 1\nend', 'pi')

    def test_overwritten_bindings(self):
        for src in ('question q\nf(e) := 2\nf(x) := x\nanswer 1\nend',
                    'f(e) := 1\nquestion q\nf(x) := x\nanswer 1\nend',
                    'question q\na := integral(1,e,0,1)\na := 2\nanswer 1\nend'):
            with self.subTest(src=src):
                self.reserved(src, 'e')

    def test_controls(self):
        self.answer('question q\nvar x in 1..sum(1 for i in [1])\nfind c = count x\nanswer c\nend',
                    '1', 'EXHAUSTIVE')
        self.answer('question q\nnote reading: e := 0\nanswer 1\nend', '1', 'EXACT')
        row = run('question q\nanswer identity(sin(x),pi,x)\nend')
        self.assertEqual(row['answer'], 'false', row)
        self.reserved('question q\nanswer identity(x=0,pi,x)\nend', 'pi')
        self.answer('question q\nreading A: classify(x,y) := x\nreading A: answer classify(7,true)\n'
                    'reading B: answer 7\nend', '7', 'EXACT')


class WitnessPolicy(Review):
    def test_short_circuit_documented(self):
        self.answer(CASES['A1'], 'true', 'EXHAUSTIVE')
        self.assertEqual(run(CASES['A1'].replace('[true,1]', '[1,true]'))['status'], 'ERROR')
        issues = (ROOT / 'docs/KNOWN_ISSUES.md').read_text(encoding='utf8')
        self.assertIn('any(k for k in [true,1])', issues)
        self.assertIn('any(k for k in [1,true])', issues)


if __name__ == '__main__':
    unittest.main(verbosity=2)
