"""The checker must derive every case from the question, never a proposed shortlist."""
from copy import deepcopy
import json
from pathlib import Path
import sys

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
from quod import k1runner, k1status, program
from quod.final_check import label

src = root / 'tests/review/k1_finite.flk'
text = src.read_text(encoding='utf8')
shared, qs = program.parse_program(text, src.name)
questions = {q.qid: q for q in qs}
rows = {q.qid: program.run_question(q, shared) for q in qs}
bad = []


def check(name, ok):
    print('ok' if ok else 'FAIL', name)
    if not ok:
        bad.append(name)


expected = dict(booleans='7', numeric='5', filtered='2', nested='2',
                permutations='48', ordered='12', groups='12', partial='6',
                factors='6', negative='28', perfect='9', divisorlist='[1, 2, 3, 4, 6, 12]',
                exactsum='23/15', pairs='3', boundary='[-2, -1, 0, 1, 2]', singular='2',
                derivedcount='4', rounded='10', squarefilter='4', empty='0',
                existsDefined='4', noHit='0', sqrts='2', negativeRoot='4', midpoint='7')
excluded = {'impossible', 'unrestricted', 'choice', 'promise', 'big', 'nowhere'}
assert set(rows) == set(expected) | excluded and len(qs) == len(rows)
for name, answer in expected.items():
    r = rows[name]
    check(name + ' answer', r.get('answer') == answer)
    check(name + ' bound replay', r.get('k1_mark') == k1status.MARK
          and r.get('k1_status') == 'ACCEPT' and json.loads(r['k1']['query'])[0] == 'finite'
          and label(r) == r['level'] + ' (checked by K1 — only the maths of the code as written)')
for name in sorted(excluded):
    check(name + ' no mark', not rows[name].get('k1_mark'))
if bad:
    sys.exit(1)


def rerun(name, row, why, q=None):
    original = {k: v for k, v in row.items() if not k.startswith('k1')}
    k1runner.attach(q or questions[name], shared, row)
    check(name + ' ' + why, not row.get('k1_mark') and not row.get('k1_receipt')
          and row.get('k1_status') != 'ACCEPT'
          and original == {k: v for k, v in row.items() if not k.startswith('k1')})


for name, wrong in [('booleans', 9), ('numeric', 0), ('permutations', 120), ('ordered', 24),
                    ('pairs', 2), ('factors', 9), ('perfect', 10), ('singular', 3),
                    ('existsDefined', 3), ('noHit', 1), ('sqrts', 0), ('negativeRoot', 7),
                    ('boundary', [-2, -1, 0, 1]), ('divisorlist', [1, 2, 3, 4, 6, 6])]:
    row = deepcopy(rows[name])
    proof = json.loads(row['k1']['proof'])
    proof['result'] = wrong
    row['k1']['proof'] = json.dumps(proof)
    row.update(value=str(wrong), answer=str(wrong))
    rerun(name, row, 'coordinated false result')
    check(name + ' rejected by kernel', row.get('k1_status') == 'REJECT')
for name, before, after in [('booleans', '-4..4', '-3..4'), ('filtered', 'mod(k,2)=1', 'mod(k,2)=0'),
                            ('permutations', 'adjacent(p,1,2)', 'adjacent(p,2,3)'),
                            ('pairs', 'given x < y', 'given x > y'), ('pairs', '1..3', '1..4'),
                            ('factors', 'divisors(36)', 'divisors(24)')]:
    q = questions[name]
    source = 'question ' + name + '\n' + '\n'.join(line for _, line in q.lines) + '\nend\n'
    assert before in source
    other = program.parse_program(source.replace(before, after), src.name)[1][0]
    rerun(name, deepcopy(rows[name]), 'different question', other)
row = deepcopy(rows['booleans'])
proof = json.loads(row['k1']['proof'])
proof['inputs'][1] = [[-1, 0, 1]]
row['k1']['proof'] = json.dumps(proof)
rerun('booleans', row, 'injected subset')
check('bounded work stays open', rows['big'].get('k1_status') == 'OPEN')
sys.exit(int(bool(bad)))
