"""Quod as an MCP server: newline-delimited JSON-RPC 2.0 on stdin/stdout, standard library only.

Usage: python -I -B mcp_server.py

A program is written to a temporary folder and given to run.py in a process of its own (started ahead of the call
by mcp_warm.py, used once;
QUOD_POOL of them wait, default 2), so the parsing, the limits,
the final check and the labels are exactly those of the command line. The server adds only a verdict line, which can
repeat or weaken what run.py said, never strengthen it. Requests are served one at a time. Logs go to stderr.
"""
import json
import os
import re
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)
from quod import __version__
from quod.k1status import marked
from quod.isolate import MEMORY_MB, Job
from quod.evaluate import LEVELS
from mcp_claim import CORRECT, INTEGER_PROMISE, PROVED, TYPED_IN, UNKNOWN, WRONG, compare, judge, span
from mcp_typed import typed_questions

VERSIONS = ('2024-11-05', '2025-03-26', '2025-06-18', '2025-11-25')  # the last one is offered to an unknown client
MAX_PROGRAM = 20000   # characters
MAX_QUESTIONS = 30
MAX_LINE = 1000000    # one message
SECONDS = 600         # one tool call, whatever the per-question limits add up to
ID_RE = re.compile(r'\w[\w.\-]{0,39}\Z')  # no leading '-': an id must never be read as an option of run.py


class Refused(Exception):
    pass


def pool_size(text):
    """QUOD_POOL: how many processes wait, 1 to 4; 2 if unset or not a number."""
    try:
        return min(4, max(1, int(text)))
    except (TypeError, ValueError):
        return 2


POOL = pool_size(os.environ.get('QUOD_POOL'))
spare = []  # futures for one-call mcp_warm processes, oldest first


def start():
    """(job, process): the job ends the process and its worker together, also when the server itself dies."""
    job = Job(MEMORY_MB)
    p = subprocess.Popen([sys.executable, '-I', '-B', os.path.join(ROOT, 'mcp_warm.py')],
                         stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, cwd=ROOT,
                         env={**os.environ, 'QUOD_NO_FILES': '1', 'FLK_NO_FILES': '1'}, **job.popen_kwargs())
    job.add(p)
    return job, p


def run(flags, program, ids=()):
    """(exit code, stdout, stderr) of run.py on the program text."""
    if not isinstance(program, str) or not program.strip():
        raise Refused('program must be a non-empty string')
    if len(program) > MAX_PROGRAM:
        raise Refused('program is longer than %d characters' % MAX_PROGRAM)
    if sum(x.lstrip().startswith('question') for x in program.splitlines()) > MAX_QUESTIONS:
        raise Refused('more than %d questions' % MAX_QUESTIONS)
    if not isinstance(ids, (list, tuple)) or not all(isinstance(i, str) and ID_RE.match(i) for i in ids):
        raise Refused('question_ids must be a list of question names')
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, 'program.quod')
        with open(path, 'w', encoding='utf-8', errors='replace') as f:
            f.write(program)
        try:
            job, p = spare.pop(0).result() if spare else start()
        except OSError:  # retry a failed background launch on demand
            job, p = start()
        if p.poll() is not None:  # the waiting process has died
            job.close()
            job, p = start()
        try:
            try:
                out, err = p.communicate(json.dumps([*flags, path, *ids]).encode('ascii') + b'\n', timeout=SECONDS)
                code = p.returncode
            except subprocess.TimeoutExpired:
                job.close()
                out, err = p.communicate()
                code, err = None, err + b'\nstopped after %d s' % SECONDS
        finally:
            job.close()
            p.wait()
    return code, out.decode('utf-8', 'replace'), err.decode('utf-8', 'replace')


def verdict(r):
    said = _verdict(r)
    if r.get('status') == 'ANSWERED' and r.get('conventions'):
        said = '%s; depends on convention %s' % (said, ', '.join(r['conventions']))
    return said


def _verdict(r):
    if r.get('status') != 'ANSWERED':
        return 'REFUSED: %s' % (r.get('detail') or r.get('status'))
    condition = ' (' + INTEGER_PROMISE + ')' if r.get('basis') else ''
    if r.get('typed'):
        return TYPED_IN + condition
    if r.get('level') not in PROVED:
        return 'NOT PROVED (tested only)' + condition
    if r.get('basis'):
        return INTEGER_PROMISE
    if r.get('elimination'):
        return 'CHOSEN BY ELIMINATION (not proved: the other options are proved wrong; assumes exactly one option is right)'
    if r.get('confirmed') == 'independent' or marked(r):
        return 'PROVED (independently confirmed)'
    why = re.sub(r' (is|are) not re-checked$', '', str(r.get('final', '')).partition('not re-checked: ')[2])
    return 'PROVED BY ENGINE (not independently confirmed: %s)' % (why or 'no second check was made')


def rows(program, ids):
    """(result rows of run.py, faults of writing, why the run ended early or None)."""
    code, out, err = run((), program, ids)
    found = []
    for line in out.splitlines():
        try:
            found.append(json.loads(line))
        except ValueError:
            continue
    faults = [x for x in err.splitlines() if x.startswith('PROGRAM ERROR')]
    if not found:
        raise Refused('; '.join(faults) or (err.strip().splitlines() or ['no question of that name in the program'])[-1][:500])
    stated = typed_questions(program)
    for r in found:
        if r.get('q') in stated:
            r['typed'] = True
            if r.pop('k1_mark', None):
                r['trust'] = verdict(r)
    early = None if code in (0, 2) else 'the run ended early (%s); questions not listed have no answer' % (err.strip().splitlines() or [code])[-1]
    return found, faults, early


def check_quod(program, question_ids=None):
    found, faults, early = rows(program, question_ids or ())
    questions = []
    for r in found:
        claimed = r.get('status') == 'ANSWERED'
        q = {'q': r.get('q'), 'verdict': verdict(r), 'status': r.get('status'),
             'answer': r.get('answer') if claimed else None, 'option': r.get('option') if claimed else None,
             'level': r.get('level') if claimed else None, 'restated': r.get('restated', [])}
        for k in ('confirmed', 'trust', 'final', 'detail', 'warnings', 'conventions', 'defects', 'k1_mark', 'root_reading'):
            if r.get(k):
                q[k] = r[k]
        if claimed and r.get('basis'):
            q['basis'] = r['basis']
            q['trust'] = q['verdict']
        questions.append(q)
    res = {'questions': questions,
           'note': 'A verdict is about the program, not your original question: compare `restated` with the question.'}
    if faults:
        res['program_errors'] = faults
    if early:
        res['incomplete'] = early
    return json.dumps(res, indent=1)


MISMATCH_NOTE = ('Possible mismatches between the question and the reading (warnings only: they never change a '
                 'verdict, and no warning does not mean the translation is right):')


INSTRUCTIONS = ('Quod computes and checks maths written as .quod programs. A wrong translation of the question is the main '
                'risk, and the engine cannot detect it. So: translate the question twice, independently (a fresh context '
                'or another model for the second one, without looking at the first), and call cross_check_translations '
                'with both and the original question. Always show the user the restated question next to the answer. '
                'If the readings differ, show both restatements and ask the user which one they meant; never pick one '
                'yourself. Report the verdict and the trust label as given: never present a sampled or eliminated answer as proved.')


def mismatch_lines(question, restated):
    from quod.mismatch import flags
    if question is not None and (not isinstance(question, str) or len(question) > MAX_PROGRAM):
        raise Refused('question must be text of at most %d characters' % MAX_PROGRAM)
    found = flags(question, restated) if question else []
    return found


def restate_quod(program, question=None):
    code, _, err = run(('--restate', '--lint'), program)
    if code not in (0, 2) or not err.strip():
        raise Refused((err.strip().splitlines() or ['the program has no question'])[-1][:500])
    text = err.strip()
    if question:
        said = [l.strip() for l in text.splitlines() if l.strip().split(':')[0] in
                ('Unknowns', 'Given', 'With', 'Find', 'Options', 'Bounds')]
        found = mismatch_lines(question, said)
        text += '\n\n' + MISMATCH_NOTE + '\n' + ('\n'.join('- ' + f for f in found) if found else '- none found')
    return text


def quod_says(r):
    if r.get('status') != 'ANSWERED':
        return None
    return 'option %s' % r['option'] if r.get('option') else r.get('answer')


def verify_answer(program, claimed, question_id=None, question=None):
    found = rows(program, [question_id] if question_id is not None else ())[0]
    if len(found) != 1:
        raise Refused('the program has %d questions; give question_id' % len(found))
    r = found[0]
    verdict, reason = judge(r, claimed)
    res = {'q': r.get('q'), 'verdict': verdict, 'reason': reason, 'claimed': claimed,
           'quod': {'answer': quod_says(r), 'level': r.get('level') if quod_says(r) else None,
                       'confirmed': r.get('confirmed')},
           'restated': r.get('restated', []), 'note': 'The verdict is about the program: compare `restated` with the question.'}
    if r.get('k1_mark'):
        res['quod']['k1_mark'] = r['k1_mark']
    for k in ('warnings', 'conventions', 'basis', 'root_reading'):
        if r.get(k):
            res[k] = r[k]
    if question:
        res['possible_mismatches'] = mismatch_lines(question, r.get('restated', []))
        res['mismatch_note'] = MISMATCH_NOTE
    return json.dumps(res, indent=1)


def one(program, question_id):
    found = rows(program, [question_id] if question_id is not None else ())[0]
    if len(found) != 1:
        raise Refused('each program has %d questions; give question_id' % len(found))
    return found[0]


def chosen(r, program_text, question_id):
    """the text of the option a result chose (M05): from its own list, or from the `options` line of the program"""
    k, opts = r.get('option'), r.get('options')
    if not isinstance(opts, list):
        tables = []
        inside = question_id is None
        for line in program_text.splitlines():
            line = line.split('#', 1)[0].strip()
            if line.startswith('reading ') and ':' in line:
                line = line.split(':', 1)[1].strip()  # review: a table may be written on a reading line
            if line.startswith('question'):
                inside = question_id is None or line.split(None, 1)[1:] == [str(question_id)]
            elif inside and line.startswith('options '):
                tables.append([x.strip() for x in line[8:].split('|')])
        k_texts = {' '.join(str(t[k - 1]).split()) for t in tables if isinstance(k, int) and 1 <= k <= len(t)}
        return k_texts.pop() if len(k_texts) == 1 else None  # tables that disagree at k decide nothing
    if isinstance(opts, list) and isinstance(k, int) and 1 <= k <= len(opts):
        return ' '.join(str(opts[k - 1]).split())
    return None


def cross_check_translations(program_a, program_b, question_id=None, question=None):
    mismatch_lines(question, [])  # refuses a bad question before anything is computed
    a, b = one(program_a, question_id), one(program_b, question_id)
    sides = {}
    for name, r in (('a', a), ('b', b)):
        sides[name] = {'answer': quod_says(r), 'verdict': verdict(r), 'restated': r.get('restated', [])}
        for k in ('basis', 'k1_mark', 'warnings', 'root_reading'):
            if r.get(k):
                sides[name][k] = r[k]
        if question:
            sides[name]['possible_mismatches'] = mismatch_lines(question, r.get('restated', []))
    res = {}
    if a.get('basis') or b.get('basis'):
        result, reason = 'CANNOT COMPARE', INTEGER_PROMISE
    elif program_a.split() == program_b.split():
        result, reason = 'CANNOT COMPARE', 'the two programs are the same text: translate the question again, independently'
    elif any(r.get('status') != 'ANSWERED' or r.get('typed') for r in (a, b)):
        result, reason = 'CANNOT COMPARE', 'a side has no computed answer: see its verdict'
    else:
        if a.get('option') and b.get('option'):
            # M05: the same position in two option lists is not the same answer: the chosen options must read the same
            ca, cb = chosen(a, program_a, question_id), chosen(b, program_b, question_id)
            found = WRONG if a['option'] != b['option'] or None not in (ca, cb) and ca != cb else \
                CORRECT if ca is not None and ca == cb else UNKNOWN  # review: no readable table decides nothing
            answer = 'option %s' % a['option']
        else:
            x, y = (str(r.get('value', r.get('answer'))) for r in (a, b))
            found = compare(x, y)[0]
            if found == UNKNOWN:  # one may be an enclosure, which compare only takes on the value side
                found = compare(y, x)[0]
            if found == UNKNOWN:  # two enclosures: apart, they prove the answers differ; overlapping, nothing
                sx, sy = span(x), span(y)
                if sx and sy and (sx[1] < sy[0] or sy[1] < sx[0]):
                    found = WRONG
            answer = x
        if found == CORRECT:
            result, reason = 'AGREE', 'both translations give the same answer; this does not show either reads the question rightly'
            res = {'answer': answer, 'level': max((a['level'], b['level']), key=LEVELS.index)}
        elif found == WRONG:
            result, reason = 'DISAGREE', 'compare both restatements with the question: at least one is wrong'
        else:
            result, reason = 'CANNOT COMPARE', 'the two answers cannot be compared exactly'
    # how sure the reading is, kept apart from how sure the computation is (the verdicts)
    if result == 'AGREE':
        warned = any(sides[n].get('possible_mismatches') for n in sides)
        interpretation = ('READINGS AGREE%s: two translations give the same answer. This is not proof that either reads the '
                          'question rightly: show the user the restatement.' % (', BUT CHECK THE POSSIBLE MISMATCHES' if warned else ''))
    elif result == 'DISAGREE':
        interpretation = ('READINGS DIFFER: the question was read in two ways. Show the user both restatements and ask which '
                          'one they meant; do not pick one.')
    else:
        interpretation = 'NOT COMPARED: ' + reason
    return json.dumps({'result': result, 'interpretation': interpretation, 'reason': reason, **res, **sides}, indent=1)


def check_answer_key(program, key):
    if not isinstance(key, dict) or not key or len(key) > MAX_QUESTIONS:
        raise Refused('key must be an object of 1 to %d entries: question name -> answer' % MAX_QUESTIONS)
    found, faults, early = rows(program, list(key))
    found = {r.get('q'): r for r in found}
    table = []
    for q, claimed in key.items():
        r = found.get(q, {})
        verdict, reason = judge(r, claimed) if r else (UNKNOWN, 'no result for this question')
        entry = {'q': q, 'key': claimed, 'quod': quod_says(r), 'verdict': verdict, 'reason': reason}
        for k in ('basis', 'k1_mark', 'warnings', 'root_reading'):
            if r.get(k):
                entry[k] = r[k]
        table.append(entry)
    totals = {v: sum(x['verdict'] == v for x in table) for v in ('PROVED CORRECT', 'PROVED WRONG', UNKNOWN)}
    res = {'totals': totals, 'rows': table, 'note': 'Verdicts are about the program: check each translation with restate_quod.'}
    if faults:
        res['program_errors'] = faults
    if early:
        res['incomplete'] = early
    return json.dumps(res, indent=1)


def lint_quod(program):
    code, _, err = run(('--lint',), program)
    if code not in (0, 2) or not re.search(r'^\s*question\b', program, re.M):
        raise Refused((err.strip().splitlines() or ['the program has no question'])[-1][:500])
    return err.strip() or 'no faults of writing found'


def quod_language_help():
    # quod/LANGUAGE.md is a copy of docs/LANGUAGE.md that is installed with the package (tests keep them equal)
    with open(os.path.join(ROOT, 'quod', 'LANGUAGE.md'), encoding='utf-8') as guide:
        text = guide.read()

    def part(start, end):
        return text[text.index(start):text.index(end)]
    return ('Write a `.quod` program. Older `.flk` programs still work. Use lint_quod for warnings and check_quod '
            'to compute answers. Restate the question. Never write in the answer or a value '
            'you worked out by hand. Each question needs exactly one `answer` or `pick` line. Call restate_quod first and '
            'compare its words with the question: a wrong translation is not detected by the engine. Check that the data is '
            'consistent and state the check as a `given` (a false one, also without `var`, means no solution). Never turn a '
            'refusal into an answer by rearranging by hand: multiplying out, squaring or cancelling can add or move solutions.\n\n'
            # Keep the syntax and translation guards. Leave CLI checkpoints
            # and the details of precision refinement in the full guide.
            + part('## A question', '### Hints:')
            + '`hint x = 3/2, y = -1` proposes a solution. It is used only after verification.\n\n'
            + part('## Expressions', '    An integral is an enclosure')
            + part('  - `limit(e, x, a', '## How the engine treats')
            + part('## Probability', '## Claims')
            + part('## Guards against', '### Re-checking the answer'))


STRING = {'type': 'string', 'description': 'A .quod program: one or more `question NAME ... end` blocks. See quod_language_help.'}
TOOLS = {
    'check_quod': (check_quod, 'Compute and check the questions of a .quod program. A `hint x = 1, y = 2` line may propose a solution; it is certified or ignored. Per question: a verdict saying how far '
                  'the answer can be trusted, the answer, the evidence level and the question restated in plain words. '
                  'If basis is present, report the integer promise with the answer. Confirmation is conditional on that promise.',
                  {'program': STRING, 'question_ids': {'type': 'array', 'items': {'type': 'string'}}}, ['program']),
    'restate_quod': (restate_quod, 'Say in plain words what a .quod program asks, computing nothing. Use it to confirm a '
                    'translation before checking. Give `question` (the original wording) to get possible mismatches flagged.',
                    {'program': STRING, 'question': {'type': 'string'}}, ['program']),
    'quod_language_help': (quod_language_help, 'Short reference of the .quod language.', {}, []),
    'verify_answer': (verify_answer, 'Test your own answer: PROVED CORRECT, PROVED WRONG or CANNOT PROVE. The program must '
                      'compute the answer from the question, never state yours. For multiple choice claim the option number.',
                      {'program': STRING, 'claimed': {'type': ['string', 'number', 'boolean']}, 'question_id': {'type': 'string'},
                       'question': {'type': 'string'}},
                      ['program', 'claimed']),
    'check_answer_key': (check_answer_key, 'verify_answer for a whole answer key, one question after the other: a table and totals.',
                         {'program': STRING, 'key': {'type': 'object', 'description': 'question name -> answer or option number'}},
                         ['program', 'key']),
    'lint_quod': (lint_quod, 'Check a .quod program for writing faults and warnings without printing answers.', {'program': STRING}, ['program']),
    'cross_check_translations': (cross_check_translations, 'Run two translations of one question, written independently: '
                                 'AGREE, DISAGREE or CANNOT COMPARE, and apart from it an interpretation label. Give `question` '
                                 '(the original wording) to get possible mismatches flagged for each. The recommended guard against a misread question.',
                                 {'program_a': STRING, 'program_b': STRING, 'question_id': {'type': 'string'}, 'question': {'type': 'string'}},
                                 ['program_a', 'program_b']),
}


# Old clients can still import the functions or discover and call them via MCP.
check_flk = check_quod
restate_flk = restate_quod
flk_language_help = quod_language_help
lint_flk = lint_quod

for alias, target in [('check_flk', 'check_quod'), ('restate_flk', 'restate_quod'),
                      ('flk_language_help', 'quod_language_help'), ('lint_flk', 'lint_quod')]:
    fn, description, schema, required = TOOLS[target]
    TOOLS[alias] = (fn, f'Deprecated alias of {target}. {description}', schema, required)


def handle(method, params):
    """The result of one request; KeyError for an unknown method, ValueError for bad parameters."""
    if method == 'initialize':
        asked = params.get('protocolVersion')
        return {'protocolVersion': asked if asked in VERSIONS else VERSIONS[-1], 'capabilities': {'tools': {}},
                'serverInfo': {'name': 'quod', 'version': __version__}, 'instructions': INSTRUCTIONS}
    if method == 'ping':
        return {}
    if method == 'tools/list':
        return {'tools': [{'name': n, 'description': d, 'inputSchema': {'type': 'object', 'properties': p, 'required': r}}
                          for n, (_, d, p, r) in TOOLS.items()]}
    if method != 'tools/call':
        raise KeyError(method)
    args = params.get('arguments') or {}
    if params.get('name') not in TOOLS or not isinstance(args, dict):
        raise ValueError('unknown tool or bad arguments')
    f, _, known, required = TOOLS[params['name']]
    try:
        if set(args) - set(known) or set(required) - set(args):
            raise Refused('arguments are: %s' % (', '.join(known) or 'none'))
        text, failed = f(**args), False
    except Refused as e:
        text, failed = 'REFUSED: %s' % e, True
    except Exception as e:  # a fault of the server must not look like an answer, or end the session
        print('quod-mcp: %r' % e, file=sys.stderr, flush=True)
        text, failed = 'REFUSED: server fault: %s' % type(e).__name__, True
    return {'content': [{'type': 'text', 'text': text}], 'isError': failed}


def reply(line):
    """The message to send back for one line, or None."""
    def error(i, code, message):
        return {'jsonrpc': '2.0', 'id': i, 'error': {'code': code, 'message': message}}
    if len(line) > MAX_LINE:
        return error(None, -32600, 'message too long')
    try:
        m = json.loads(line.decode('utf-8'))
    except (ValueError, RecursionError):
        return error(None, -32700, 'parse error')
    if not isinstance(m, dict) or not isinstance(m.get('method', ''), str):
        return error(None, -32600, 'invalid request')
    if 'id' not in m or 'method' not in m:  # a notification, or a reply to nothing we asked
        return None
    params = m.get('params') or {}
    if not isinstance(params, dict):
        return error(m['id'], -32602, 'params must be an object')
    try:
        return {'jsonrpc': '2.0', 'id': m['id'], 'result': handle(m['method'], params)}
    except KeyError:
        return error(m['id'], -32601, 'method not found')
    except (ValueError, TypeError) as e:
        return error(m['id'], -32602, str(e))


def main():
    out = sys.stdout.buffer
    sys.stdout = sys.stderr  # nothing but protocol messages may reach the client
    # Replacing the used process must not block the next already-warm call.
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=1) as starter:
        try:
            serve(out, starter)
        finally:
            while spare:
                try:
                    job, p = spare.pop().result()
                except OSError:
                    continue
                job.close()
                p.communicate()


def serve(out, starter):
    while True:
        while len(spare) < POOL:
            spare.append(starter.submit(start))
        line = sys.stdin.buffer.readline(MAX_LINE + 2)
        if not line:
            return
        if len(line) > MAX_LINE:  # drop the rest of it
            rest = line
            while rest and not rest.endswith(b'\n'):
                rest = sys.stdin.buffer.readline(MAX_LINE)
        if line.strip():
            r = reply(line)
            if r is not None:
                out.write(json.dumps(r).encode('ascii') + b'\n')
                out.flush()


if __name__ == '__main__':
    main()
