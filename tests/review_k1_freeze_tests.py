"""Frozen bytes and coverage accounting. A proof file alone is never a check."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
kernel = root / 'kernel/k1/kernel.py'
src = root / 'tests/review/k1_freeze.flk'
py = [sys.executable, '-I', '-B']
bad = []


def expect(name, ok):
    print('ok' if ok else 'FAIL', name)
    if not ok:
        bad.append(name)


with tempfile.TemporaryDirectory() as tmp:
    d = Path(tmp)
    changed = d / 'kernel.py'
    changed.write_bytes(kernel.read_bytes() + b'\n# drift\n')
    p = subprocess.run(py + [root / 'tests/k1_tests.py'], capture_output=True,
                       env=dict(os.environ, K1_KERNEL=str(changed)))
    expect('changed kernel fails before replay', p.returncode == 1 and b'hash mismatch' in p.stdout)
    query = d / 'query'
    proof = d / 'proof'
    query.write_text('["exact",2]')
    for term, result, code in [(2, 2, 0), (2, 3, 1), (3, 3, 1)]:
        proof.write_text('{"rule":"point","inputs":[%d],"result":[%d,%d]}\n' % (term, term, term)
                         + '{"rule":"exact","inputs":[["exact",%d],[1]],"result":%d}\n' % (term, result))
        p = subprocess.run(py + [kernel, query, proof], capture_output=True)
        expect('query 2, term %d, result %d' % (term, result), p.returncode == code)

    from quod import program
    shared, qs = program.parse_program(src.read_text(encoding='utf8'), src.name)
    rows = [program.run_question(q, shared) for q in qs]
    data = d / 'rows.jsonl'
    for name, batch, valid in [('complete', rows, True), ('missing', rows[:-1], False),
                               ('duplicate', rows + rows[:1], False), ('empty', [], False)]:
        data.write_bytes(b''.join((json.dumps(r) + '\n').encode() for r in batch))
        p = subprocess.run(py + [root / 'tools/k1_coverage.py', src, data], capture_output=True)
        ok = p.returncode == (0 if valid else 1)
        if valid and ok:
            report = json.loads(p.stdout)
            ok = (report['eligible'] == 12 and report['rows'] == 15
                  and report['checked'] == sum(r.get('k1_mark') == 'checked by K1 — only the maths of the code as written' for r in rows))
        expect(name + ' corpus', ok)
sys.exit(int(bool(bad)))
