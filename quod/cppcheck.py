"""Optional second check of exact-core certificates by the independent C++/GMP checker (vendored checker_cpp/check.cpp).

Runs only after the Python checker has accepted a certificate, and only when QUOD_CPPCHECK=1 (default off: on Windows
the overhead is one WSL start of about 2.5 s for every question that calls the exact core).  The checker is built once,
with g++ and GMP (libgmp-dev): on Windows inside WSL (Ubuntu-24.04), on Linux and macOS natively. It goes into
.cache/cppcheck/, named by the SHA-256 of its source, and is kept running as one process per worker that replays one
certificate per line.

second(cert) returns None when the answer may stand, or the reason for a refusal:
- ACCEPT: stands.  REJECT, INCONCLUSIVE, a crash or no reply: refused (the Python checker said yes, so it is a disagreement).
- UNSUPPORTED (a kind other than squarefree, real_count, unit_circle, real_isolation, real_enclosure): the Python verdict
  stands, with the note "C++: unsupported kind".
- No WSL, no distro, no g++ or a failed build: the Python verdict stands, with a note that the check was skipped.
- QUOD_CPPCHECK=required: as 1, but UNSUPPORTED or skipped refuses the answer instead.
Notes are collected in NOTES (cleared per question by program.run_single).
"""
import hashlib
import os
import queue
import shutil
import subprocess
import threading

from .exactcore.certfmt import dumps

WSL, DISTRO = 'wsl.exe', 'Ubuntu-24.04'
COMPILER = 'g++'  # Linux and macOS: built with the system's own compiler
DEFAULT = '0'
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SOURCE = os.path.join(ROOT, 'quod', 'exactcore', 'checker_cpp', 'check.cpp')
START_WAIT, CHECK_WAIT = 120, 70
NOTES = []
_state = {}

# Build the binary once (atomically), say READY, then replay one certificate per input line.
SCRIPT = r'''src="$1"; bin="$2"; mkdir -p "$(dirname "$bin")" || exit 3
if [ ! -x "$bin" ]; then
  g++ -std=c++17 -O2 -o "$bin.$$" "$src" -lgmpxx -lgmp 2>/dev/null && mv -f "$bin.$$" "$bin" || { echo NOBUILD; exit 3; }
fi
echo READY
while IFS= read -r l; do
  o=$(printf '%s' "$l" | (ulimit -s 8192; timeout 60 "$bin") 2>/dev/null | head -1 | head -c 300)
  printf '%s\n' "${o:-CRASH no output}"
done'''


def _mode():
    old = os.environ.get('FLK_CPPCHECK', DEFAULT)
    # An explicit replay requirement must survive a prefix migration.
    return old if old == 'required' else os.environ.get('QUOD_CPPCHECK', old)


def enabled():
    return _mode() in ('1', 'required')


def required():
    """QUOD_CPPCHECK=required: a skipped or unsupported replay refuses the answer instead of passing it on."""
    return _mode() == 'required'


def wsl_path(p):
    drive, rest = os.path.splitdrive(os.path.abspath(p))
    return '/mnt/' + drive[0].lower() + rest.replace('\\', '/')


def reset():
    p = _state.pop('proc', None)
    _state.clear()
    if p is not None:
        try:
            p.kill()
        except OSError:
            pass


def _skip(why):
    _state['absent'] = why
    return None


def _start():
    if 'absent' in _state:
        return None
    if 'proc' in _state:
        return _state['proc']
    sha = hashlib.sha256(open(SOURCE, 'rb').read()).hexdigest()[:16]
    binary = os.path.join(ROOT, '.cache', 'cppcheck', 'check-' + sha)
    if os.name == 'nt':  # Windows: build and run inside WSL
        if not shutil.which(WSL):
            return _skip('no %s' % WSL)
        cmd = [WSL, '-d', DISTRO, '--exec', 'bash', '-c', SCRIPT, 'flk-cppcheck', wsl_path(SOURCE), wsl_path(binary)]
    else:  # Linux and macOS: the system's own bash, g++ and GMP
        if not (shutil.which('bash') and shutil.which(COMPILER)):
            return _skip('no bash and %s' % COMPILER)
        cmd = ['bash', '-c', SCRIPT, 'flk-cppcheck', os.path.abspath(SOURCE), os.path.abspath(binary)]
    try:
        p = subprocess.Popen(cmd,
                             stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True,
                             encoding='utf-8', errors='replace', bufsize=1)
    except OSError as e:
        return _skip('cannot start the C++ checker: %s' % e)
    lines = queue.Queue()
    threading.Thread(target=lambda: [lines.put(l) for l in p.stdout] + [lines.put(None)], daemon=True).start()
    _state.update(proc=p, lines=lines)
    first = _read(START_WAIT)
    if first != 'READY':
        reset()
        return _skip('g++ and libgmp not ready (%s)' % (first or 'no reply'))
    return p


def _read(wait):
    try:
        l = _state['lines'].get(timeout=wait)
    except queue.Empty:
        return None
    return None if l is None else l.strip()


def available():
    return _start() is not None


def _one(cert):
    p = _start()
    if p is None:
        return 'SKIPPED'
    try:
        p.stdin.write(dumps(cert).replace('\n', ' ') + '\n')
        p.stdin.flush()
    except OSError:
        reset()
        return 'CRASH the checker process ended'
    got = _read(CHECK_WAIT)
    if got is None:
        reset()
        return 'INCONCLUSIVE no reply within %d s' % CHECK_WAIT
    return got


def second(cert):
    """None if the certificate may stand, else the reason to refuse.  A bundle is replayed part by part."""
    parts = cert['parts'] if isinstance(cert, dict) and cert.get('kind') == 'bundle' else [cert]
    for c in parts:
        v = _one(c)
        word = v.split()[0] if v else 'CRASH'
        if word == 'ACCEPT':
            NOTES.append('C++: ACCEPT')
        elif word == 'UNSUPPORTED':
            if required():
                return 'C++ checker required, but it does not support this kind'
            NOTES.append('C++: unsupported kind')
        elif word == 'SKIPPED':
            if required():
                return 'C++ checker required, but it could not run (%s)' % _state.get('absent')
            NOTES.append('C++: skipped (%s)' % _state.get('absent'))
            return None
        else:
            return 'C++ checker: %s (the Python checker accepted it)' % v
    return None
