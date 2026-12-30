"""Mismatch flags between a question and Quod's restatement (tools/mismatch.py).

Flags only warn: they never change a verdict. Correct translations must raise no flag;
each deliberately wrong one must raise the named kind of flag."""
import os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from quod.mismatch import flags

GOOD = [
    ('If a*a*r^4 = 28 and a*r + a*r^3 = 29 with a, r > 0 and r > 1, then a*r^5 is\n(1) 628 (2) 812 (3) 526 (4) 784',
     ['Unknowns: a and r are real numbers greater than 0',
      'Given: a*a*r^4 equals 28; a*r + a*r^3 equals 29; r is greater than 1',
      'Find: v = the value of a*r^5 (the same for every solution); answer v',
      'Options: (1) 628   (2) 812   (3) 526   (4) 784']),
    ('Find the sum of 1/(2r+1) for r from 0 to 5.', ['Find: answer the sum of 1/(2*r + 1) for r from 0 to 5']),
    ('How many integers n with 1 <= n <= 100 are divisible by 7?',
     ['Unknowns: n is a whole number from 1 to 100', 'Find: answer how many times it is true that n mod 7 equals 0']),
    ('Show that x^2 + 1 > 0 for every real x.', ['Find: answer whether x^2 + 1 is greater than 0 holds for every real x']),
    ('Find the least value of x^2 - 4x + 7 for real x at least 0.',
     ['Unknowns: x is a real number at least 0', 'Find: answer the least value of x^2 - 4*x + 7']),
]

BAD = [  # (question, restatement, kind of flag that must appear)
    ('Find x > 2 with x^2 = 9.', ['Unknowns: x is a real number at least 2', 'Given: x^2 equals 9'], 'strict'),
    ('Find x with x at least 2 and x^2 = 9.', ['Unknowns: x is a real number greater than 2', 'Given: x^2 equals 9'], 'strict'),
    ('Find a*r^5.\n(1) 628 (2) 812 (3) 526 (4) 784', ['Find: answer a*r^5', 'Options: (1) 812   (2) 628   (3) 526   (4) 784'], 'option'),
    ('Find a*r^5.\n(1) 628 (2) 812 (3) 526 (4) 784', ['Find: answer a*r^5', 'Options: (1) 628   (2) 812   (3) 526'], 'option'),
    ('Is x^2 - 2 > 0 for every real x?', ['Find: answer whether it is true at least once that x^2 - 2 is greater than 0'], 'quantifier'),
    ('Is there some real x with x^3 = x + 5?', ['Find: answer whether x^3 equals x + 5 holds for every real x'], 'quantifier'),
    ('How many integers n satisfy n^2 < 50?', ['Unknowns: n is a real number', 'Find: answer the number of solutions'], 'domain'),
    ('Find the sum of k^2 for k from 1 to 20.', ['Find: answer the sum of k^2 for k from 1 to 10'], 'number'),
    ('Find the integral of x^3 from 0 to 2.', ['Find: answer the integral of x^3 dx from 0 to 3'], 'number'),
    ('Find the number of real roots of x^4 - 5x^2 + 4 = 0.', ['Find: answer the real roots of x^4 - 5*x^2 + 4 = 0'], 'quantifier'),
]


def main():
    bad = 0
    for q, r in GOOD:
        f = flags(q, r)
        if f:
            bad += 1
            print('FALSE FLAG', q[:50], f)
    for q, r, kind in BAD:
        f = flags(q, r)
        if not any(x.startswith(kind) for x in f):
            bad += 1
            print('MISSED %s' % kind, q[:50], f)
    # flags never contain a verdict and an empty question gives none
    assert flags('', ['Find: answer 2']) == []
    # end to end through the MCP tool: a strict/non-strict swap is flagged, the verdict text is untouched
    import mcp_server
    prog = 'question t1\nvar x in [2, 10]\ngiven x^2 = 9\nfind v = value x\nanswer v\nend\n'
    plain = mcp_server.restate_flk(prog)
    flagged = mcp_server.restate_flk(prog, 'Find x > 2 with x^2 = 9.')
    if not flagged.startswith(plain) or 'strict:' not in flagged:
        bad += 1
        print('MCP restate_flk did not flag', flagged[-300:])
    # review of c991dec: a reading with no options line took the count branch ('has 0'); the 'has none' branch was dead
    got = flags('Which? (1) 2 (2) 3', ['Find: answer x'])
    if got != ['option count: question has 2 options, reading has none']:
        bad += 1
        print('options missing from the reading:', got)
    print('mismatch: %d failed of %d' % (bad, len(GOOD) + len(BAD)))
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
