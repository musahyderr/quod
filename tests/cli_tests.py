"""The command line: --help and -h print the usage; no file, or an unknown option, is an error with a message,
not a traceback. (Review of c991dec: `quod --help` tried to open a file named --help.)"""
import os, subprocess, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
failed = 0


def run(*args):
    return subprocess.run([sys.executable, '-I', '-B', os.path.join(ROOT, 'run.py'), *args], capture_output=True, text=True, timeout=60)


def report(ok, what, extra=''):
    global failed
    failed += not ok
    print('ok  ' if ok else 'FAIL', what, '' if ok else extra)


for flag in ('--help', '-h'):
    p = run(flag)
    report(p.returncode == 0 and 'Usage' in p.stdout and 'Traceback' not in p.stderr, flag + ' prints the usage', (p.returncode, p.stdout[-200:], p.stderr[-300:]))
p = run()
report(p.returncode == 2 and 'Usage' in p.stderr and 'Traceback' not in p.stderr, 'no file: usage on stderr, exit 2', (p.returncode, p.stderr[-300:]))
p = run('--bogus', 'x.flk')
report(p.returncode == 2 and '--bogus' in p.stderr and 'Traceback' not in p.stderr, 'unknown option is named, exit 2', (p.returncode, p.stderr[-300:]))
print(failed, 'failed')
sys.exit(int(bool(failed)))
