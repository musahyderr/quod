"""The operating system's side of the process boundary (isolate.py, pool.py): one place for Windows, Linux and macOS.

A question runs in a process with a hard memory limit; closing its Job ends the process and everything it started.
- Windows: a job object (process memory limit, kill on close).
- Linux: the data segment limit (RLIMIT_DATA, which counts the heap and private mappings, set with prlimit as soon as
  the process starts) and a process group that is killed on close.
- macOS: the same process group; the kernel does not enforce a data limit, so the engine's own MemoryError and the
  hard time limit are the only bounds there (said once on the error stream).
Worker processes run at the lowest priority, so a long run leaves the computer usable.
"""
import ctypes
import os
import signal
import sys
import time

WINDOWS = os.name == 'nt'
LINUX = sys.platform.startswith('linux')
_warned = []


class Job:
    """A memory limit for one process, and the means to end it with everything it started."""

    def __init__(self, memory_mb):
        self.memory_mb, self.p, self.h = memory_mb, None, None
        if WINDOWS:
            size = ctypes.c_size_t
            q8, u4 = ctypes.c_longlong, ctypes.c_ulong

            class Limits(ctypes.Structure):  # JOBOBJECT_EXTENDED_LIMIT_INFORMATION
                _fields_ = [('t1', q8), ('t2', q8), ('flags', u4), ('ws1', size), ('ws2', size), ('active', u4), ('affinity', size),
                            ('priority', u4), ('scheduling', u4), ('io', ctypes.c_ulonglong * 6),
                            ('process_memory', size), ('job_memory', size), ('peak1', size), ('peak2', size)]
            self.k = ctypes.WinDLL('kernel32', use_last_error=True)
            self.k.CreateJobObjectW.restype = ctypes.c_void_p
            self.h = self.k.CreateJobObjectW(None, None)
            lim = Limits(flags=0x2000 | 0x100, process_memory=memory_mb * 2 ** 20)  # kill on close, process memory
            if not self.h or not self.k.SetInformationJobObject(ctypes.c_void_p(self.h), 9, ctypes.byref(lim), ctypes.sizeof(lim)):
                raise OSError(ctypes.get_last_error(), 'cannot set the limits of the question process')
        elif not LINUX and not _warned:
            _warned.append(1)
            print('note: this system does not enforce a memory limit on question processes; the time limit still holds',
                  file=sys.stderr)

    def popen_kwargs(self):
        """Arguments for subprocess.Popen. No preexec_fn: it is not safe while other threads run (pool.py starts
        workers from threads), so on Linux the limit is set from outside in add()."""
        return {} if WINDOWS else {'start_new_session': True}

    def add(self, p):
        self.p = p
        if WINDOWS:
            if not self.k.AssignProcessToJobObject(ctypes.c_void_p(self.h), ctypes.c_void_p(int(p._handle))):
                raise OSError(ctypes.get_last_error(), 'cannot limit the question process')
        elif LINUX:
            import resource
            limit = self.memory_mb * 2 ** 20
            try:
                resource.prlimit(p.pid, resource.RLIMIT_DATA, (limit, limit))
            except ProcessLookupError:
                pass  # it has already ended; its result says how

    def close(self):
        if WINDOWS:
            if self.h:
                self.k.CloseHandle(ctypes.c_void_p(self.h))
                self.h = None
        elif self.p is not None:
            try:  # also when the leader has ended: what it started may still run in its group
                os.killpg(self.p.pid, signal.SIGKILL)  # the child leads its own group (start_new_session)
            except (ProcessLookupError, PermissionError):
                pass
            self.p = None


def low_priority():
    """In a question or worker process: no crash dialogs (Windows) and the lowest priority."""
    if WINDOWS:
        k = ctypes.windll.kernel32
        k.SetErrorMode(0x0003)  # no "program stopped working" windows
        k.SetPriorityClass(ctypes.c_void_p(-1), 0x40)  # idle priority
    else:
        try:
            os.setpriority(os.PRIO_PROCESS, 0, 19)  # the lowest; setting it twice is harmless
        except OSError:
            pass


def memory_mb():
    """The memory this process holds for itself, in MB: commit charge (Windows), data segment (Linux), peak (macOS)."""
    if WINDOWS:
        size = ctypes.c_size_t

        class Counters(ctypes.Structure):
            _fields_ = [('cb', ctypes.c_ulong), ('faults', ctypes.c_ulong)] + [(n, size) for n in ('peak_ws', 'ws', 'pp', 'p', 'pn', 'n', 'commit', 'peak')]
        c = Counters()
        c.cb = ctypes.sizeof(c)
        ctypes.WinDLL('kernel32').K32GetProcessMemoryInfo(ctypes.c_void_p(-1), ctypes.byref(c), c.cb)
        return c.commit / 2 ** 20
    if LINUX:
        with open('/proc/self/status') as f:
            for line in f:
                if line.startswith('VmData:'):
                    return int(line.split()[1]) / 1024
    import resource
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 2 ** 20  # bytes on macOS


def busy():
    """How busy the whole computer is, from 0 to 1, measured over half a second."""
    if WINDOWS:
        def times():
            t = [ctypes.c_ulonglong() for _ in range(3)]
            ctypes.windll.kernel32.GetSystemTimes(*map(ctypes.byref, t))
            return [x.value for x in t]
        a = times()
        time.sleep(0.5)
        idle, kernel, user = (y - x for x, y in zip(a, times()))
        return 1 - idle / max(1, kernel + user)  # the kernel time contains the idle time
    if LINUX:
        def times():
            with open('/proc/stat') as f:
                v = [int(x) for x in f.readline().split()[1:]]
            return v[3] + v[4], sum(v)  # idle and iowait, all
        a = times()
        time.sleep(0.5)
        b = times()
        return 1 - (b[0] - a[0]) / max(1, b[1] - a[1])
    time.sleep(0.5)
    return min(1.0, os.getloadavg()[0] / (os.cpu_count() or 1))
