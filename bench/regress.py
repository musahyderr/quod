"""Run earlier translations on the current engine and compare with the resolved keys. Writes nothing.

Usage: python -I -B bench/regress.py [ENGINE_DIR] FILE.flk [FILE.flk ...]
ENGINE_DIR (a folder that contains quod/) lets an older copy of the engine be run on the same files.
"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def mark(r, key):
    """4 right, -1 wrong, 0 unanswered or no key to judge by (B02: a missing key is not a wrong answer)"""
    if r['status'] != 'ANSWERED' or key is None:
        return 0
    return 4 if str(r['answer']) == str(key) else -1


def main(argv):
    engine = argv.pop(0) if os.path.isdir(argv[0]) else ROOT
    sys.path[:0] = [ROOT, os.path.join(ROOT, 'bench')]
    from score import idle, load_keys
    from quod.isolate import run_file
    idle()
    print('engine', os.path.abspath(engine), flush=True)
    keys = load_keys()
    for path in argv:
        paper = '_'.join(os.path.basename(path).split('.')[0].split('_')[:4])
        n = {4: 0, -1: 0, 0: 0}
        bad = []
        for r in run_file(path, engine=engine):
            key = keys.get((paper, r['q']))
            m = mark(r, key)
            n[m] += 1
            if m != 4:
                bad.append('Q%s %s %s key %s (%.1f s)' % (r['q'], r['status'], r['answer'], key, r['time']))
        print('%-38s right %d wrong %d unanswered %d  %s' % (os.path.basename(path), n[4], n[-1], n[0], '; '.join(bad)), flush=True)


if __name__ == '__main__':
    main(sys.argv[1:])
