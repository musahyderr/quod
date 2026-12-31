"""A waiting checker serves one actual question. No proof is cached."""
import json
from pathlib import Path
import sys
from unittest.mock import patch

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
from quod import k1runner as runner, k1status, program

if not hasattr(runner, 'prepare'):
    sys.exit('FAIL no one-shot replay process')

src = root / 'tests/review/k1_warm.flk'
shared, qs = program.parse_program(src.read_text(encoding='utf8'), src.name)
query = '["exact",2]'
proof = '{"rule":"point","inputs":[2],"result":[2,2]}\n{"rule":"exact","inputs":[["exact",2],[1]],"result":2}'


def ready():
    runner.prepare()
    assert runner._spare is not None
    return runner._spare[1]


proc = ready()
with patch.object(runner.subprocess, 'Popen', side_effect=AssertionError('unexpected cold launch')):
    row = program.run_question(qs[0], shared)
    assert row['answer'] == '6508/3465' and row['k1_mark'] == k1status.MARK
assert proc.poll() == 0 and runner._spare is None
print('ok warm finite replay before reply, no new process')
assert runner.replay(query, proof) == 'ACCEPT'
assert program.run_question(qs[1], shared)['k1_mark'] == k1status.MARK
print('ok later questions still get a new replay')
proc = ready()
assert runner.replay(query, proof.replace('"result":2', '"result":3')) == 'REJECT'
assert proc.poll() == 1
print('ok damaged proof')
proc = ready()
with patch.object(k1status, 'SHA256', '0'*64):
    assert runner.replay(query, proof) == 'OPEN'
assert proc.poll() is not None and runner._spare is None
print('ok digest checked at use, not only during preparation')
proc = ready()
runner.discard()
runner.discard()
assert proc.poll() is not None
print('ok unused worker closed')
proc = ready()
proc.kill()
proc.wait()
row = program.run_question(qs[0], shared)
assert row['answer'] == '6508/3465' and not row.get('k1_mark')
assert runner._spare is None
print('ok dead checker cannot mark an answer')
