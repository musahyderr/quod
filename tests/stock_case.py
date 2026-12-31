"""Run one stock.csv regression against its original, self-contained FLK question."""
from pathlib import Path
import re
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'bench')]
from quod import program
from strict_score import Key, verdict

CORPUS = ROOT / 'bench' / 'soundness.flk'


class StockCase(unittest.TestCase):
    def assertAnswer(self, qid, truth, **constraints):
        # Pin the mathematics in each test, independently of the benchmark labels.
        text = CORPUS.read_text(encoding='utf-8')
        blocks = re.findall(rf'(?ms)^question +{re.escape(qid)}[ \t]*\n.*?^end[ \t]*$', text)
        self.assertEqual(len(blocks), 1, f'expected one question {qid} in {CORPUS.name}')
        shared, questions = program.parse_program(blocks[0], CORPUS.name)
        self.assertEqual([q.qid for q in questions], [qid])
        result = program.run_question(questions[0], shared)
        self.assertEqual(result['q'], qid)
        self.assertEqual(result['status'], 'ANSWERED', result)
        key = Key(truth, **constraints)
        self.assertEqual(verdict(key, result), 'right', f'{qid} expected {key}, got {result}')
