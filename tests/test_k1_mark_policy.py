"""Exercise the mark across real CLI and MCP calls, including a receipt from 5c3c52a."""
from copy import deepcopy
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
import mcp_server
from quod import k1runner, k1status, program, reader
from quod.final_check import label

MARK = 'checked by K1 — only the maths of the code as written'
bad = []


def check(name, ok):
    print('ok' if ok else 'FAIL', name)
    if not ok:
        bad.append(name)


def counted(shared, q, row):
    try:
        return k1status.coverage(shared, [q], [row])['checked'] == 1
    except ValueError:
        return False


first = 'reading: "a:b"  includes both ends — café'
second = 'reading: A | B, as stated.'
source = ('question demo\nnote a reading: this is prose\nnote ' + first +
          '\nnote ' + second + '\nanswer count(n for n in 1..3)\nend\n')
scope = MARK + ' | ' + first + ' | ' + second
shared, (q,) = program.parse_program(source)
row = program.run_question(q, shared)
check('row with two verbatim readings', k1status.marked(row) and row.get('k1_mark') == scope)
check('same answer and evidence', row.get('answer') == '3' and row.get('level') == 'EXHAUSTIVE')
check('report label', label(row) == 'EXHAUSTIVE (' + scope + ')')
check('reader', reader.lines(row).count(scope) == 1)
check('receipt states scope and readings', scope in row.get('k1_receipt', '') and counted(shared, q, row))
for field, text in [('k1_mark', MARK), ('k1_mark', scope + '!'), ('k1_receipt', 'stale')]:
    check('discard edited ' + field + ' ' + str(len(text)), not counted(shared, q, dict(row, **{field: text})))
changed, (other,) = program.parse_program(source.replace('both ends', 'one end'))
check('receipt bound to exact note', not counted(changed, other, row))
copy = deepcopy(row)
k1runner.attach(other, changed, copy)
check('replay derives current reading', counted(changed, other, copy)
      and copy.get('k1_mark') == scope.replace('both ends', 'one end'))

plain = 'question demo\nnote This says reading: use the ends.\nanswer 1/4+1/12\nend\n'
s, (p,) = program.parse_program(plain)
simple = program.run_question(p, s)
check('no inferred reading', simple.get('k1_mark') == MARK and simple.get('level') == 'EXACT')
check('receipt without reading', MARK in simple.get('k1_receipt', '') and counted(s, p, simple))
unmarked, (u,) = program.parse_program(source.replace('note a reading: this is prose', 'note C1'))
without = program.run_question(u, unmarked)
check('no mark on a convention', without.get('answer') == '3' and 'k1_mark' not in without
      and 'k1_receipt' not in without and 'K1' not in label(without))

ambiguous = ('question demo\nnote Count the integers between 1 and 3.\n'
             'answer count(k for k in 1..3)\nend\n')
bare_label = 'EXHAUSTIVE (' + MARK + ')'
bare_lines = ['3', 'Proved by checking every case', MARK]
context, (question,) = program.parse_program(ambiguous)
result = program.run_question(question, context)
check('ambiguous note mark', k1status.marked(result) and result.get('k1_mark') == MARK)
check('ambiguous note label', label(result) == bare_label)
check('ambiguous note reader', reader.lines(result) == bare_lines)

# The receipt and proof below come from the unmodified base, not the current receipt helper.
audit = root / 'tests/review/k1_audit_wording.flk'
archive, questions = program.parse_program(audit.read_text(encoding='utf8'), audit.name)
original = next(item for item in questions if item.qid == 'B09')
old = {
    'q': 'B09', 'status': 'ANSWERED', 'level': 'EXHAUSTIVE', 'answer': '3', 'value': '3',
    'k1_status': 'ACCEPT', 'k1_mark': 'checked by K1',
    'k1_receipt': '518d313bdf613b1dcc1921a57d9c54f2a3b21b50bf6ab16c18475a696ad5c066',
    'k1': {
        'query': '["finite",["fold","count",[["range",1,3]],["true"],["var",0]]]',
        'proof': '{"rule":"finite","inputs":[["finite",["fold","count",[["range",1,3]],["true"],["var",0]]],[]],"result":3}',
    },
}
check('original legacy mark and receipt', k1status.marked(old) and counted(archive, original, old))
check('legacy label without source', label(old) == bare_label)
check('legacy reader without source', reader.lines(old) == bare_lines)
check('damaged legacy receipt', not counted(archive, original, dict(old, k1_receipt='0' * 64)))
check('legacy receipt cannot cover edited answer', not counted(archive, original, dict(old, answer='4')))
upgraded = deepcopy(old)
k1runner.attach(original, archive, upgraded)
expected = MARK + ' | reading: "between 1 and 3" includes both ends'
check('migrate old receipt with source', counted(archive, original, upgraded)
      and upgraded.get('k1_mark') == expected and expected in upgraded.get('k1_receipt', ''))
check('migration preserves proof and answer', all(old[k] == upgraded[k] for k in
      ('answer', 'level', 'status', 'k1', 'value', 'k1_status')))

with TemporaryDirectory() as folder:
    path = Path(folder) / 'words.flk'
    path.write_text(source, encoding='utf8')
    cli = [sys.executable, '-I', '-B', str(root / 'run.py')]
    raw = json.loads(subprocess.check_output(cli + [str(path)], cwd=folder))
    view = subprocess.check_output(cli + ['--read', str(path)], cwd=folder).decode('utf8')
    check('CLI JSON mark and receipt', raw.get('k1_mark') == scope and scope in raw.get('k1_receipt', ''))
    check('CLI label', raw.get('label') == 'EXHAUSTIVE (' + scope + ')')
    check('CLI reader once', view.count(scope) == 1 and view.count('checked by K1') == 1)

    path.write_text(ambiguous, encoding='utf8')
    raw = json.loads(subprocess.check_output(cli + [str(path)], cwd=folder))
    view = subprocess.check_output(cli + ['--read', str(path)], cwd=folder).decode('utf8')
    check('ambiguous CLI mark', raw.get('k1_mark') == MARK)
    check('ambiguous CLI label', raw.get('label') == bare_label)
    check('ambiguous CLI reader', view.splitlines() == [
        'demo  3', '    Proved by checking every case', '    ' + MARK, ''])

check('MCP check', json.loads(mcp_server.check_flk(source))['questions'][0].get('k1_mark') == scope)
verified = json.loads(mcp_server.verify_answer(source, '3'))
check('MCP verify', verified['quod'].get('k1_mark') == scope and verified['verdict'] == 'PROVED CORRECT')
key = json.loads(mcp_server.check_answer_key(source, {'demo': '3'}))
check('MCP answer key', key['rows'][0].get('k1_mark') == scope)
typed = json.loads(mcp_server.check_flk(plain))['questions'][0]
check('MCP still withholds a typed answer', 'k1_mark' not in typed and typed['answer'] == '1/3')
computed = plain.replace('1/4+1/12', 'count(k for k in 2..4)')
sides = json.loads(mcp_server.cross_check_translations(source, computed))
check('MCP both translations', sides['a'].get('k1_mark') == scope and sides['b'].get('k1_mark') == MARK)
check('ambiguous MCP check', json.loads(mcp_server.check_flk(ambiguous))['questions'][0].get('k1_mark') == MARK)
verified = json.loads(mcp_server.verify_answer(ambiguous, '3'))
check('ambiguous MCP verify', verified['quod'].get('k1_mark') == MARK and verified['verdict'] == 'PROVED CORRECT')
key = json.loads(mcp_server.check_answer_key(ambiguous, {'demo': '3'}))
check('ambiguous MCP answer key', key['rows'][0].get('k1_mark') == MARK)
sides = json.loads(mcp_server.cross_check_translations(ambiguous, computed))
check('ambiguous MCP translations', sides['a'].get('k1_mark') == MARK and sides['b'].get('k1_mark') == MARK)
sys.exit(int(bool(bad)))
