"""One run.py call, started before it is asked for (mcp_server.py keeps a few such processes waiting).

It imports the engine and starts run.py's question worker, then waits for one line: the arguments of run.py as JSON.
It serves that one call and ends, so nothing is carried over from one call to the next. The worker first answers a
dummy question; like between the questions of any file (quod/pool.py), the next one gets a fresh copy of the engine.
"""
import json
import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)
sys.setrecursionlimit(5000)


def main():
    import run
    import tools.explain  # noqa: F401  (run.py imports it late; do it now)
    from quod import isolate, pool, program
    run.idle()
    start, spare = pool.Worker, []
    try:
        worker = start(ROOT, None, isolate.MEMORY_MB)
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, 'warm.flk')
            text = 'question w\nanswer sum(1/k for k in 1..3)\nend\n'
            with open(path, 'w', encoding='utf-8') as f:
                f.write(text)
            q = program.parse_program(text)[1][0]
            _, alive = worker.ask((path, 0, q, isolate.hard_limit(q)))
        if alive:
            spare.append(worker)
        else:
            worker.end()
    except Exception as e:  # without a spare, run.py starts its worker itself
        print('quod-mcp: no spare worker: %r' % e, file=sys.stderr, flush=True)

    def worker_for(*args):
        return spare.pop() if spare and args == (ROOT, None, isolate.MEMORY_MB) else start(*args)
    pool.Worker = worker_for
    line = sys.stdin.readline()
    return run.main(json.loads(line)) if line else 0


if __name__ == '__main__':
    sys.exit(main())
