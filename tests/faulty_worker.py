"""Test worker: the real worker, except that two questions really crash or really fill the memory."""
import ctypes
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from quod import isolate, program

real = program.run_question


def faulty(q, shared=None):
    if q.qid == 'crash':
        ctypes.string_at(8)  # access violation: the process dies, no Python exception
    if q.qid == 'memory':
        hog = []
        while True:
            hog.append(bytearray(16 * 2 ** 20))
    return real(q, shared)


program.run_question = faulty
isolate.work(sys.argv[1:])
