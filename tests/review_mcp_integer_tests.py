"""D11. Exercise the same JSON responses an MCP client receives."""
import json
import os
from pathlib import Path
import subprocess
import sys

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
from quod import program
from mcp_claim import judge, UNKNOWN

src = (root / 'tests/review/mcp_integer.flk').read_text(encoding='utf8')
conditional = dict(D11='1', integral='8', second='1', first='1', sole='1', unique='1', tested='1', engine='6')
for k, sign in [(2, '+'), (3, '-'), (7, '+')]:
    name = 'Near' + str(k)
    src += f'\nquestion {name}\nanswer sqrt({k*k}{sign}1/10^100)\ninteger\nend\n'
    conditional[name] = str(k)

shared, questions = program.parse_program(src, 'mcp_integer.flk')
rows = {q.qid: program.run_question(q, shared) for q in questions}
assert len(rows) == len(questions) == len(conditional) + 3
near = 'question q\nanswer sqrt(1+1/10^90)\ninteger\nend\n'
one = 'question q\nanswer gcd(3,2)\nend\n'
two = 'question q\nanswer gcd(4,6)\nend\n'
key = dict(D11=1, second=1, first=2, sole=1, integral=9, tested=1, exact=5, ordinary=4)
calls = [
    ('check_flk', dict(program=src)),
    ('restate_flk', dict(program=near)),
    ('verify_answer', dict(program=src, question_id='second', claimed=1)),
    ('verify_answer', dict(program=src, question_id='D11', claimed=2)),
    ('check_answer_key', dict(program=src, key=key)),
    ('cross_check_translations', dict(program_a=near, program_b=one)),
    ('cross_check_translations', dict(program_a=two, program_b=near)),
]
messages = [json.dumps(dict(jsonrpc='2.0', id=i, method='tools/call',
                            params=dict(name=name, arguments=args))) for i, (name, args) in enumerate(calls)]
p = subprocess.run([sys.executable, '-I', '-B', str(root / 'mcp_server.py')], cwd=root,
                   input=('\n'.join(messages) + '\n').encode(), capture_output=True,
                   env={**os.environ, 'QUOD_POOL': '1'}, check=True)
replies = [json.loads(line) for line in p.stdout.splitlines()]
assert [r['id'] for r in replies] == list(range(len(calls))), replies
assert all(not r['result']['isError'] for r in replies), replies
texts = [r['result']['content'][0]['text'] for r in replies]
checked, restated, equal, different, table, left, right = [
    text if i == 1 else json.loads(text) for i, text in enumerate(texts)]
failed = []

def check(name, ok, data):
    print('ok' if ok else 'FAIL', name, json.dumps(data, sort_keys=True))
    if not ok:
        failed.append(name)


got = {r['q']: r for r in checked['questions']}
assert len(checked['questions']) == len(rows) and got.keys() == rows.keys()
for name, value in conditional.items():
    q, original = got[name], rows[name]
    basis = original.get('basis')
    v = q['verdict']
    check(name, basis and q.get('basis') == basis and 'promise' in basis and 'integer' in v.lower()
          and not v.startswith('PROVED') and not q['trust'].startswith('proved')
          and q['answer'] == value and q['level'] == original['level']
          and q['confirmed'] == original['confirmed']
          and ('NOT PROVED' in v if name == 'tested' else 'CONDITIONAL' in v)
          and (name != 'sole' or v.startswith('ANSWER TYPED IN'))
          and any('integer' in t.lower() for t in q['restated']), q)
    if original.get('readings'):
        index = 0 if name == 'first' else 1
        check(name + '-readings', basis and original['readings'][index].get('basis') == basis
              and not original['readings'][1-index].get('basis'), original['readings'])
for name in ('exact', 'ordinary'):
    q = got[name]
    check(name, q['verdict'] == 'PROVED (independently confirmed)' and q['answer'] == '5'
          and q['level'] == 'EXACT' and 'basis' not in q, q)
check('noninteger', got['noninteger']['verdict'].startswith('REFUSED') and not got['noninteger']['answer'], got['noninteger'])
check('restate', 'integer' in restated.lower() and 'promise' in restated.lower(), restated)
for label, res in [('equal', equal), ('different', different)]:
    check(label, res['verdict'] == UNKNOWN and res.get('basis') == rows['D11']['basis']
          and 'integer' in res['reason'].lower(), res)
for r in table['rows']:
    if r['q'] in conditional:
        check('key-' + r['q'], r['verdict'] == UNKNOWN and 'integer' in r['reason'].lower()
              and r.get('basis') == rows[r['q']].get('basis'), r)
check('totals', len(table['rows']) == len(key) and table['totals'] ==
      {'PROVED CORRECT': 1, 'PROVED WRONG': 1, UNKNOWN: 6}, table['totals'])
for side, res in [('a', left), ('b', right)]:
    check('cross-' + side, res['result'] == 'CANNOT COMPARE' and 'level' not in res
          and 'integer' in res['reason'].lower() and res[side].get('basis') == rows['D11']['basis']
          and 'CONDITIONAL' in res[side]['verdict'], res)
for claim in (1, 2):
    row = dict(rows['D11'], value='1')
    check('judge-' + str(claim), judge(row, claim)[0] == UNKNOWN, judge(row, claim))
sys.exit(int(bool(failed)))
