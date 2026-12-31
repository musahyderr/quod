"""Claims (ChatGPT's spec v3, part 1): find t = forall P / exists P over the variables and givens of a question.

TRUE and FALSE need a proof: a witness checked at an exact point or on a box where every point satisfies the givens, or a
covering of the whole domain by boxes on which P is decided. A claim whose condition has no value at a point of the domain
is refused (an error), never TRUE or FALSE. Anything else is UNKNOWN (INCONCLUSIVE). Expected answers are ChatGPT's, checked
by hand.

  python -I -B tests/quantifier_tests.py
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from quod import program  # noqa: E402

FAILED = []


def run(*lines):
    shared, qs = program.parse_program('question 1\n' + '\n'.join(lines) + '\nanswer t\nend\n', 't.flk')
    return program.run_question(qs[0], shared)


def expect(name, cond, got=None):
    print('%s %s' % ('PASS' if cond else 'FAIL', name), '' if cond else got)
    if not cond:
        FAILED.append(name)


def short(r):
    return {x: r.get(x) for x in ('status', 'answer', 'level', 'detail', 'witness')}


DECIDED = {  # name: (lines, answer)
    'C02 x/(1 + x) < 3/4 fails at the end x = 3': (['var x in [0, 3]', 'find t = forall x/(1 + x) < 3/4'], 'false'),
    'C03 no integer n in [-10, 10] has n^2 = 18': (['var n in -10..10', 'find t = exists n^2 = 18'], 'false'),
    'C05 6 | n implies 3 | n': (['var n in -20..20', 'find t = forall not (mod(n, 6) = 0) or mod(n, 3) = 0'], 'true'),
    'C06 x^2 > 4 implies x > 2 fails at x = -3': (['var x in [-3, 3]', 'find t = forall not (x^2 > 4) or x > 2'], 'false'),
    'C07 vacuous: no integer between 2 and 3': (['var n in -10..10', 'given n > 2', 'given n < 3', 'find t = forall n = 9'], 'true'),
    'C16 sqrt(2 - x) = x - 2 at the end x = 2': (['var x in [0, 2]', 'find t = exists sqrt(2 - x) = x - 2'], 'true'),
    'C18 x^4 - 2x^2 + 2 has no root in [-1, 1]': (['var x in [-1, 1]', 'find t = exists x^4 - 2x^2 + 2 = 0'], 'false'),
    'exists with a box witness: sin(x) > 0.9 on [0, 3]': (['var x in [0, 3]', 'find t = exists sin(x) > 0.9'], 'true'),
    'forall over two variables: x^2 + y^2 >= 2xy': (['var x in [-2, 2]', 'var y in [-2, 2]', 'find t = forall x^2 + y^2 >= 2x*y - 1/4'], 'true'),
    'forall with a given: x >= 1 gives x^3 >= x': (['var x in [-4, 4]', 'given x >= 1', 'find t = forall x^3 >= x - 1/1000'], 'true'),
}
for name, (lines, want) in DECIDED.items():
    r = run(*lines)
    expect(name, r.get('status') == 'ANSWERED' and r.get('answer') == want, short(r))

# no value at a point of the domain: refused
for name, lines in (('C17 disjunction is undefined at zero', ['var x in [-2, 2]', 'find t = forall x = 0 or x + 1/x >= 2']),
                    ('C28 1/x^2 >= 1 has no value at x = 0', ['var x in [-1, 1]', 'find t = forall 1/x^2 >= 1']),
                    ('C09 an undefined logarithm is not rescued by or', ['var x in [-1, 1]', 'find t = forall not (x > 0) or ln(x) <= 0']),
                    ('C30 ln(x) <= 0 has no value at x = 0', ['var x in [0, 1]', 'find t = forall ln(x) <= 0']),
                    ('exists over a domain where the condition has no value', ['var x in [-1, 1]', 'find t = exists sqrt(x) >= 0'])):
    r = run(*lines)
    expect(name, r.get('status') == 'ERROR' and 'no value' in str(r.get('detail')), short(r))

# beyond what boxes can settle: never a wrong verdict (UNKNOWN now; proofs by derivatives or the IVT come later)
for name, lines, wrong in (('C14 x^2 < x on (0, 1) is tight at both ends', ['var x in (0, 1)', 'find t = forall x^2 < x'], 'false'),
                           ('C04 x^3 + x = 1 has a root: needs a sign change', ['var x in (0, 1)', 'find t = exists x^3 + x = 1'], 'false'),
                           ('C01 (x - 1)^2 >= 0 touches 0 at x = 1', ['var x in [-3, 4]', 'find t = forall x^2 - 2x + 1 >= 0'], 'false'),
                           ('C08 x >= 1 and x < 1: the boundary point 1 is never split off', ['var x in [-5, 5]', 'given x >= 1', 'given x < 1', 'find t = exists x^2 = 1'], 'true'),
                           ('asin(x/2) on [-2, 2] reaches 1 at the ends', ['var x in [-2, 2]', 'find t = forall asin(x/2) > -2'], 'false'),
                           ('C22 sin(x) = 0 at pi: an exact zero', ['var x in [0, 2*pi]', 'find t = forall not (sin(x) = 0) or cos(x) = 1'], 'true')):
    r = run(*lines)
    expect(name, r.get('answer') != wrong and r.get('status') in ('ANSWERED', 'INCONCLUSIVE'), short(r))

# asin outside [-1, 1] has no value: a box reaching past the edge must not decide the claim
r = run('var x in [-2, 2]', 'find t = forall asin(x) > -2')
expect('asin(x) on [-2, 2] has no value at x = 2: refused', r.get('status') == 'ERROR' and 'no value' in str(r.get('detail')), short(r))

# exact candidates: the solutions of linear equations are tried as witnesses (box midpoints never hit 1/3)
for name, lines, want in (('G11 x != 0 and x = 1/3: witness 1/3', ['var x in [-1, 1]', 'given x != 0', 'find t = exists x = 1/3'], 'true'),
                          ('3x = 1 on [0, 1]: witness 1/3', ['var x in [0, 1]', 'find t = exists 3x - 1 = 0'], 'true'),
                          ('a given 7x = 2 and the goal x < 1/3: witness 2/7', ['var x in [0, 1]', 'given 7x = 2', 'find t = exists x < 1/3'], 'true'),
                          ('7x = 2 forces x = 2/7, so x < 1/3 everywhere', ['var x in [0, 1]', 'given 7x = 2', 'find t = forall x < 1/3'], 'true')):
    r = run(*lines)
    expect(name, r.get('answer') == want, short(r))

# boxes must not settle a claim from loose ranges: each case below fooled a weaker rule
r = run('var x in [-5, 5]', 'given x - x = 1', 'find t = exists x > -10')
expect('a given that only loose ranges allow (x - x = 1) gives no witness', r.get('answer') == 'false', short(r))
r = run('var x in [-1, 1]', 'find t = forall sqrt(x^2 - 1/4) >= 0')
expect('sqrt(x^2 - 1/4) has values at the ends but none in the middle: refused', r.get('status') == 'ERROR' and 'no value' in str(r.get('detail')), short(r))
r = run('var x in [-1, 2]', 'given sqrt(x - 1) + sqrt(-x) >= 0', 'find t = exists x > -10')
expect('sqrt(x - 1) + sqrt(-x) has a value nowhere: no witness', r.get('answer') == 'false', short(r))

print('%d failed: %s' % (len(FAILED), ', '.join(FAILED)))
sys.exit(1 if FAILED else 0)
