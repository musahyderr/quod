"""Test worker for quod/pool.py: the real one, except that two questions really crash or fill the memory, and one
damages the engine it runs in."""
import ctypes
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from quod import pool


def before(program, q):
    if q.qid == 'crash':
        ctypes.string_at(8)  # access violation: the process dies, no Python exception
    if q.qid == 'memory':
        hog = []
        while True:
            hog.append(bytearray(16 * 2 ** 20))
    if q.qid == 'poison':
        program.run_readings = None  # the engine in this process is damaged from here on


pool.serve(sys.argv[1], before)
