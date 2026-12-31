"""Run questions in worker processes that are kept, one or two at a time.

Starting Python and compiling the engine costs more than most questions. A worker therefore stays, but every
question gets a fresh copy of the engine (all its modules are executed again from compiled code), so nothing is
carried over from one question to the next. The boundaries are those of isolate.py: a hard time limit from outside
and a memory limit (sandbox.py: Windows, Linux, macOS) for each worker. A question that breaks one of them ends its worker; the
next question gets a new one.

A second worker is used only on request, and only while the whole computer is under CPU_LIMIT. An answer that ran
beside another one is computed again alone if a time limit had a say in it.
"""
import collections
import gc
import json
import os
import queue
import subprocess
import sys
import threading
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
CPU_LIMIT = 0.70   # the second worker rests while the computer is busier than this
CPU_EVERY = 3.0    # seconds between two looks at the CPU
RECYCLE_MB = 300   # a worker that has grown to this size is replaced

# row: the result as run.py prints it; used: the engine functions that ran; late: a time limit had a say in it
Done = collections.namedtuple('Done', 'row used pid late')


def only(text, k):
    """The text with the insides of all questions but number k blanked: the same line numbers, much less to parse."""
    out, n, inside = [], -1, False
    for raw in text.splitlines():
        line = raw.split('#', 1)[0].strip()
        head, end = line.startswith('question'), line == 'end'
        n, inside = n + head, (inside or head)
        out.append(raw if head or end or not inside or n == k else '')
        inside = inside and not end
    return '\n'.join(out)


# ------------------------------------------------------------------ the worker's side
class Engine:
    """Compiled code of the engine; fresh() executes it anew."""

    def __init__(self, engine):
        self.dir = os.path.join(engine, 'quod')
        self.code = {}
        for folder, _, names in os.walk(self.dir):
            for name in names:
                if name.endswith('.py'):
                    path = os.path.join(folder, name)
                    parts = os.path.relpath(path, engine)[:-3].split(os.sep)
                    if parts[-1] == '__init__':
                        parts.pop()
                    self.code['.'.join(parts)] = (compile(open(path, encoding='utf-8').read(), path, 'exec'), path)
        sys.meta_path.insert(0, self)

    def find_spec(self, name, path=None, target=None):
        if name not in self.code:
            return None
        from importlib.util import spec_from_file_location
        return spec_from_file_location(name, self.code[name][1], loader=self,
                                       submodule_search_locations=[os.path.dirname(self.code[name][1])] if self.code[name][1].endswith('__init__.py') else None)

    def create_module(self, spec):
        return None

    def exec_module(self, module):
        exec(self.code[module.__name__][0], module.__dict__)

    def fresh(self):
        for name in [n for n in sys.modules if n == 'quod' or n.startswith('quod.')]:
            del sys.modules[name]
        gc.collect()
        from quod import program
        return program


def grown_mb():
    """Memory this process holds, in MB."""
    return _sandbox().memory_mb()


def serve(engine, before=None, runner=None, lazy=False, prepare=None):  # lazy remains accepted for compatibility
    """The worker: reads [file, index] lines, answers with one JSON line each."""
    _sandbox().low_priority()  # no crash dialogs, lowest priority
    lines = sys.stdin
    lines.readline()  # it cannot run before it is inside the job
    sys.setrecursionlimit(5000)
    if prepare:
        # MCP can load its own CLI while this process prepares its first question.
        print(json.dumps({'starting': 1}), flush=True)
    source, used = (None if prepare else Engine(engine)), set()
    gc.freeze()  # what is here stays for good: the collection between questions need not look at it again
    # no full collection inside a question: a question that builds millions of tuples spent 3/4 of its time walking them
    # again and again. Young garbage is collected as before, the rest by fresh() before the next question.
    gc.set_threshold(700, 10, 1 << 30)
    mon = sys.monitoring
    mon.use_tool_id(mon.PROFILER_ID, 'quod')

    def entered(code, offset):  # called once per function and question
        if code.co_filename.startswith(source.dir):
            used.add(os.path.relpath(code.co_filename, source.dir).replace(os.sep, '/') + ':' + code.co_qualname.split('.<locals>')[0])
        return mon.DISABLE
    mon.register_callback(mon.PROFILER_ID, mon.events.PY_START, entered)
    first = None
    if prepare:
        # Only tests/check.py needs the engine coverage trace.
        cleanup = prepare()
        from quod import program as first
    else:
        mon.set_events(mon.PROFILER_ID, mon.events.PY_START)
        print(json.dumps({'ready': 1}), flush=True)
    for line in lines:
        path, index = json.loads(line)
        used.clear()
        mon.restart_events()  # before the engine is loaded: some of its functions run then
        if first is None and source is None:
            source = Engine(engine)
        program, first = first or source.fresh(), None
        late = []
        real = sys.modules['quod.evaluate'].Inconclusive

        def noted(self, *a, real=real, late=late):
            if a and 'time limit' in str(a[0]):
                late.append(1)  # a clock decided something
            super(real, self).__init__(*a)
        real.__init__ = noted
        shared, qs = program.parse_program(only(open(path, encoding='utf-8').read(), index), os.path.basename(path))
        if before:
            before(program, qs[index])
        row = (runner or program.run_question)(qs[index], shared)
        if prepare:
            cleanup()
            prepare = None
        if 'engine fault: MemoryError' in row.get('detail', ''):
            raise MemoryError
        size = grown_mb()
        print(json.dumps({'row': row, 'used': sorted(used), 'late': bool(late), 'retire': size > RECYCLE_MB}, ensure_ascii=True), flush=True)


# ------------------------------------------------------------------ the caller's side
class Worker:
    def __init__(self, engine, script, memory_mb):
        self.memory_mb, self.job = memory_mb, _sandbox().Job(memory_mb)
        self.p = subprocess.Popen([sys.executable, '-I', '-B', script or os.path.abspath(__file__), os.path.abspath(engine)],
                                  stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding='utf-8', errors='replace',
                                  **self.job.popen_kwargs())
        self.out, self.err = queue.Queue(), []
        self.job.add(self.p)
        self.readers = [threading.Thread(target=self.read, daemon=True), threading.Thread(target=lambda: self.err.extend(self.p.stderr), daemon=True)]
        for t in self.readers:
            t.start()
        self.send('go')
        if self.receive(60) is None:
            why = self.end()
            raise RuntimeError('the worker does not start: ' + why)

    def read(self):
        for line in self.p.stdout:
            self.out.put(line)
        self.out.put(None)

    def send(self, line):
        try:
            self.p.stdin.write(line + '\n')
            self.p.stdin.flush()
        except OSError:
            pass  # it has died; receive() finds out

    def receive(self, seconds):
        """A line as an object, None if the process has ended; raises queue.Empty after the time."""
        line = self.out.get(timeout=seconds)
        return None if line is None else json.loads(line)

    def end(self):
        self.job.close()
        self.p.wait()
        for t in self.readers:
            t.join()
        for f in (self.p.stdin, self.p.stdout, self.p.stderr):
            try:
                f.close()
            except OSError:
                pass
        return (self.err[-1].strip() if self.err else 'no message')

    def ask(self, task):
        """(Done, whether this worker can go on)"""
        path, k, q, hard = task
        t0 = time.time()

        def lost(status, detail):
            row = {'q': q.qid, 'defects': q.defects, 'status': status, 'option': None, 'answer': None, 'level': None,
                   'time': round(time.time() - t0, 2), 'detail': detail}
            return Done(row, set(), self.p.pid, True), False
        self.send(json.dumps([os.path.abspath(path), k]))
        try:
            r = self.receive(hard)
        except queue.Empty:
            self.end()
            return lost('TIMEOUT', 'stopped from outside after %g s: the engine did not stop by itself' % hard)
        if r is None:
            why = self.end()
            if why.startswith('MemoryError') or self.job.over:  # over: the macOS watchdog ended it
                return lost('OUT_OF_MEMORY', 'needed more than %d MB' % self.memory_mb)
            return lost('CRASHED', 'process died with exit code 0x%X: %s' % (self.p.returncode & 0xFFFFFFFF, why[:200]))
        return Done(r['row'], set(r['used']), self.p.pid, r['late']), not r['retire']


def busy():
    """How busy the whole computer is, from 0 to 1, measured over half a second."""
    return _sandbox().busy()


def run(tasks, jobs=1, engine=ROOT, script=None, memory_mb=1024, first=()):
    """Yield one Done per task (file, index, question, hard limit), in order. first: numbers of tasks to start with."""
    tasks = list(tasks)
    order = [k for k in first if k < len(tasks)] if jobs > 1 else []
    results, ready = {}, threading.Condition()
    todo, stop = collections.deque(order + [k for k in range(len(tasks)) if k not in set(order)]), []

    def loop(number):
        worker, looked = None, -CPU_EVERY
        try:
            while not stop:
                if number and time.monotonic() - looked >= CPU_EVERY:
                    if not todo:
                        return
                    if busy() > CPU_LIMIT:
                        time.sleep(1.0)
                        continue
                    looked = time.monotonic()
                with ready:
                    if not todo:
                        return
                    k = todo.popleft()
                if worker is None:
                    worker = Worker(engine, script, memory_mb)
                d, alive = worker.ask(tasks[k])
                if not alive:
                    worker.end()
                    worker = None
                with ready:
                    results[k] = d
                    ready.notify_all()
        except BaseException as e:
            with ready:
                stop.append(e)
                ready.notify_all()
        finally:
            if worker is not None:
                worker.end()
    threads = [threading.Thread(target=loop, args=(n,), daemon=True) for n in range(jobs)]
    for t in threads:
        t.start()
    try:
        for k in range(len(tasks)):
            with ready:
                ready.wait_for(lambda: k in results or stop)
                if stop and k not in results:
                    raise stop[0]
                d = results[k]
            if jobs > 1 and d.late:  # an answer that no clock touched would be the same alone
                for t in threads:
                    t.join()  # nothing else runs now
                (d,) = run([tasks[k]], 1, engine, script, memory_mb)
            yield d
    finally:
        stop.append(None)
        for t in threads:
            t.join()


if __name__ == '__main__':
    serve(sys.argv[1])
