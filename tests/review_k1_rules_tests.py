"""Round-trip existing K1 judgements, including damage after a successful replay."""
from copy import deepcopy
import json
from pathlib import Path
import sys

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
from quod import k1runner, k1status, program

src = root / 'tests/review/k1_rules.flk'
shared, qs = program.parse_program(src.read_text(encoding='utf8'), src.name)
questions = {q.qid: q for q in qs}
rows = {q.qid: program.run_question(q, shared) for q in qs}
bad = []


def check(name, ok):
    print('ok' if ok else 'FAIL', name)
    if not ok:
        bad.append(name)


tags = dict(fraction='exact', same='exact', quadratic='floor', radical='bound', rationalRoot='exact',
            square='bound', bounded='bound', trig='bound', approx='bound', piFloor='floor',
            count='sturm', half='sturm', allReal='sturm', roots='isolate', mixed='isolate',
            empty='isolate', circle='outside', measure='mahler', none='noCyclotomic')
excluded = {'different', 'domain', 'unsupported', 'promise', 'choice'}
assert set(rows) == set(tags) | excluded
for name, tag in tags.items():
    row = rows[name]
    mark = k1status.MARK + (' | reading: real roots only' if name == 'empty' else '')
    check(name + ' ' + tag, row.get('k1_mark') == mark and row.get('k1_status') == 'ACCEPT'
          and json.loads(row['k1']['query'])[0] == tag)
for name in sorted(excluded):
    check('no partial check ' + name, not rows[name].get('k1_mark'))
if bad:
    sys.exit(1)


def refuse(name, why, row):
    snapshot = {k: v for k, v in row.items() if not k.startswith('k1')}
    k1runner.attach(questions[name], shared, row)
    check(name + ' ' + why, not row.get('k1_mark') and not row.get('k1_receipt')
          and row.get('k1_status') != 'ACCEPT'
          and snapshot == {k: v for k, v in row.items() if not k.startswith('k1')})


for name, answer in [('fraction', '1/4'), ('quadratic', '3'), ('radical', '1.414 (+/- 1e-6)'),
                     ('count', '3'), ('roots', '[]'), ('mixed', rows['mixed']['answer'].replace(', 0,', ', 1,')),
                     ('circle', '[0, 1, 1]'), ('measure', '1 (+/- 1e-10)'), ('none', '[[], 0, [1, 1]]')]:
    row = deepcopy(rows[name])
    row.update(value=answer, answer=answer)
    refuse(name, 'edited answer', row)
row = deepcopy(rows['fraction'])
row['k1'] = deepcopy(rows['same']['k1'])
refuse('fraction', 'right number, valid proof of wrong expression', row)
for name, step, damaged in [('fraction', 0, [0, 0]), ('radical', -2, ['Q', 2, 0, -1]),
                            ('bounded', 0, [2, 2]), ('count', -1, 1), ('roots', -1, []),
                            ('circle', -1, 0), ('none', -1, 'FALSE')]:
    row = deepcopy(rows[name])
    lines = list(map(json.loads, row['k1']['proof'].splitlines()))
    lines[step]['result'] = damaged
    row['k1']['proof'] = '\n'.join(map(json.dumps, lines))
    refuse(name, 'damaged evidence', row)
for name, answer, result in [('count', '1', 1), ('roots', '[]', []), ('fraction', '0', 0)]:
    row = deepcopy(rows[name])
    row.update(value=answer, answer=answer)
    lines = list(map(json.loads, row['k1']['proof'].splitlines()))
    lines[-1]['result'] = result
    row['k1']['proof'] = '\n'.join(map(json.dumps, lines))
    refuse(name, 'coordinated false answer and terminal', row)

# These polynomial judgements have no corresponding direct .flk answer form.
from quod.k1values import certificate
for query, result, wrong in [(['factor', [-1, 0, 1]], [[-1, 1], [1, 1]], [[1, 1]]),
                             (['resultant', [-1, 1], [-2, 1]], -1, 1),
                             (['ivt', [-2, 0, 1], 1, 2], 'EXISTS', 'NONE'),
                             (['monotone', [0, 1], 0, 1], 'increasing', 'decreasing')]:
    for value, status in [(result, 'ACCEPT'), (wrong, 'REJECT')]:
        cert = certificate(query, value)
        check(query[0] + ' ' + status, k1runner.replay(cert['query'], cert['proof']) == status)
# Explicit export of existing chart and congruence proofs. A serialized
# terminal alone must never be treated as a source-bound answer.
for query, evidence, result, damaged in [
    (['crt', [[1, 2], [2, 3]]], [], [5, 6], [1, 6]),
    (['count', [[1, 2], [2, 3]], -5, 5], [], 2, 1),
    (['set', ['ratio', [0, 1], [0, 1]], -1, 1, '[]', '>'], [[-1, 0, 1], ['+', '+', 'X', '+', '+']],
     [0, 1, 3, 4], [0, 1, 2, 3, 4]),
    (['parameters', [1], [0], [0, -1], -1, 1], [[-1, 0, 1]], [0, 0, 1, 2, 2], [0, 0, 2, 2, 2])
]:
    for value, status in [(result, 'ACCEPT'), (damaged, 'REJECT')]:
        try:
            cert = certificate(query, value, evidence=evidence)
        except TypeError:
            check(query[0] + ' explicit export missing', False)
            break
        check(query[0] + ' ' + status, k1runner.replay(cert['query'], cert['proof']) == status)
sys.exit(int(bool(bad)))
