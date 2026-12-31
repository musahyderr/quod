"""One MCP call per process, with a fresh engine and a one-shot K1 spare."""
import json
import os
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)
sys.setrecursionlimit(5000)


def prepare():
    from quod import k1runner
    k1runner.prepare()
    from quod import k1finite, k1roots, k1scalar, k1values, program  # noqa: F401
    program.stdlib()  # Parse only the bundled library, never a client's input.
    return k1runner.discard


def main():
    import run
    from quod import isolate, pool
    run.idle()
    start, spare = pool.Worker, []
    try:
        spare.append(start(ROOT, os.path.abspath(__file__), isolate.MEMORY_MB))
    except Exception as e:  # without a spare, run.py starts its worker itself
        print('quod-mcp: no spare worker: %r' % e, file=sys.stderr, flush=True)

    def worker_for(*args):
        return spare.pop() if spare and args == (ROOT, None, isolate.MEMORY_MB) else start(*args)

    pool.Worker = worker_for
    try:
        from quod import explain, program  # noqa: F401
        program.stdlib()  # The CLI lints in its own process before dispatching.
        line = sys.stdin.readline()
        return run.main(json.loads(line)) if line else 0
    finally:
        if spare:
            spare.pop().end()


if __name__ == '__main__':
    if len(sys.argv) == 2:
        from quod import pool
        pool.serve(sys.argv[1], prepare=prepare)
    else:
        # The one-call CLI has already closed its worker and temporary files.
        # Flush its protocol explicitly instead of finalizing the whole engine.
        code = main()
        sys.stdout.flush()
        sys.stderr.flush()
        os._exit(code)
