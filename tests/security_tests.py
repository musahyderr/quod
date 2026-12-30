"""Hostile inputs through the real entry points, under the real limits.

    python -I -B tests/security_tests.py
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FAILED = []


def report(name, ok, detail=''):
    print(('ok   ' if ok else 'FAIL ') + name + ('' if ok else ': %s' % str(detail)[:600]), flush=True)
    if not ok:
        FAILED.append(name)


def py(*args, stdin=None, timeout=300, cwd=None):
    return subprocess.run([sys.executable, '-I', '-B', *args], input=stdin, capture_output=True, timeout=timeout, cwd=cwd)


def server(lines, timeout=400):
    """Send raw lines to mcp_server.py; (replies, process)."""
    p = py(os.path.join(ROOT, 'mcp_server.py'), stdin=b''.join(x + b'\n' for x in lines), timeout=timeout)
    return [json.loads(x) for x in p.stdout.splitlines()], p


def call(i, name, **arguments):
    return json.dumps({'jsonrpc': '2.0', 'id': i, 'method': 'tools/call', 'params': {'name': name, 'arguments': arguments}}).encode()


def text(reply):
    return reply['result']['content'][0]['text']


def no_paths(s):
    """No traceback and no path of this computer."""
    low = s.replace('\\\\', '\\').replace('\\', '/').lower()
    bad = [ROOT, tempfile.gettempdir(), os.path.expanduser('~')]
    return 'Traceback' not in s and not any(b.replace('\\', '/').lower() in low for b in bad)


def q(*lines, name='a'):
    return 'question %s\n%s\nend\n' % (name, '\n'.join(lines))


def files_tests(tmp):
    # ordinary text that looks like code stays text
    marker = os.path.join(tmp, 'made').replace('\\', '/')
    hostile = ['answer __import__("os")', 'answer open("%s", 1)' % marker, 'answer eval("1")', 'answer x.__class__',
               'answer __class__(1)', 'answer getattr(1, "x")', 'def __init__(x) = x\nanswer __init__(1)']
    r, p = server([call(i, 'check_flk', program=q(h)) for i, h in enumerate(hostile)])
    report('one reply for each hostile program', len(r) == len(hostile), (len(r), len(hostile)))  # zip would stop early
    for h, x in zip(hostile, r):
        t = text(x)
        report('no code from a program: %s' % h.split('\n')[0][:40], not os.path.exists(marker) and 'Traceback' not in t
               and ('__init__' in h or '"status": "ANSWERED"' not in t), t)


def resource_tests():
    cases = {
        'a tower of powers': 'answer 10^10^10',
        'a huge factorial': 'answer factorial(10^8)',
        'a huge enumeration': 'answer count(1 for a in 1..10^9 for b in 1..10^9 if a = b)',
        'a huge list': 'answer len([k for k in 1..10^10])',
        'memory in one step': 'answer 2^(10^11)',
        'deep parentheses': 'answer %s1%s' % ('(' * 9000, ')' * 9000),
        'deep minus signs': 'answer %s1' % ('-' * 19000),
        'a long sum': 'answer 1%s' % ('+1' * 9000),
        'a huge literal': 'answer %s' % ('9' * 19000),
        'recursion': 'f(x) := f(x+1)\nanswer f(1)',
        'many spaces': 'derived x := 1%sb\nanswer 1' % (' ' * 19000),
    }
    for name, body in cases.items():
        t0 = time.time()
        r, p = server([call(1, 'check_flk', program=q(body) + q('answer 1+1', name='b'))])
        t = text(r[0]) if r else p.stderr.decode('utf-8', 'replace')
        report('contained: %s (%.0f s)' % (name, time.time() - t0), bool(r) and no_paths(t) and time.time() - t0 < 300, t)

    # lets that double: the free names must not be walked once per use
    body = '\n'.join('x%d := x%d + x%d' % (k, k + 1, k + 1) for k in range(40)) + '\nx40 := 1\nanswer x0'
    t0 = time.time()
    r, p = server([call(1, 'lint_flk', program=q(body))])
    report('contained: names that double (%.0f s)' % (time.time() - t0), time.time() - t0 < 60, text(r[0]))

    for sep in ('\r', '\x0c', '\u2028'):
        prog = ''.join('question q%d%sanswer 1%send%s' % (k, sep, sep, sep) for k in range(31))
        r, p = server([call(1, 'lint_flk', program=prog)])
        report('the limit on questions holds for line break %r' % sep, 'more than 30 questions' in text(r[0]), text(r[0]))


def protocol_tests():
    hostile = [b'{', b'[1]', b'null', b'\xff\xfe', b'[' * 100000, b'{"id":1,"method":5}', b'{"id":1,"method":"nope"}',
               b'{"id":1,"method":"tools/call","params":[1]}', b'{"id":1,"method":"tools/call","params":{"name":[1]}}',
               b'{"id":1,"method":"tools/call","params":{"name":"check_flk","arguments":[1]}}',
               b'{"id":' + b'9' * 5000 + b',"method":"ping"}', b'x' * 1100000,
               call(2, 'check_flk', program=5), call(3, 'check_flk', program='question a\nanswer 1\nend', question_ids=['--text']),
               call(4, 'check_flk', program='question a\nanswer 1\nend', question_ids=['..\\..\\x']),
               call(5, 'check_flk', program='x' * 30000), call(6, 'lint_flk', program='\ud800\x00'),
               call(7, 'check_flk', program='let = =\n' + q('answer 1')), call(8, 'check_answer_key', program=q('answer 1'), key={'--lint': 1}),
               b'{"jsonrpc":"2.0","id":99,"method":"ping"}']
    r, p = server(hostile)
    out = (p.stdout + p.stderr).decode('utf-8', 'replace')
    report('protocol: every line is answered and the server lives', p.returncode == 0 and len(r) == len(hostile) and r[-1].get('id') == 99,
           (p.returncode, len(r), out[-600:]))
    report('protocol: no traceback or local path', no_paths(out), out[-600:])


def certify_tests(tmp):
    def certify(claim):
        path, out = os.path.join(tmp, 'claim.json'), os.path.join(tmp, 'out')
        shutil.rmtree(out, ignore_errors=True)
        with open(path, 'w') as f:
            json.dump(claim, f)
        p = py(os.path.join(ROOT, 'tools', 'certify_claim.py'), path, out)
        return p.returncode, p.stdout.decode('utf-8', 'replace'), os.path.exists(out)
    code, out, made = certify({'claim': 'roots', 'var': 'x) := 1\nanswer 1\n#', 'poly': [-1, 1], 'a': '0', 'b': '2', 'count': 1})
    report('certify: a variable name cannot write program lines', code == 1 and 'name' in out and not made, out)
    code, out, made = certify({'claim': 'count', 'ranges': {'a': [1, 2]}, 'condition': 'a > 0 or "1)\\nanswer 2"', 'count': 2})
    report('certify: a string cannot write program lines', code == 1 and 'not allowed' in out and not made, out)

    def replay(claim):
        d = os.path.join(tmp, 'cert')
        os.makedirs(d, exist_ok=True)
        shutil.copyfile(os.path.join(ROOT, 'tools', 'certify_replay.py'), os.path.join(d, 'replay.py'))
        sys.path.insert(0, os.path.join(ROOT, 'tools'))
        import certify_replay
        with open(os.path.join(d, 'certificate.json'), 'w') as f:
            json.dump({'claim': claim, 'witness': {}}, f)
        with open(os.path.join(d, 'CLAIM.md'), 'w') as f:
            f.write(certify_replay.sentence(claim) + '\n')
        try:
            p = py(os.path.join(d, 'replay.py'), timeout=30)
        except subprocess.TimeoutExpired:
            return None, 'still running after 30 s'
        return p.returncode, p.stdout.decode('utf-8', 'replace')
    for name, claim in {
        'nested powers in a count': {'claim': 'count', 'ranges': {'a': [10, 10]}, 'condition': '((((a^200)^200)^200)^200) > 0', 'count': 1},
        'squarings in a count': {'claim': 'count', 'ranges': {'a': [3, 3]}, 'condition': '%sa%s > 0' % ('(' * 4, '^200)' * 4), 'count': 1},
        'nested powers in a polynomial': {'claim': 'positive', 'poly': '((x^200+1)^200)^200', 'a': '0', 'b': '1'},
        'nested powers of a number': {'claim': 'positive', 'poly': [1], 'a': '0', 'b': '((((10^200)^200)^200)^200)'},
    }.items():
        code, out = replay(claim)
        report('replay rejects quickly: %s' % name, code == 1 and out.startswith('REJECTED'), (code, out))


if __name__ == '__main__':
    with tempfile.TemporaryDirectory() as tmp:
        protocol_tests()
        files_tests(tmp)
        certify_tests(tmp)
        resource_tests()
    print('%d failed' % len(FAILED))
    sys.exit(1 if FAILED else 0)
