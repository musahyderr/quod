"""Save long searches to disk and continue them: `run.py --checkpoint` writes, `run.py --resume` continues.

One file per question beside the program, FILE.quod.<question>.ckpt, written atomically. It is refused (and the
question computed afresh) unless it was written for the same program text, question and engine, and its content
matches its own checksum. A search is known by everything that decides its course, so a different search never
takes it up. The file holds what is left to examine and what was found; it is local state, trusted as far as the
engine's own files are (the checksum is against damage, not against someone who can edit your disk). It is
removed when the question ends other than by the time limit.
"""
import glob
import hashlib
import json
import os
import sys
import time
from fractions import Fraction
from .interval import I

def _interval(text):
    """QUOD_CKPT_INTERVAL: seconds between saves, 0.1 to 3600; 2 if unset or not a number (tests use a short one)."""
    try:
        return min(3600.0, max(0.1, float(text)))
    except (TypeError, ValueError):
        return 2.0


def _setting(name):
    return os.environ.get('QUOD_' + name, os.environ.get('FLK_' + name))


INTERVAL = _interval(_setting('CKPT_INTERVAL'))   # seconds between saves
store = None     # of the question that is running


HERE = os.path.dirname(os.path.abspath(__file__))


def engine_files():
    """Every engine source, nested folders included, as paths relative to quod/ (review of c991dec: a change in
    quod/exactcore/ did not invalidate saved searches)."""
    found = (p for suffix in ('*.py', '*.quod', '*.flk')
             for p in glob.glob(os.path.join(HERE, '**', suffix), recursive=True))
    return sorted(os.path.relpath(p, HERE) for p in found if '__pycache__' not in p)


def _read(path):
    with open(path, 'rb') as f:
        return f.read()


def engine_version():
    h = hashlib.sha256(sys.version.encode())
    from importlib import metadata
    for package in ('python-flint', 'sympy', 'mpmath'):
        try:
            v = metadata.version(package)
        except metadata.PackageNotFoundError:
            v = 'absent'
        h.update((package + '=' + v).encode() + b'\0')
    for name in engine_files():
        h.update(name.replace(os.sep, '/').encode() + b'\0' + _read(os.path.join(HERE, name)))
    return h.hexdigest()


def digest(text):
    return hashlib.sha256(text.encode('utf-8', 'replace')).hexdigest()


def patiently(f, *args):
    """Windows refuses while a scanner or indexer holds the file: try again for half a second."""
    for wait in (0.02, 0.05, 0.1, 0.3):
        try:
            return f(*args)
        except PermissionError:
            time.sleep(wait)
    return f(*args)


class Store:
    def __init__(self, program, qid, resume):
        with open(program, encoding='utf-8') as f:
            self.key = digest(json.dumps([engine_version(), qid, f.read()]))
        self.path = '%s.%s.ckpt' % (program, digest(qid)[:12])
        self.searches, self.used, self.last = {}, False, time.time()
        if resume and os.path.exists(self.path):
            try:
                with open(self.path, encoding='utf-8') as f:
                    d = json.load(f)
                if d['key'] != self.key:
                    raise ValueError('it is for another question or engine version')
                if d['sum'] != digest(json.dumps(d['searches'], sort_keys=True)):
                    raise ValueError('it is damaged')
                self.searches = d['searches']
            except (OSError, ValueError, KeyError, TypeError) as e:
                print('checkpoint refused, starting afresh: %s' % e, file=sys.stderr, flush=True)

    def load(self, name):
        state = self.searches.get(name)
        if state is not None:
            self.used = True
        return state

    def due(self):
        return time.time() - self.last >= INTERVAL

    def save(self, name, state):
        self.searches[name] = state
        self.write()

    def write(self):
        data = {'key': self.key, 'sum': digest(json.dumps(self.searches, sort_keys=True)), 'searches': self.searches}
        tmp = self.path + '.tmp'
        try:
            with open(tmp, 'w', encoding='utf-8') as f:
                json.dump(data, f)
            patiently(os.replace, tmp, self.path)
        except OSError as e:
            print('checkpoint not written: %s' % e, file=sys.stderr, flush=True)
        self.last = time.time()

    def remove(self):
        for p in (self.path, self.path + '.tmp'):
            try:
                patiently(os.remove, p)
            except OSError:
                pass


def begin(qid):
    """Called for each question; QUOD_CHECKPOINT names the program file, QUOD_RESUME asks to continue."""
    global store
    program = _setting('CHECKPOINT')
    store = Store(program, qid, bool(_setting('RESUME'))) if program else None


def end(res):
    global store
    if store is not None:
        if store.used:
            res['resumed'] = True
        if 'time limit' not in str(res.get('detail', '')):
            store.remove()
        store = None


def name(*parts):
    return digest(repr(parts))


def pack(env):
    """An environment of enclosures and exact numbers, as JSON."""
    if env is None:
        return None
    return {k: ['I', v.lo, v.hi] if isinstance(v, I) else ['Q', str(v)] for k, v in env.items()}


def unpack(d):
    if d is None:
        return None
    return {k: I(v[1], v[2]) if v[0] == 'I' else Fraction(v[1]) for k, v in d.items()}


def boxes(data):
    return [tuple(tuple(c) for c in box) for box in data]
