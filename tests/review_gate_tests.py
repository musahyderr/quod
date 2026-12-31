"""Release gate regression checks. Mutations exercise the grading layer only."""
import contextlib
from fractions import Fraction
import io
import json
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tests'))
import check
import labels_tests
import run_tests
import soundness

SOURCE = ROOT / 'tests/review/gate.flk'


def answered(text, **fields):
    return dict(status='ANSWERED', answer=text, level='BOUNDED', **fields)


class Gate(unittest.TestCase):
    def test_containment(self):
        for truth, text in (
            (1, '1.0000005 (+/- 1e-15)'), (1, '1 (+/- -1)'),
            (1, '10000001/10000000'), (0, '1e-500 (+/- 0)'),
            ([1, 2], '[1, 2.00000001 (+/- 1e-15)]'),
            (2**53 + 1, str(2**53)), (1, '1 (+/- 2)'),
        ):
            with self.subTest(text=text):
                self.assertFalse(run_tests.matches(answered(text), ('ANSWERED', truth)))
        self.assertTrue(run_tests.matches(answered('1.0000005 (+/- 5e-7)'), ('ANSWERED', 1)))
        self.assertTrue(run_tests.matches(answered('[1/3, 2]'), ('ANSWERED', [Fraction(1, 3), 2])))

    def test_variants(self):
        for n in (-9, 0, 7, 2**53 + 1):
            for sign in (-1, 1):
                mid = Fraction(n) + Fraction(sign, 10**12)
                for rad, expected in [('1e-12', 'right'), ('9e-13', 'WRONG')]:
                    with self.subTest(n=n, sign=sign, radius=rad):
                        row = answered(f'{mid} (+/- {rad})')
                        self.assertEqual(soundness.verdict(str(n), row), expected)
                        self.assertEqual(run_tests.matches(row, ('ANSWERED', n)), expected == 'right')

    def test_scorer(self):
        for key, text in (
            ('1', '1.000000001 (+/- 1e-15)'), ('1', '1 (+/- inf)'),
            ('0', '1e-500'), ('x > 0', 'x < 0'), ('x > 0', 'x >= 0'),
            ('1', '[1]'), ('[1, 2]', '[1, [2]]'), ('1/3', '0.333333333'),
            ('[1, false]', '[1.000000001 (+/- 1e-13), false]'),
            ('0.333333333', '0.333333333333 (+/- 1.0e-12)'),
        ):
            with self.subTest(key=key, text=text):
                self.assertEqual(soundness.verdict(key, answered(text)), 'WRONG')
        self.assertEqual(soundness.verdict('1/3', answered('0.333333333333 (+/- 1e-12)')), 'right')
        self.assertEqual(soundness.verdict('1', answered('2', value='1')), 'WRONG')
        self.assertEqual(soundness.verdict('1', answered('2', value='1', option=2, options=['1', '3'])), 'WRONG')
        self.assertEqual(soundness.verdict('1', dict(status='ERROR', refuted=True, answer=None)), 'false-none')
        self.assertEqual(soundness.verdict('1', answered('1 (+/- 2)')), 'WRONG')
        self.assertEqual(soundness.verdict('x > 0', answered('x > 0')), 'right')
        self.assertNotEqual(soundness.verdict('REFUSE', dict(status='CRASHED', answer=None)), 'refused')
        self.assertNotEqual(soundness.verdict('REFUSE', dict(status='ERROR', refuted=True, answer=None)), 'refused')

    def test_tally(self):
        row = answered('1', trust='proved by the engine only', confirmed='engine-only')
        self.assertEqual(soundness.evidence(row), 'BOUNDED')
        self.assertEqual(soundness.evidence(dict(row, basis='integer')), 'conditional')
        self.assertEqual(soundness.evidence(dict(row, elimination=True)), 'elimination')
        self.assertEqual(soundness.evidence(dict(row, level='TESTED')), 'TESTED')
        self.assertEqual(soundness.evidence(dict(row, level='INVALID', basis='integer')), 'review')
        self.assertEqual(soundness.evidence(dict(row, level='EXACT', answer='1 (+/- 0.5)')), 'review')

    def test_benchmark_transport(self):
        proc = subprocess.run([sys.executable, '-I', '-B', str(ROOT / 'run.py'), str(SOURCE)],
                              capture_output=True, text=True, check=True)
        lines = proc.stdout.splitlines()
        self.assertEqual([json.loads(s)['q'] for s in lines], ['gate1', 'gate2', 'gate3'])
        for replies, code in [([], 0), (lines[:-1], 0), (lines[::-1], 0),
                              (lines + lines[:1], 0), (lines, 1), (lines, 2)]:
            bad = subprocess.CompletedProcess([], code, '\n'.join(replies), '')
            with self.subTest(n=len(replies), code=code), patch.object(soundness.subprocess, 'run', return_value=bad):
                with contextlib.redirect_stdout(io.StringIO()), self.assertRaises(ValueError):
                    soundness.main(SOURCE)

    def test_lint_exit(self):
        # The public trap corpus contains malformed programs by design.
        row = dict(q='er1', status='ERROR', detail="FlkError: unknown function 'gdc'", answer=None)
        msg = "PROGRAM ERROR question er1: unknown function 'gdc'; did you mean gcd?\n"
        traps = ROOT / 'bench/soundness.flk'
        self.assertTrue(soundness.lint_exit(traps, [row], msg))
        for path, rows, errors in [(SOURCE, [row], msg), (traps, [row], ''),
                (traps, [row], msg*2), (traps, [row], msg+'unexpected\n'),
                (traps, [row], msg.replace('gdc', 'bogus')),
                (traps, [dict(row, status='ANSWERED')], msg),
                (traps, [dict(row, q='x')], msg.replace('er1', 'x'))]:
            with self.subTest(errors=errors, path=path):
                self.assertFalse(soundness.lint_exit(path, rows, errors))

    def test_empty(self):
        with patch.object(check, 'PAPERS', []), patch.object(check, 'answers', return_value=check.Result({}, 0)):
            for mode in ['papers', 'accept']:
                with self.subTest(mode=mode), patch('builtins.open', unittest.mock.mock_open()), contextlib.redirect_stdout(io.StringIO()):
                    self.assertNotEqual(check.main([mode]), 0)
        with patch.object(labels_tests.subprocess, 'run', return_value=subprocess.CompletedProcess([], 0, '', '')):
            self.assertTrue(labels_tests.smoke())
        with self.assertRaises(ValueError):
            soundness.coverage([], [], 0)

    def test_oracles(self):
        keys = soundness.keys(ROOT / 'bench/soundness.flk')
        self.assertEqual(len(keys), 545)
        for key, good, bad in [('n19', '1/1073741824', '0'), ('x7', '1.41421356237 (+/- 4e-12)', '1.41421356237'),
                               ('k22', '[0]', '0'), ('v4', '1.00193581716 (+/- 1e-10)', '1')]:
            self.assertEqual(soundness.verdict(keys[key], answered(good)), 'right')
            self.assertEqual(soundness.verdict(keys[key], answered(bad)), 'WRONG')
        row = answered('1', value='2/3', option=1, options=['2/3', '4/3', '1', '5/3'], elimination=True)
        self.assertEqual(soundness.verdict(keys['pd31'], row), 'right')
        for update in [dict(answer='2'), dict(option=2), dict(value='1'), dict(options=['1', '2/3', '1', '5/3'])]:
            self.assertEqual(soundness.verdict(keys['pd31'], dict(row, **update)), 'WRONG')

    def test_missing_worker(self):
        with patch.object(check, 'test_files', return_value=[str(ROOT / 'tests/smoke.flk')]), \
             patch.object(check, 'answers', return_value=check.Result({str(SOURCE): []}, 0)), \
             contextlib.redirect_stdout(io.StringIO()):
            self.assertTrue(check.tests(True, 1, []))
        from types import SimpleNamespace
        for ids in [('gate1', 'gate2'), ('gate1', 'gate2', 'gate2'), ('gate3', 'gate2', 'gate1'),
                    ('gate1', 'gate2', 'gate3', 'gate4')]:
            results = [SimpleNamespace(row={'q': q}, used=set()) for q in ids]
            with self.subTest(ids=ids), patch.object(check.pool, 'run', return_value=iter(results)), \
                 patch.object(check, 'keep', return_value=False), patch.object(check, 'save'), \
                 patch.object(check.fingerprint, 'Engine'), \
                 self.assertRaises(ValueError):
                check.answers([str(SOURCE)], 'unused', fresh=True)

    def test_bad_corpus(self):
        for src in ['', 'question q\nanswer 1\nend\n', SOURCE.read_text() * 2]:
            with self.subTest(src=src), patch.object(Path, 'read_text', return_value=src):
                with self.assertRaises(ValueError):
                    soundness.keys(SOURCE)


if __name__ == '__main__':
    unittest.main()
