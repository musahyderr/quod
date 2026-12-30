"""Checkpoint and resume (quod/checkpoint.py): a run stopped half way reaches the verdict of an uninterrupted one.

  python -I -B tests/resume_tests.py
"""
import glob
import json
import os
import subprocess
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.setrecursionlimit(5000)
from quod import checkpoint, program  # noqa: E402

FAILED = []


def expect(name, cond, got=''):
    print('%s %s' % ('PASS' if cond else 'FAIL', name), '' if cond else got)
    if not cond:
        FAILED.append(name)


def key(r):
    return r['status'], r.get('option'), r.get('answer'), r.get('level'), r.get('detail')


SEARCHES = {
    'box search': 'var x, y in [-10, 10]\ngiven x^2 + y^2 = 5\ngiven x*y = 2\ngiven x > 0\nfind n = count x\nanswer n\n',
    'certified box search': 'var x, y in [-10, 10]\ngiven x^2 + y^2 = 5\ngiven x*y = 2\nhint x = 1, y = 2\nfind n = count x\nanswer n\n',
    'optimum': 'var x, y in [-3, 3]\ngiven x^2 + y^2 <= 4\nfind m = max x*y + x\nanswer m > 2\n',
    'integer enumeration': 'var a, b in 1..60\ngiven a^2 + b^2 = 2500\ngiven a < b\nfind v = value a*b\nanswer v\n',
}


class Kill(BaseException):
    pass


def run(path):
    shared, qs = program.parse_program(open(path, encoding='utf-8').read(), os.path.basename(path))
    return program.run_question(qs[0], shared)


def with_env(path, resume, f):
    os.environ['FLK_CHECKPOINT'] = path
    os.environ['FLK_RESUME'] = '1' if resume else ''
    try:
        return f()
    finally:
        del os.environ['FLK_CHECKPOINT'], os.environ['FLK_RESUME']


def killed_at(path, saves):
    """Run with a save at every step and die after `saves` of them."""
    real, n = checkpoint.Store.write, [0]

    def write(self):
        real(self)
        n[0] += 1
        if n[0] == saves:
            raise Kill
    checkpoint.Store.write, checkpoint.INTERVAL, keep = write, 0.0, checkpoint.INTERVAL
    try:
        with_env(path, False, lambda: run(path))
        return False
    except Kill:
        return True
    finally:
        checkpoint.Store.write, checkpoint.INTERVAL = real, keep


with tempfile.TemporaryDirectory() as tmp:
    for name, body in SEARCHES.items():
        path = os.path.join(tmp, 't.flk')
        open(path, 'w').write('question 1\n' + body + 'end\n')
        base = run(path)
        killed = killed_at(path, 7)
        files = glob.glob(path + '.*.ckpt')
        r = with_env(path, True, lambda: run(path))
        expect('%s: killed and resumed = uninterrupted' % name, killed and files and r.get('resumed') and key(r) == key(base),
               (killed, files, base, r))
        expect('%s: the finished run removes its checkpoint' % name, not glob.glob(path + '.*.ckpt'))

    # a checkpoint of another question, engine or a damaged one is refused
    body = 'question 1\n' + SEARCHES['box search'] + 'end\n'
    open(path, 'w').write(body)
    base = run(path)
    for name, spoil in [('other question', lambda f: open(path, 'w').write(body.replace('= 5', '= 5.0'))),
                        ('other engine', lambda f: None),
                        ('damaged', lambda f: open(f, 'r+').write('{"x"')),
                        ('edited', lambda f: edit(f))]:
        def edit(f):
            text = open(f).read()
            open(f, 'w').write(text.replace('"stack": [[', '"stack": [], "was": [[', 1))
        open(path, 'w').write(body)
        killed_at(path, 7)
        f = glob.glob(path + '.*.ckpt')[0]
        spoil(f)
        keep = checkpoint.engine_version
        if name == 'other engine':
            checkpoint.engine_version = lambda: 'another'
        r = with_env(path, True, lambda: run(path))
        checkpoint.engine_version = keep
        expect('%s: refused, computed afresh' % name, not r.get('resumed') and key(r) == key(base), r)

    killed_at(path, 7)
    r = with_env(path, False, lambda: run(path))
    expect('without --resume nothing is read', not r.get('resumed') and key(r) == key(base), r)

    # Windows: a scanner or indexer can hold a file for a moment; neither a save nor the removal may give up at once
    def held(real):
        left = [2]

        def f(*a):
            if left[0]:
                left[0] -= 1
                raise PermissionError('held by another program')
            return real(*a)
        return f
    for name in ('replace', 'remove'):
        open(path, 'w').write(body)
        killed_at(path, 3)
        real = getattr(os, name)
        setattr(os, name, held(real))
        r = with_env(path, True, lambda: run(path))
        setattr(os, name, real)
        expect('file briefly held at %s: checkpoint still removed' % name,
               key(r) == key(base) and not glob.glob(path + '.*.ckpt*'), (glob.glob(path + '.*'), r))

    # a real kill of run.py half way
    slow = 'question 1\nvar x, y in [-3, 3]\ngiven x^2 + y^2 <= 4\nfind m = max x*y + x\nanswer m > 0\nend\n'
    open(path, 'w').write(slow)
    cmd = [sys.executable, '-I', '-B', os.path.join(ROOT, 'run.py')]

    def out(args):
        p = subprocess.run(cmd + args + [path], capture_output=True, text=True)
        lines = p.stdout.splitlines()
        return json.loads(lines[-1]) if lines else {"status": "NO OUTPUT", "detail": "exit %s: %s" % (p.returncode, p.stderr[-800:])}
    t0 = time.time()
    base = out([])
    took = time.time() - t0
    p = subprocess.Popen(cmd + ['--checkpoint', path], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         env={**os.environ, 'FLK_CKPT_INTERVAL': '0.2'})  # save often: the question is over in about 2 s
    end = time.time() + 30
    while time.time() < end and not glob.glob(path + '.*.ckpt') and p.poll() is None:
        time.sleep(0.05)
    time.sleep(max(0.0, took / 4))
    p.kill()
    p.wait()
    had = glob.glob(path + '.*.ckpt')
    r = out(['--resume'])
    expect('run.py killed (%.1f s run), then --resume' % took, had and r.get('resumed') and key(r) == key(base), (had, base, r))

# review of c991dec: a change in a nested engine file (quod/exactcore/) must invalidate saved searches
from quod import checkpoint
names = checkpoint.engine_files()
expect('engine version covers nested files', any(n.replace(os.sep, '/').startswith('exactcore/') for n in names), names[:5])
real = checkpoint.engine_files
v0 = checkpoint.engine_version()
checkpoint._read = lambda path, real_read=checkpoint._read: real_read(path) + (b'#changed' if path.replace(os.sep, '/').endswith('exactcore/ball.py') else b'')
expect('editing quod/exactcore/ball.py changes the engine version', checkpoint.engine_version() != v0, None)

print('%d failed: %s' % (len(FAILED), '; '.join(FAILED)))
sys.exit(1 if FAILED else 0)
