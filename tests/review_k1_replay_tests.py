"""A valid proof of a subclaim or of a different query must never mark this answer."""
from copy import deepcopy
import json
from pathlib import Path
import subprocess
import sys
from unittest.mock import patch

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
from quod import program, reader, k1status

src = root / 'tests/review/k1_replay.flk'
shared, qs = program.parse_program(src.read_text(encoding='utf8'), src.name)
rows = {q.qid: program.run_question(q, shared) for q in qs}
assert len(rows) == len(qs) == 7
bad = []


def check(name, ok):
    print('ok' if ok else 'FAIL', name)
    if not ok:
        bad.append(name)


def accepted(row):
    return row.get('k1_status') == 'ACCEPT' and row.get('k1_mark') == k1status.MARK


for name in ('witness', 'cover', 'constrained'):
    row = rows[name]
    check(name, accepted(row) and k1status.MARK in reader.lines(row))
for name in ('unrelated', 'inverted', 'multiple', 'opened'):
    check(name, not rows[name].get('k1_mark'))

try:
    from quod import k1runner
except ImportError:
    print('FAIL no isolated replay')
    sys.exit(1)


def rerun(name, question, row, want=False):
    snapshot = {k: v for k, v in row.items() if not k.startswith('k1')}
    k1runner.attach(question, shared, row)
    check(name, accepted(row) == want and bool(row.get('k1_mark')) == want
          and snapshot == {k: v for k, v in row.items() if not k.startswith('k1')})


q = qs[0]
good = rows['witness']
rerun('fresh replay', q, deepcopy(good), True)
# Parsed preamble statements may be present outside every q.lines list.
# They are not part of a K1 claim. Never verify a projection that drops them.
for prefix in ('given x >= 2', 'integer', 'var z in [1,2]', 'expect positive'):
    context, group = program.parse_program(prefix + '\n' + src.read_text(encoding='utf8'), src.name)
    row = deepcopy(good)
    k1runner.attach(group[0], context, row)
    check('preamble ' + prefix, 'k1_mark' not in row and row.get('k1_status') != 'ACCEPT')
for field, v in [('answer', 'false'), ('value', 'false'), ('q', 'other'), ('level', 'TESTED'),
                 ('basis', 'integer'), ('conventions', ['new']), ('option', 1),
                 ('elimination', True), ('status', 'INCONCLUSIVE')]:
    rerun('changed ' + field, q, dict(good, **{field: v}))
for before, after in [('[-2,2]', '[-3,2]'), ('[-2,2]', '(-2,2]'), ('x^2 < 1', 'x^2 < 2'),
                      ('find t', 'given x >= 0\nfind t'), ('answer t', 'answer not t')]:
    other = program.parse_program(src.read_text(encoding='utf8').replace(before, after), src.name)[1][0]
    rerun('changed source ' + after, other, deepcopy(good))
for name in ('witness', 'cover', 'constrained'):
    row = deepcopy(rows[name])
    proof = json.loads(row['k1']['proof'])
    proof['inputs'][1][1] = [] if name == 'cover' else [1]
    row['k1']['proof'] = json.dumps(proof)
    rerun('bad evidence ' + name, next(t for t in qs if t.qid == name), row)
other = deepcopy(good)
other['k1'] = deepcopy(rows['cover']['k1'])
rerun('substituted query and internally valid proof', q, other)
for damage in ('{}', good['k1']['proof'] + '\n{}', good['k1']['proof'].replace('"TRUE"', '"FALSE"')):
    rerun('bad terminal', q, dict(good, k1={**good['k1'], 'proof': damage}))
for status in ('OPEN', 'REJECT'):
    with patch.object(k1runner, 'replay', return_value=status):
        rerun(status, q, deepcopy(good))
with patch.object(k1runner, 'replay', side_effect=subprocess.TimeoutExpired('K1', 1)):
    rerun('timeout', q, deepcopy(good))
with patch.object(k1runner, 'replay', side_effect=OSError('no checker')):
    rerun('unavailable', q, deepcopy(good))
try:
    k1status.coverage(shared, [q], [dict(good, answer='false')])
except ValueError:
    check('stale receipt', True)
else:
    check('stale receipt', False)
from mcp_server import check_flk
result = json.loads(check_flk(src.read_text(encoding='utf8'), ['witness']))['questions'][0]
check('MCP mark separate from verdict', result.get('k1_mark') == k1status.MARK and 'K1' not in result['verdict'])
sys.exit(int(bool(bad)))
