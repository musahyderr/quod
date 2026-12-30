"""A solution found by the search is an enclosure. When a condition excludes a point (x != 2) or a side of it
(x > 2), and the enclosure meets that point, the search cannot tell the solution from the excluded point: it is
refused, never listed. (Translator test T1, Q08: x != 2 and x^2 - 5x + 6 = (2x - 5)(x - 2), a double root at the
excluded point 2, gave [2.00000000642 (+/- 7.2e-8)].) Solutions away from the excluded points are still found."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from quod import program

failed = 0


def run(body):
    sh, (q,) = program.parse_program('question t\nvar x in R\n%s\nfind s = solutions x\nanswer s\nend\n' % body, 't')
    return program.run_question(q, sh)


def report(ok, what, extra=''):
    global failed
    failed += not ok
    print('ok  ' if ok else 'FAIL', what, '' if ok else extra)


def listed(r):
    return r['status'] == 'ANSWERED' and r['answer'] not in ('[]', None)


# the solution would be the excluded point itself: never listed
for body in ['given x != 2 and x^2 - 5x + 6 = (2x - 5)*(x - 2)',
             'given x != 2 and x^2 - 4x + 4 = 0',
             'given x != 2\ngiven (x - 2)^2 = 0',
             'given x > 2 and (x - 2)^2 = 0',
             'given x < 1 and (x - 1)^4 = 0',
             'given (x^2 - 5x + 6)/(x - 2) = 2x - 5']:
    r = run(body)
    report(not listed(r), 'excluded: ' + body.replace('\n', '; '), (r['status'], r['answer'], r['level']))

# solutions away from the excluded points are kept
for body, want in [('given x != 2 and x^2 - 5x + 6 = 0', '[3]'),
                   ('given x != 1 and x^2 = 4', '[-2, 2]'),
                   ('given x != 3 and (x - 2)^2 = 0', '[2]'),
                   ('given x > 0 and x^2 = 2', None),
                   ('given x != 0 and x^3 - x = 0', '[-1, 1]')]:
    r = run(body)
    ok = r['status'] == 'ANSWERED' and (want is None or r['answer'] == want or
                                        want.count(',') == r['answer'].count(',') and 'e-' in r['answer'])
    if want is None:
        ok = ok and r['answer'].startswith('[1.41421356')
    report(ok, 'kept: %s -> %s' % (body, want), (r['status'], r['answer'], r['level']))

print('%d failed' % failed)
sys.exit(1 if failed else 0)
