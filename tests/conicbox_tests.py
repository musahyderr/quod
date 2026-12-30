"""max and min over an ellipse or circle given on unbounded unknowns: the engine proves a box that holds every
solution and searches there. Answers must be right; a hyperbola (unbounded) or an empty set must not be answered."""
import os, sys, math, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from quod import program


def run(lines):
    sh, (q,) = program.parse_program('question t\n%s\nend\n' % lines, 't')
    t = time.monotonic()
    r = program.run_question(q, sh)
    return r, time.monotonic() - t


def value(r):
    return float(str(r['value']).split(' ')[0])


failed = 0


def expect(name, lines, want=None):
    global failed
    r, t = run(lines)
    if want is None:
        ok = r['status'] != 'ANSWERED'
    else:
        ok = r['status'] == 'ANSWERED' and abs(value(r) - want) < 1e-8 and t < 20
    failed += not ok
    print('ok  ' if ok else 'FAIL', name, '' if ok else (r['status'], r.get('value'), (r.get('detail') or '')[:80], round(t, 1), want))


circle = 'var x, y in R\ngiven x^2 + y^2 - 4x + 2y = 4\n'  # centre (2, -1), radius 3; (-1, 3) is 5 away
expect('circle max of a squared distance', circle + 'find m = max (x + 1)^2 + (y - 3)^2\nanswer m', 64)
expect('circle min of a squared distance', circle + 'find m = min (x + 1)^2 + (y - 3)^2\nanswer m', 4)
expect('circle max of a distance', circle + 'find m = max sqrt((x + 1)^2 + (y - 3)^2)\nanswer m', 8)
expect('ellipse max of x + y', 'var x, y in R\ngiven x^2 + 4y^2 = 4\nfind m = max x + y\nanswer m', math.sqrt(5))
expect('ellipse with a half-plane', 'var x, y in R\ngiven x^2 + 4y^2 = 4\ngiven y >= 0\nfind m = max x - 2y\nanswer m', 2)
expect('a point', 'var x, y in R\ngiven x^2 + y^2 = 0\nfind m = max x + y\nanswer m', 0)
expect('a declared range still counts', 'var x in [0, 1], y in R\ngiven x^2 + y^2 = 4\nfind m = max x\nanswer m', 1)
expect('empty set is not answered', 'var x, y in R\ngiven x^2 + y^2 = -1\nfind m = max x\nanswer m')
expect('hyperbola is not answered', 'var x, y in R\ngiven x^2 - y^2 = 1\nfind m = max x\nanswer m')
print('%d failed' % failed)
sys.exit(1 if failed else 0)
