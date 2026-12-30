"""A defined function is remembered for its arguments when its value can depend on nothing else: no free name of its
body (or of a function or let it reaches) is bound where it is called. So a two-term recursion b(40) takes 41 calls,
not billions. A function that reads a caller's name, a loop index or an unknown of the solver is never remembered,
and the level of a remembered value is replayed with it."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from quod import program

failed = 0


def run(body):
    sh, (q,) = program.parse_program('question t\n%s\nend\n' % body, 't')
    return program.run_question(q, sh)


def report(ok, what, r):
    global failed
    failed += not ok
    print('ok  ' if ok else 'FAIL', what, '' if ok else (r['status'], r.get('answer'), r.get('level'), (r.get('detail') or '')[:60]))


b = [1, 3]
for n in range(2, 41):
    b.append(4 * b[-1] - 3 * b[-2])
t = time.time()
r = run('b(n) := cases(n = 0, 1, n = 1, 3, 4b(n - 1) - 3b(n - 2))\nanswer b(40)')
report(r['status'] == 'ANSWERED' and r['answer'] == str(b[40]) and time.time() - t < 10, 'two-term recursion b(40) = %d (%.1f s)' % (b[40], time.time() - t), r)
r = run('f(x) := x + y\ng(y) := f(1)\nanswer [g(2), g(5)]')
report(r['status'] == 'ANSWERED' and r['answer'] == '[3, 6]', "f reads the caller's y: not remembered across calls", r)
r = run('f(x) := x + y\nanswer list(f(1) for y in 1..3)')
report(r['status'] == 'ANSWERED' and r['answer'] == '[2, 3, 4]', 'f reads a loop index: not remembered', r)
r = run('p(x) := c*x\nvar c in [0, 1]\ngiven p(2) = 1\nfind v = value c\nanswer v')
report(r['status'] == 'ANSWERED' and r['answer'].split()[0] in ('1/2', '0.5'), 'f reads an unknown of the solver: c = 1/2', r)
r = run('A := 2c\nq(x) := A + x\nvar c in [0, 1]\ngiven q(1) = 2\nfind v = value c\nanswer v')
report(r['status'] == 'ANSWERED' and r['answer'].split()[0] in ('1/2', '0.5'), 'f reads a let that reads an unknown: c = 1/2', r)
r = run('h(t) := integral(x, x, 0, t)\nanswer h(1) + h(1)')
report(r['status'] == 'ANSWERED' and r.get('level') == 'BOUNDED', 'a remembered integral keeps its level BOUNDED', r)
print('%d failed' % failed)
sys.exit(1 if failed else 0)
