"""Integer blocks (quod/solve.py Solver.int_blocks): a block of whole numbers is ruled out at once only when an
enclosure shows a condition false on every real number in it. Expected answers are worked by hand.

  python -I -B tests/intblock_tests.py
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.setrecursionlimit(5000)
from quod import program, solve  # noqa: E402

FAILED = []
CALLS = []  # what int_blocks returned, per call: None (not used) or the number of candidates left
real = solve.Solver.int_blocks


def spy(self):
    r = real(self)
    CALLS.append(None if r is None else len(r))
    return r


def run(body, blocks=True):
    solve.Solver.int_blocks = spy if blocks else (lambda self: None)
    CALLS.clear()
    try:
        shared, qs = program.parse_program('question 1\n' + body + 'end\n', 't.flk')
        r = program.run_question(qs[0], shared)
    finally:
        solve.Solver.int_blocks = real
    return r, (r['status'], r.get('option'), r.get('answer'), r.get('level'))


def expect(name, cond, got=None):
    print('%s %s' % ('PASS' if cond else 'FAIL', name), '' if cond else got)
    if not cond:
        FAILED.append(name)


# b^(1/3) - c^(1/3) = 5^(1/3) - 2^(1/3): only b = 5, c = 2 (k^3*5, k^3*2 give k times the right side). Equality of
# irrational numbers is undecidable by enclosures, so the single remaining candidate is accepted as TESTED.
CUBE = """var b, c in 1..300
given b^(1/3) - c^(1/3) = 5^(1/3) - 2^(1/3)
find v = value b + c
answer v
"""
r, v = run(CUBE)
expect('cube roots: b + c = 7', v[0] == 'ANSWERED' and v[2] == '7', r)
expect('cube roots: blocks used, few candidates left', CALLS and CALLS[0] is not None and CALLS[0] < 1000, CALLS)  # of 90000: about one per column along the curve
r0, v0 = run(CUBE, blocks=False)
expect('cube roots: same result as counting one by one', v == v0, (v, v0))

# (-1)^n has no real value between whole numbers: a block must never be ruled out through it.
# (-1)^n sqrt(n) > 12 with n < 147: n even and n > 144, so n = 146.
SIGN = """var n in 2..200
given (-1)^n * sqrt(n) > 12
given n < 147
find v = value n
answer v
"""
r, v = run(SIGN)
expect('(-1)^n trap: n = 146', v[0] == 'ANSWERED' and v[2] == '146', r)
expect('(-1)^n trap: blocks not used', CALLS and all(c is None for c in CALLS), CALLS)

# fact (factorial) is defined for whole numbers only: 9! = 362880 < 10^6 sqrt(2) < 3628800 = 10!
FACT = """var n in 2..200
given fact(n) > 10^6 * sqrt(2)
given n < 11
find v = value n
answer v
"""
r, v = run(FACT)
expect('factorial trap: n = 10', v[0] == 'ANSWERED' and v[2] == '10', r)
expect('factorial trap: blocks not used', CALLS and all(c is None for c in CALLS), CALLS)

# exactly decidable: counting stays exact (391 = 17 * 23)
EXACT = """var a, b in 1..300
given a*b = 391
given 1 < a
given a < b
find v = value a + b
answer v
"""
r, v = run(EXACT)
expect('exact problem: a + b = 40, EXHAUSTIVE', v == ('ANSWERED', None, '40', 'EXHAUSTIVE'), r)
expect('exact problem: blocks not used', CALLS and all(c is None for c in CALLS), CALLS)

# sin(n) > 0.9999 hardly rules out a block: the search gives up within its budget and counting decides
WAVE = """var n in 2..3000
given sin(n) > 0.9999
find k = count n
answer k
"""
r, v = run(WAVE)
expect('no gain: blocks given up', CALLS and all(c is None for c in CALLS), CALLS)
r0, v0 = run(WAVE, blocks=False)
expect('no gain: same result as counting one by one', v == v0, (v, v0))

# bounds beyond 2^53 are not exact as floats (10^17 + 2 becomes 10^17): no blocks there.
HUGE = """var n in 10^17 + 2..10^17 + 2002
given (n - 10^17)^(1/3) > 5/2
given n - 10^17 < 20
find k = count n
answer k
"""
r, v = run(HUGE)
expect('huge bounds: blocks not used', CALLS and all(c is None for c in CALLS), CALLS)
r0, v0 = run(HUGE, blocks=False)  # counting one by one cannot decide this either (floats near 10^17)
expect('huge bounds: same result as counting one by one', v == v0, (v, v0))

# the rule itself, on hand-built expressions
from fractions import Fraction  # noqa: E402
N = {'n'}
SAFE = solve._block_safe
expect('rule: n^(1/3) is plain', SAFE(('bin', '^', ('name', 'n'), ('num', Fraction(1, 3))), N, {}, {}))
expect('rule: exp(n)/pi is plain', SAFE(('bin', '/', ('call', 'exp', [('name', 'n')]), ('name', 'pi')), N, {}, {}))
expect('rule: (-1)^n refused', not SAFE(('bin', '^', ('num', Fraction(-1)), ('name', 'n')), N, {}, {}))
expect('rule: sqrt(n) refused', not SAFE(('call', 'sqrt', [('name', 'n')]), N, {}, {}))
expect('rule: fact(n) refused', not SAFE(('call', 'fact', [('name', 'n')]), N, {}, {}))
expect('rule: mod(n, 3) refused', not SAFE(('call', 'mod', [('name', 'n'), ('num', Fraction(3))]), N, {}, {}))
expect('rule: another name refused', not SAFE(('name', 'k'), N, {}, {}))
expect('rule: a user function named exp refused', not SAFE(('call', 'exp', [('name', 'n')]), N, {}, {'exp': (['x'], ('name', 'x'))}))
expect('rule: a let named pi refused', not SAFE(('name', 'pi'), N, {'pi': ('num', Fraction(3))}, {}))

print('%d failed: %s' % (len(FAILED), ', '.join(FAILED)))
sys.exit(1 if FAILED else 0)
