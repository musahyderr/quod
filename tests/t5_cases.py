"""The 14 programs from the independent T4 review, shared by the T5 suites."""
from pathlib import Path
import re
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from quod import program

SOURCE = (ROOT / 'tests/review/t5.quod').read_text(encoding='utf8')
CASES = {block.split()[1]: block for block in re.findall(r'(?ms)^question .*?^end$', SOURCE)}

WARNING = 'Real roots only. This polynomial also has non-real roots.'


def run(source):
    shared, (q,) = program.parse_program(source)
    return program.run_question(q, shared)


class Review(unittest.TestCase):
    def answer(self, row, value, level):
        self.assertEqual((row['status'], row['answer'], row['level']), ('ANSWERED', value, level), row)

    def refused(self, row):
        self.assertEqual((row['status'], row['answer'], row.get('option')), ('INCONCLUSIVE', None, None), row)
        self.assertIn('This polynomial has non-real roots.', row['detail'])
        self.assertFalse(row.get('elimination') or row.get('k1_mark'))
