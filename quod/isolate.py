"""Run every question of a file behind a process boundary, one after the other.

The engine's own time limit only works while the engine looks at its clock. A crash of Python, one
huge power or a memory blow-up needs a boundary outside the process. Each question therefore gets a
process with a hard time limit and a hard memory limit (sandbox.py). A question that breaks
one of them is recorded with the cause and without an answer; the rest of the file runs on.
"""
import json
import os
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _sandbox():
    """sandbox.py, also when this file runs as the worker script (python -I quod/pool.py: no package, no script folder)."""
    if __package__:
        from . import sandbox
        return sandbox
    import importlib.util
    if '_quod_sandbox' not in sys.modules:
        spec = importlib.util.spec_from_file_location('_quod_sandbox', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'sandbox.py'))
        sys.modules['_quod_sandbox'] = module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
    return sys.modules['_quod_sandbox']
MEMORY_MB = 1024
GRACE = 16.0  # seconds beyond everything the engine may use by its own rules


def hard_limit(q):
    """The search, the bounds, the re-check and the declared checks have their own limits, per reading."""
    from . import guard, program
    return max(1, len(q.readings)) * (program.TIME_LIMIT + 3 * guard.CHECK_LIMIT) + GRACE


def run_file(path, ids=None, engine=ROOT, worker=None, hard=None, memory_mb=MEMORY_MB):
    """Yield one result per question, in file order, strictly one at a time. The process is kept for the next question,
    with a fresh copy of the engine (pool.py); with a worker script of its own every question starts one."""
    from .program import parse_program
    _, qs = parse_program(open(path, encoding='utf-8').read(), os.path.basename(path))
    tasks = [(path, k, q, hard or hard_limit(q)) for k, q in enumerate(qs) if not ids or q.qid in ids]
    if worker is None:
        from . import pool
        for d in pool.run(tasks, 1, engine, None, memory_mb):
            yield d.row
        return
    for path, k, q, seconds in tasks:
        yield run_one(path, k, q, engine, worker, seconds, memory_mb)


def run_one(path, k, q, engine, worker, hard, memory_mb):
    t0 = time.time()

    def lost(status, detail):
        return {'q': q.qid, 'defects': q.defects, 'status': status, 'option': None, 'answer': None, 'level': None,
                'time': round(time.time() - t0, 2), 'detail': detail}
    cmd = [sys.executable, '-I', '-B', worker or os.path.abspath(__file__), os.path.abspath(engine), os.path.abspath(path), str(k)]
    job = Job(memory_mb)
    try:
        # the worker waits for one byte, so it cannot run before it is inside the job
        p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, **job.popen_kwargs())
        try:
            job.add(p)
            out, err = p.communicate(b'g', timeout=hard)
        except subprocess.TimeoutExpired:
            return lost('TIMEOUT', 'stopped from outside after %g s: the engine did not stop by itself' % hard)
        finally:
            job.close()  # ends the process if it is still running
            p.wait()
            for f in (p.stdin, p.stdout, p.stderr):
                f.close()
    finally:
        job.close()
    lines = out.decode('utf-8', 'replace').strip().splitlines()
    why = err.decode('utf-8', 'replace').strip().splitlines()[-1:] or ['no message']
    if p.returncode == 0 and lines:
        r = json.loads(lines[-1])
        if 'engine fault: MemoryError' not in r.get('detail', ''):
            return r
        why = ['MemoryError']
    if why[0].startswith('MemoryError') or job.over:  # over: the macOS watchdog ended it
        return lost('OUT_OF_MEMORY', 'needed more than %d MB' % memory_mb)
    return lost('CRASHED', 'process died with exit code 0x%X: %s' % (p.returncode & 0xFFFFFFFF, why[0][:200]))


Job = _sandbox().Job  # Windows job object, Linux and macOS process groups; also used by mcp_server.py


def work(argv):
    """The question process: ENGINE_DIR FILE INDEX. Prints the result as one JSON line."""
    engine, path, k = argv
    _sandbox().low_priority()
    sys.stdin.buffer.read(1)
    sys.setrecursionlimit(5000)
    if engine not in sys.path:
        sys.path.insert(0, engine)
    from quod import program
    shared, qs = program.parse_program(open(path, encoding='utf-8').read(), os.path.basename(path))
    print(json.dumps(program.run_question(qs[int(k)], shared), ensure_ascii=True), flush=True)


if __name__ == '__main__':
    work(sys.argv[1:])
