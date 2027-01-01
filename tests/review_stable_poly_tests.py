"""A fresh CLI process must give the same refusal, including its message."""
import json
from pathlib import Path
import subprocess
import sys

root = Path(__file__).resolve().parents[1]


def ec43():
    raw = subprocess.check_output([sys.executable, '-I', '-B', 'run.py',
                                   'tests/exactcore.flk', 'ec43'], cwd=root)
    row = json.loads(raw)
    row.pop('time')
    return row


a, b = ec43(), ec43()
assert a == b, (a['detail'], b['detail'])
assert a['q'] == 'ec43' and a['status'] == 'ERROR' and a['level'] == 'EXACT'
assert a['answer'] is None and a['option'] is None and 'k1_mark' not in a
assert a['detail'] == 'TypeError: not a real number: a polynomial'
print('ok ec43 same refusal across two processes')
