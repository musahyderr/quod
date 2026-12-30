"""run.py --lint finds what would fail at once when run (unknown names and functions, wrong argument counts) and
says how to fix common slips."""
import os, subprocess, sys, tempfile

ROOT = os.path.join(os.path.dirname(__file__), '..')
fails = 0


def lint(body):
    with tempfile.NamedTemporaryFile('w', suffix='.flk', delete=False, encoding='utf-8') as f:
        f.write('question L\n%s\nend\n' % body)
    p = subprocess.run([sys.executable, '-I', '-B', os.path.join(ROOT, 'run.py'), '--lint', f.name], capture_output=True, text=True)
    os.unlink(f.name)
    return p.returncode, p.stderr


def report(ok, name, got):
    global fails
    print(('ok   ' if ok else 'FAIL ') + name + ('' if ok else ' -> %r' % (got,)))
    fails += not ok


CASES = [  # program body, words the lint output must contain
    ('answer maximum(1, 2)', ["unknown function 'maximum'", 'max']),
    ('answer binomial(5, 2)', ["unknown function 'binomial'", 'C(n, k)']),
    ('answer factorial(5)', ["unknown function 'factorial'", 'fact']),
    ('answer abs(x)', ["unknown name 'x'", 'var x in']),
    ('answer mod(7)', ['mod expects']),
    ('var x in R\nfind m = maximum x^2\nanswer m', ['unknown statement', 'value, solutions, count, set, max, min']),
    ('answer count(1 for n in 1..10 if n % 2 = 0)', ["'%'", 'mod(a, b)']),
    ('answer x^(1/3) where x = 8', ["'where'", 'x := 8']),
    ('answer sum(k for k = 1..10)', ["expected 'in'", 'for k in 1..10']),
]
for body, words in CASES:
    code, err = lint(body)
    report(code != 0 and all(w in err for w in words), body.replace('\n', ' / '), err.strip())

for body in ['answer sum(k^2 for k in 1..20)', 'f(x) := x^2 + 1\nanswer f(3)', 'var x in R\ngiven x^2 = 4\nfind s = set x\nanswer s']:
    code, err = lint(body)
    report(code == 0 and not err.strip(), 'clean: ' + body.replace('\n', ' / '), err.strip())

print('%d failed' % fails)
sys.exit(1 if fails else 0)
