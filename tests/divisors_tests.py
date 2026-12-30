"""divisors(n) lists the positive divisors ascending, by factoring n (trial division to its square root), so a
number such as 2^10 3^8 5^6 (about 10^11, 693 divisors) is quick. Checked against a plain search for small n."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from quod import program


def run(body):
    sh, (q,) = program.parse_program('question t\n%s\nend\n' % body, 't')
    return program.run_question(q, sh)


failed = 0
r = run('answer all(divisors(n) = list(d for d in 1..n if mod(n, d) = 0) for n in 1..300)')
ok = r['status'] == 'ANSWERED' and r['answer'] == 'true'
failed += not ok
print('ok  ' if ok else 'FAIL', 'divisors agree with a plain search for n = 1..300', '' if ok else (r['status'], r.get('detail')))
for body, want in [('answer len(divisors(2^10*3^8*5^6))', '693'), ('answer divisors(-12)', '[1, 2, 3, 4, 6, 12]'),
                   ('answer divisors(97)', '[1, 97]'), ('answer len(divisors(1))', '1'),
                   ('N := 2^6*3^3\ncube(d) := count(t for t in divisors(d) if t^3 = d) > 0\nsq(d) := count(t for t in divisors(d) if t^2 = d) > 0\n'
                    'answer count(d for d in divisors(N) if cube(d) and not sq(d))', '4')]:
    t = time.time()
    r = run(body)
    ok = r['status'] == 'ANSWERED' and r['answer'] == want and time.time() - t < 20
    failed += not ok
    print('ok  ' if ok else 'FAIL', body.splitlines()[-1], '' if ok else (r['status'], r.get('answer'), round(time.time() - t, 1), (r.get('detail') or '')[:60]))
print('%d failed' % failed)
sys.exit(1 if failed else 0)
