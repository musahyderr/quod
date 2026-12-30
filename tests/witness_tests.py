"""A comparison of an extreme value with a number, m < c, that the enclosure of m leaves open because m = c: an exact
point that satisfies every condition and reaches c proves max >= c (min <= c), so m < c is false and m >= c is true.
The point is the best one found, rounded to simple fractions; it counts only if every condition holds for it exactly.
Nothing else is decided this way: m > c, m <= c and m = c need a bound from above and stay as they were."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from quod import program


def run(body):
    sh, (q,) = program.parse_program('question t\n%s\nend\n' % body, 't')
    return program.run_question(q, sh)


S3 = 'var a, b, c in R\ngiven a^2 + b^2 + c^2 = 12\n'
decided = [(S3 + 'find m = max a + b + c\nanswer m < 6', 'false'),
           (S3 + 'find m = max a + b + c\nanswer m >= 6', 'true'),
           (S3 + 'find m = max a + b + c\nanswer 6 > m', 'false'),
           ('var a, b in R\ngiven a^2 + b^2 = 8\nfind m = max abs(a + b)\nanswer m < 4', 'false'),
           ('var x, y in R\ngiven x + y = 2\nfind m = min x^2 + y^2\nanswer m > 2', 'false'),
           ('var x, y in R\ngiven x + y = 2\nfind m = min x^2 + y^2\nanswer m <= 2', 'true')]
# never answered wrongly: either refused or the true value
safe = [(S3 + 'find m = max a + b + c\nanswer m > 6', 'false'),
        ('var a, b in R\ngiven a^2 + b^2 = 3\nfind m = max a + b\nanswer m < sqrt(6)', 'false'),
        ('var a, b in R\ngiven a^2 + b^2 = 3\nfind m = max a + b\nanswer m >= sqrt(6)', 'true'),
        ('var a, b in R\ngiven a^2 + b^2 = 2\ngiven a <= 1/2\nfind m = max a + b\nanswer m < 2', 'true'),
        ('var a, b in (0, 1)\nfind m = sup a + b\nanswer m < 2', 'false')]
failed = 0
for body, want in decided:
    t = time.time()
    r = run(body)
    ok = r['status'] == 'ANSWERED' and r['answer'] == want
    failed += not ok
    print('ok  ' if ok else 'FAIL', body.replace('\n', ' | '), '%.0f s' % (time.time() - t), '' if ok else (r['status'], r.get('answer'), (r.get('detail') or '')[:60]))
for body, truth in safe:
    r = run(body)
    ok = r['status'] != 'ANSWERED' or r['answer'] == truth
    failed += not ok
    print('ok  ' if ok else 'FAIL', 'never wrong:', body.replace('\n', ' | '), r['status'], r.get('answer'))
print('%d failed' % failed)
sys.exit(1 if failed else 0)
