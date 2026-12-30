"""tools/certify_claim.py: true claims give a folder that replays alone; false, unconfirmed and tampered ones are refused.

    python -I -B tests/certify_tests.py
"""
import json
import os
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BAD = []


def report(name, ok, detail=''):
    print('%s %s %s' % ('ok  ' if ok else 'FAIL', name, '' if ok else detail))
    if not ok:
        BAD.append(name)


def run(*args):
    p = subprocess.run([sys.executable, '-I', '-B', *args], capture_output=True, text=True, timeout=600)
    return p.returncode, p.stdout + p.stderr


TRUE = {
    'roots': {'claim': 'roots', 'poly': '(x-1)^2*(x+1)', 'a': '-1', 'b': '1', 'count': 2},
    'positive': {'claim': 'positive', 'poly': [1, -1, 1], 'a': '-10', 'b': '10'},
    'identity': {'claim': 'identity', 'lhs': '1/(x-1) - 1/(x+1)', 'rhs': '2/(x^2-1)'},
    'count': {'claim': 'count', 'ranges': {'a': [1, 50], 'b': [1, 50]}, 'condition': '(a*a+b*b) % 25 == 0 and not (a >= b or a == 3)', 'count': 121},
}
FALSE = {
    'roots': dict(TRUE['roots'], count=1),
    'positive': {'claim': 'positive', 'poly': 'x^2 - 2', 'a': '0', 'b': '2'},
    'identity': dict(TRUE['identity'], rhs='2/(x^2+1)'),
    'count': dict(TRUE['count'], count=120),
}


def main():
    tool = os.path.join(ROOT, 'tools', 'certify_claim.py')
    with tempfile.TemporaryDirectory() as tmp:
        def certify(name, spec):
            path, out = os.path.join(tmp, name + '.json'), os.path.join(tmp, name)
            json.dump(spec, open(path, 'w'))
            return run(tool, path, out) + (out,)

        for kind, spec in TRUE.items():
            code, text, out = certify('true_' + kind, spec)
            report('%s is certified' % kind, code == 0, text)
            if code == 0:
                code, text = run(os.path.join(out, 'replay.py'))
                report('%s replays alone' % kind, code == 0 and 'VERIFIED' in text, text)
        for kind, spec in FALSE.items():
            code, text, out = certify('false_' + kind, spec)
            report('false %s is rejected' % kind, code == 1 and 'NO CERTIFICATE' in text and not os.path.exists(out), text)

        out = os.path.join(tmp, 'true_roots')
        path = os.path.join(out, 'certificate.json')
        good = open(path).read()
        edits = {'the claimed count': lambda c: c['claim'].update(count=1),
                 'the polynomial': lambda c: c['claim'].update(poly='(x-1)^2*(x+3)', count=1),
                 'a Sturm coefficient': lambda c: c['witness']['chain'][0].__setitem__(0, '7'),
                 'a sign count': lambda c: c['witness'].update(changes_at_a=9)}
        for name, edit in edits.items():
            cert = json.loads(good)
            edit(cert)
            json.dump(cert, open(path, 'w'))
            code, text = run(os.path.join(out, 'replay.py'))
            report('replay rejects a changed %s' % name, code == 1 and 'REJECTED' in text, text)

    sys.path[:0] = [ROOT, os.path.join(ROOT, 'tools')]
    from certify_claim import not_confirmed
    row = {'status': 'ANSWERED', 'answer': '0', 'level': 'EXACT', 'confirmed': 'independent', 'final': 'confirmed'}
    report('a confirmed result passes', not_confirmed(row, '0') is None)
    for name, change in {'engine-only': {'confirmed': 'engine-only', 'final': 'not re-checked: x'}, 'refused': {'status': 'INCONCLUSIVE'},
                         'another answer': {'answer': '1'}}.items():
        report('%s gives no certificate' % name, bool(not_confirmed(dict(row, **change), '0')))

    print('FAILED %d' % len(BAD) if BAD else 'ALL PASSED')
    return 1 if BAD else 0


if __name__ == '__main__':
    sys.exit(main())
