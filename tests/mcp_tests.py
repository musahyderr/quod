"""The MCP server, spoken to as a client does: python -I -B tests/mcp_tests.py"""
import json
import os
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def program(path, *ids):
    """The named question blocks of an example file, as one program."""
    blocks, cur = {}, None
    for line in open(os.path.join(ROOT, path), encoding='utf-8').read().splitlines():
        if line.startswith('question '):
            cur = blocks[line.split()[1]] = []
        if cur is not None:
            cur.append(line)
        if line.strip() == 'end':
            cur = None
    return '\n'.join('\n'.join(blocks[i]) for i in ids) + '\n'


def main():
    sys.path.insert(0, ROOT)
    from mcp_server import pool_size
    assert [pool_size(x) for x in (None, '', 'x', '1', '3', '0', '99')] == [2, 2, 2, 1, 3, 1, 4]
    p = subprocess.Popen([sys.executable, '-I', '-B', os.path.join(ROOT, 'mcp_server.py')], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    n = [0]

    def send(msg):
        p.stdin.write((msg if isinstance(msg, str) else json.dumps(msg)).encode() + b'\n')
        p.stdin.flush()

    def ask(method, params=None):
        n[0] += 1
        send({'jsonrpc': '2.0', 'id': n[0], 'method': method, 'params': params or {}})
        r = json.loads(p.stdout.readline())
        assert r['id'] == n[0] and r['jsonrpc'] == '2.0', r
        return r

    def call(name, **arguments):
        r = ask('tools/call', {'name': name, 'arguments': arguments})['result']
        return r['isError'], r['content'][0]['text']

    r = ask('initialize', {'protocolVersion': '2025-06-18', 'capabilities': {}, 'clientInfo': {'name': 't', 'version': '0'}})['result']
    assert 'twice' in r['instructions'] and 'cross_check_translations' in r['instructions'] and 'restate' in r['instructions'], r
    assert r['protocolVersion'] == '2025-06-18' and 'tools' in r['capabilities'] and r['serverInfo']['name'] == 'quod', r
    send({'jsonrpc': '2.0', 'method': 'notifications/initialized'})  # no reply may follow
    assert ask('ping')['result'] == {}
    assert [t['name'] for t in ask('tools/list')['result']['tools']] == [
        'check_quod', 'restate_quod', 'quod_language_help', 'verify_answer', 'check_answer_key',
        'lint_quod', 'cross_check_translations', 'check_flk', 'restate_flk', 'flk_language_help', 'lint_flk']

    src = program('tests/smoke.flk', 's1', 's2', 's5', 's12') + program('bench/soundness.flk', 'p1')
    err, text = call('check_flk', program=src)
    got = {q['q']: q for q in json.loads(text)['questions']}
    assert not err, text
    assert got['s1']['verdict'] == 'PROVED (independently confirmed)' and got['s1']['answer'] == '6508/3465', got['s1']
    assert got['s2']['verdict'] == 'PROVED (independently confirmed)', got['s2']  # integrals are re-checked with Arb since check2
    assert got['s12']['verdict'].startswith('PROVED BY ENGINE (not independently confirmed: '), got['s12']  # non-linear real unknowns
    assert got['s5']['verdict'] == 'NOT PROVED (tested only)', got['s5']
    assert got['p1']['verdict'] == 'REFUSED: cannot prove that the infinite sum converges', got['p1']
    assert got['p1']['answer'] is None and got['p1']['level'] is None and got['s1']['restated'], got

    err, text = call('check_flk', program=src, question_ids=['s1'])
    assert not err and [q['q'] for q in json.loads(text)['questions']] == ['s1'], text
    err, text = call('restate_flk', program=program('tests/smoke.flk', 's1'))
    assert not err and 'the sum of 1/(2*r + 1)' in text and '6508' not in text, text
    err, text = call('flk_language_help')
    assert not err and 'answer e' in text and 'question' in text and len(text) < 12000, len(text)

    # refusals of the server itself: an id is never an option of run.py, size is limited, rubbish does not end it
    for args in ({'program': src, 'question_ids': ['--text']}, {'program': '#' * 30000}, {'program': 'question a\nanswer 1\nend\n' * 40}, {}):
        err, text = call('check_flk', **args)
        assert err and text.startswith('REFUSED: '), (args.keys(), text)
    err, text = call('check_flk', program='nonsense here\n')
    assert err and text.startswith('REFUSED: '), text
    send('{not json')
    assert json.loads(p.stdout.readline())['error']['code'] == -32700
    assert ask('no/such')['error']['code'] == -32601
    assert ask('tools/call', {'name': 'x'})['error']['code'] == -32602
    def verify(prog, claimed, **more):
        err, text = call('verify_answer', program=prog, claimed=claimed, **more)
        assert not err, text
        return json.loads(text)

    def q(name, *lines):
        return 'question %s\n%s\nend\n' % (name, '\n'.join(lines))

    s1, third, root = program('tests/smoke.flk', 's1'), q('t', 'let a = 2', 'answer 1/(1+a)'), q('r', 'answer sqrt(1+1)')
    mc, none = q('m', 'let a = 1', 'answer a+2', 'options 7 | 3 | 9 | 11'), q('n', 'let a = 1', 'answer a+2', 'options 7 | 4 | 9 | 11')
    lim, pair = program('tests/smoke.flk', 's5'), q('v', 'let a = 2', 'answer [1/(1+a), a-1+1]')
    for prog, claimed, want in (
            (s1, '6508/3465', 'PROVED CORRECT'), (s1, '2', 'PROVED WRONG'), (s1, 1.878, 'CANNOT PROVE'),  # a rounding
            (s1, 'about two', 'CANNOT PROVE'), (third, '0.333', 'CANNOT PROVE'), (third, 0.25, 'PROVED WRONG'),
            (root, '1.41421356237', 'CANNOT PROVE'), (root, '1.5', 'PROVED WRONG'),  # an enclosure never proves equality
            (mc, 2, 'PROVED CORRECT'), (mc, 'B', 'PROVED CORRECT'), (mc, '1', 'PROVED WRONG'), (mc, 7, 'CANNOT PROVE'),
            (none, 2, 'PROVED WRONG'), (pair, '[1/3, 2]', 'PROVED CORRECT'), (pair, '[1/3, 3]', 'PROVED WRONG'),
            (lim, '1', 'CANNOT PROVE'), (lim, '2', 'CANNOT PROVE'),                        # TESTED never says wrong
            (program('bench/soundness.flk', 'p1'), '5', 'CANNOT PROVE'),
            (q('h', 'answer 42'), 42, 'CANNOT PROVE')):                                    # the answer typed in
        got = verify(prog, claimed)
        assert got['verdict'] == want and got['reason'], (prog, claimed, got)
    got = verify(s1, '2')
    assert got['quod'] == {'answer': '6508/3465', 'level': 'EXHAUSTIVE', 'confirmed': 'independent',
                           'k1_mark': 'checked by K1 — only the maths of the code as written'}, got
    assert verify(s1 + third, '1/3', question_id='t')['verdict'] == 'PROVED CORRECT'
    err, text = call('verify_answer', program=s1 + third, claimed='1')
    assert err and 'question_id' in text, text

    err, text = call('check_answer_key', program=s1 + mc + lim, key={'s1': '6508/3465', 'm': 4, 's5': '1', 'zz': 1})
    got = json.loads(text)
    assert not err and got['totals'] == {'PROVED CORRECT': 1, 'PROVED WRONG': 1, 'CANNOT PROVE': 2}, text
    assert [(x['q'], x['key'], x['quod'], x['verdict']) for x in got['rows']][:2] == [
        ('s1', '6508/3465', '6508/3465', 'PROVED CORRECT'), ('m', 4, 'option 2', 'PROVED WRONG')], text
    err, text = call('check_answer_key', program=s1, key={})
    assert err, text

    # answers typed in rather than computed get no PROVED verdict, however they are dressed up
    typed = [('answer 42',), ('answer 42+0',), ('x := 42', 'answer x'), ('let x = 42', 'answer x'), ('answer 6*7',),
             ('let x = 42', 'let y = x', 'answer y*1'), ('let z = 0', 'answer 42+z'), ('f(x) := x', 'answer f(42)'),
             ('var t in R', 'given t = 1', 'find v = value t', 'answer 42 + 0*v'), ('answer [1, 2]',),
             ('pick OPT = 42', 'options 40 | 41 | 42 | 43'), ('let x = 42', 'pick OPT = x', 'options 40 | 41 | 42 | 43'),
             ('answer 3', 'options 7 | 3 | 9 | 11')]
    computed = [('let n = 10', 'answer n*(n+1)/2'), ('answer sqrt(1764)',), ('answer sum(k for k in 1..9)',),
                ('var t in R', 'given 2t = 84', 'find v = value t', 'answer v'), ('f(x) := x*x', 'let a = 6', 'answer f(a)+a'),
                ('pick OPT^2 = 9', 'options 2 | 3 | 4 | 5'), ('pick OPT = sum(k for k in 1..9)', 'options 40 | 45 | 50 | 55')]
    for flag, cases in ((True, typed), (False, computed)):
        prog = ''.join(q('c%d' % i, *lines) for i, lines in enumerate(cases))
        err, text = call('check_flk', program=prog)
        for x in json.loads(text)['questions']:
            assert (x['verdict'] == 'ANSWER TYPED IN, NOT COMPUTED') == flag, (cases[int(x['q'][1:])], x)
            assert flag or x['verdict'].startswith('PROVED'), (cases[int(x['q'][1:])], x)
    got = verify(q('h', 'let x = 42', 'answer x+0'), 42)
    assert got['verdict'] == 'CANNOT PROVE' and got['reason'].startswith('ANSWER TYPED IN, NOT COMPUTED'), got
    err, text = call('check_answer_key', program=q('h', 'answer 42+0'), key={'h': 41})
    assert json.loads(text)['rows'][0]['reason'].startswith('ANSWER TYPED IN'), text

    def cross(a, b, **more):
        err, text = call('cross_check_translations', program_a=a, program_b=b, **more)
        assert not err, text
        return json.loads(text)

    nine, nine2 = q('k', 'answer sum(k for k in 1..9)'), q('k', 'let n = 9', 'answer n*(n+1)/2')
    got = cross(nine, nine2)
    assert got['result'] == 'AGREE' and got['answer'] == '45' and got['level'] in ('EXACT', 'EXHAUSTIVE'), got
    got = cross(lim, q('s5', 'answer 1.0*sqrt(1)'))  # a TESTED side makes the pair TESTED
    assert got['result'] != 'AGREE' or got['level'] == 'TESTED', got
    got = cross(nine, q('k', 'answer sum(k for k in 1..8)'))
    assert got['result'] == 'DISAGREE' and got['a']['restated'] and got['b']['restated'] and got['b']['answer'] == '36', got
    for a, b in ((nine, q('k', 'answer 45')), (nine, program('bench/soundness.flk', 'p1')), (nine, nine)):
        got = cross(a, b)
        assert got['result'] == 'CANNOT COMPARE' and got['reason'], got
    got = cross(s1 + nine, nine2, question_id='k')
    assert got['result'] == 'AGREE', got
    got = cross(q('m', 'pick OPT = sum(k for k in 1..9)', 'options 40 | 45 | 50 | 55'), q('m', 'let n = 9', 'answer n*(n+1)/2', 'options 40 | 45 | 50 | 55'))
    assert got['result'] == 'AGREE' and got['answer'] == 'option 2', got
    # interpretation is labelled apart from verification; the original question is checked against both readings
    got = cross(nine, nine2, question='What is the sum of the whole numbers from 1 to 9?')
    assert got['interpretation'].startswith('READINGS AGREE') and got['a']['possible_mismatches'] == [] and got['b']['possible_mismatches'] == [], got
    got = cross(nine, q('k', 'answer sum(k for k in 1..8)'), question='What is the sum of the whole numbers from 1 to 9?')
    assert got['interpretation'].startswith('READINGS DIFFER') and got['b']['possible_mismatches'] and not got['a']['possible_mismatches'], got
    got = cross(nine, nine)
    assert got['interpretation'].startswith('NOT COMPARED'), got
    got = cross(nine, nine2)
    assert 'possible_mismatches' not in got['a'], got
    # enclosures that do not overlap prove the answers differ; overlapping ones prove nothing
    real_max, int_max = q('k', 'var x in [0, 13]', 'find m = max x*(13 - x)', 'answer m'), q('k', 'var x in 1..12', 'find m = max x*(13 - x)', 'answer m')
    got = cross(real_max, int_max)
    assert got['result'] == 'DISAGREE' and got['interpretation'].startswith('READINGS DIFFER'), got
    got = cross(real_max, q('k', 'var x in [0, 13]', 'find m = max 13x - x^2', 'answer m'))
    assert got['result'] == 'CANNOT COMPARE', got
    err, text = call('cross_check_translations', program_a=nine, program_b=nine2, question='x' * 20001)
    assert err and 'question' in text, text

    err, text = call('lint_flk', program=s1)
    assert not err and text == 'no faults of writing found', text
    err, text = call('lint_flk', program=q('bad', 'var x in R') + s1)
    assert not err and 'PROGRAM ERROR question bad' in text, text
    err, text = call('lint_flk', program='nonsense here\n')
    assert err, text

    # a waiting process has started and loaded the engine; it serves one call, and nothing of a call reaches the next
    small = program('tests/smoke.flk', 's1')
    time.sleep(3)
    t = time.perf_counter()
    err, text = call('check_flk', program='f(x) := x\n' + small)
    took = time.perf_counter() - t
    assert not err and took < 0.3, 'a small call after a pause took %.0f ms' % (took * 1000)
    time.sleep(3)
    for _ in range(2):  # back to back: each finds a worker of its own already loaded
        t = time.perf_counter()
        err, text = call('check_flk', program=small)
        took = time.perf_counter() - t
        assert not err and took < 0.3, 'a back-to-back call took %.0f ms' % (took * 1000)
    err, text = call('check_flk', program='question t\nanswer f(1)\nend\n')
    assert not err and json.loads(text)['questions'][0]['verdict'].startswith('REFUSED: '), text

    p.stdin.close()
    assert p.wait(30) == 0
    print('mcp: all passed')


if __name__ == '__main__':
    main()
