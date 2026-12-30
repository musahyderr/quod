"""`hint` lines and the numeric proposer (quod/certify.py): untrusted candidates, certified or ignored.

  python -I -B tests/hint_tests.py
"""
import os
import sys
import types

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.setrecursionlimit(5000)
from quod import certify, program, solve  # noqa: E402

FAILED = []


def run(body):
    shared, qs = program.parse_program('question 1\n' + body + 'end\n', 't.flk')
    r = program.run_question(qs[0], shared)
    return r, (r['status'], r.get('option'), r.get('answer'), r.get('level'))


def expect(name, cond, got=None):
    print('%s %s' % ('PASS' if cond else 'FAIL', name), '' if cond else got)
    if not cond:
        FAILED.append(name)


# roots (1, 2) and (2, 1)
PAIR = """var x, y in [-10, 10]
given x^2 + y^2 = 5
given x*y = 2
given x > 0
find n = count x
answer n
"""
# more equations than unknowns: a root is certified only as an exact point
OVER = """var x, y in [-10, 10]
given x^2 + y^2 = 5
given x*y = 2
given x + y = 3
find n = count x
answer n
"""
CLOSE = """var x, y in [-10, 10]
given (x - 1)*(x - 1 - 1/10^7) = 0
given y = x^2
find n = count x
answer n
"""
DOUBLE = """var x, y in [-10, 10]
given (x - 1)^2 = 0
given y = x^2
find n = count x
answer n
"""

base = run(PAIR)[1]
r, v = run(PAIR + 'hint x = 1, y = 2\nhint x = 2, y = 1\n')
expect('true hints: both roots certified', r.get('certified') == 2 and v == base, r)
for name, hint in [('fake hint', 'hint x = 7, y = -3'), ('one equation only', 'hint x = 0.5, y = 4'),
                   ('outside the domain', 'hint x = 100, y = 1/50'), ('a given excludes it', 'hint x = -1, y = -2'),
                   ('not numbers', 'hint x = integral(t, t, 0, 10^9), y = 2'), ('unknown name', 'hint z = 1'),
                   ('garbage', 'hint ((('), ('huge power', 'hint x = 9^9^9, y = 1'), ('division by zero', 'hint x = 1/0, y = 1')]:
    r, v = run(PAIR + hint + '\n')
    expect('%s: same verdict' % name, v == base, (v, r))
r, v = run(PAIR + 'hint x = -1, y = -2\n')
expect('a given excludes it: not certified', not r.get('certified'), r)
r, v = run(PAIR + 'hint x = 1.001, y = 1.999\n')
expect('near, not at, a root: only the true root is certified', v == base and r.get('certified') == 1, r)

r, v = run(OVER + 'hint x = 1, y = 2\n')
expect('overdetermined, exact point: certified', r.get('certified') == 1 and v == run(OVER)[1], r)
r, v = run(OVER + 'hint x = 1.000000001, y = 2\n')
expect('overdetermined, near point: snapped to the exact one', v == run(OVER)[1], r)

base = run(CLOSE)[1]
for hint in ('hint x = 1, y = 1', 'hint x = 1.00000005, y = 1.0000001', 'hint x = 1 + 1/10^7, y = (1 + 1/10^7)^2'):
    r, v = run(CLOSE + hint + '\n')
    expect('two close roots, %s: same verdict' % hint, v == base, (base, v, r))
r, v = run(DOUBLE + 'hint x = 1, y = 1\n')
expect('double root: nothing certified', not r.get('certified') and v == run(DOUBLE)[1], r)

# no hint: the numeric proposer finds the roots by itself, and a long search then skips them
certify.PROPOSE_AT, keep = 1, certify.PROPOSE_AT
r, v = run(PAIR)
certify.PROPOSE_AT = keep
expect('numeric proposer certifies both roots', r.get('certified') == 2 and v == run(PAIR)[1], r)

# a proposer that lies: every proposal is still checked
certify.PROPOSE_AT, keep = 1, certify.PROPOSE_AT
real = certify.Certificates.numeric
certify.Certificates.numeric = lambda self: [dict(x=3.0, y=3.0), dict(x=float('nan'), y=1.0), dict(x=float('inf'), y=0.0)]
r, v = run(PAIR)
certify.Certificates.numeric, certify.PROPOSE_AT = real, keep
expect('lying proposer: nothing certified, same verdict', not r.get('certified') and v == run(PAIR)[1], r)

# a region is skipped only for a root that was certified and handed to the search: plant bugs in certify.py
MUTANTS = {
    'near is good enough': ('if all(self.s.mk(\'exact\').ev(g, dict(env)) is True for g in self.s.givens):', 'if True:'),
    'uniqueness not asked': ('if K is None or not unique or', 'if K is None or'),
    'region skipped, root not handed over': ("return [(leaf, 'edge') for _, _, leaf in self.found]", 'return []'),
    'the rest of the domain skipped': ('return any(all(X.lo <= x.lo and x.hi <= X.hi for X, x in zip(unique, xs)) for unique, _, _ in self.found)', 'return bool(self.found)'),
    'other givens not asked': ('return all(ev.ev(g, dict(env)) is True for g in s.givens if g not in equations) and', 'return'),
}
CASES = [OVER + 'hint x = 1, y = 2\n', OVER + 'hint x = 1.2, y = 1.9\n', PAIR + 'hint x = 2, y = 1\n', PAIR + 'hint x = -1, y = -2\n',
         DOUBLE + 'hint x = 1, y = 1\n', CLOSE + 'hint x = 1, y = 1\n',
         """var x, y in [-10, 10]\ngiven x^2 = 4\ngiven y = x\nfind n = count x\nanswer n\nhint x = 2, y = 2\n""",
         """var x, y in [-10, 10]\ngiven x^2 = 4\ngiven y = x\ngiven x > 0\nfind n = count x\nanswer n\nhint x = -2, y = -2\n"""]


def signature(body):
    r, v = run(body)
    return v, r.get('certified', 0)


source = open(certify.__file__, encoding='utf-8').read()
clean = [signature(c) for c in CASES]
for name, (old, new) in MUTANTS.items():
    assert source.count(old) == 1, name
    bad = types.ModuleType('quod.certify')
    bad.__package__, bad.__file__ = 'quod', certify.__file__
    exec(compile(source.replace(old, new), certify.__file__, 'exec'), bad.__dict__)
    solve.certify = bad
    caught = [signature(c) for c in CASES] != clean
    solve.certify = certify
    expect('mutant killed: %s' % name, caught)

print('%d failed' % len(FAILED))
sys.exit(1 if FAILED else 0)
