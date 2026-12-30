"""A limit at an exact point where the expression is provably one constant on each side near the point
(exact identity rules, cases decided on the whole side) is that constant, also where numerical bounds fail
(sin(1/x) oscillates). Different constants on the two sides, or no proof, stay refused."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from quod import program


def run(body):
    sh, (q,) = program.parse_program('question t\n%s\nend\n' % body, 't')
    return program.run_question(q, sh)


answered = [
    ('f(x) := cases(x = 0, 0, x^3*cos(1/x))\nanswer limit((f(h) + f(-h))/h^3, h, 0)', '0'),
    ('answer limit(sin(1/x)^2 + cos(1/x)^2, x, 0)', '1'),
    ('answer limit(cases(x = 0, 5, 1), x, 0)', '1'),
    ('answer limit(cases(x > 2, 7, 3) + sin(1/(x - 2)) - sin(1/(x - 2)), x, 2, 1)', '7'),
    ('answer limit(cases(x > 2, 7, 3) + sin(1/(x - 2)) - sin(1/(x - 2)), x, 2, -1)', '3'),
    # not yet: a shifted point, g(1 + t) + g(1 - t) with (x - 1)^2 sin(1/(x - 1)); the condition 1 + t = 1 is not folded (refused, not wrong)
]
refused = [
    'g(x) := cases(x = 1, 4, (x - 1)*sin(1/(x - 1)))\nanswer limit((g(1 + t) + g(1 - t))/t, t, 0)',  # 2 sin(1/t): no limit
    'answer limit(sin(1/x), x, 0)',
    'answer limit(cases(x > 0, 1, -1), x, 0)',
    'answer limit(cases(x > 0, 1, -1)*sin(1/x)^2 + cases(x > 0, 1, -1)*cos(1/x)^2, x, 0)',
    'f(x) := cases(x = 0, 0, x^2*sin(1/x))\nanswer limit((f(h) - f(-h))/h^2, h, 0)',
]
failed = 0
for body, want in answered:
    r = run(body)
    ok = r['status'] == 'ANSWERED' and r['answer'].split(' ')[0] in (want, want + '.0')
    failed += not ok
    print('ok  ' if ok else 'FAIL', body.replace('\n', ' | '), '' if ok else (r['status'], r.get('answer'), (r.get('detail') or '')[:70], 'want', want))
for body in refused:
    r = run(body)
    ok = r['status'] != 'ANSWERED'
    failed += not ok
    print('ok  ' if ok else 'FAIL', 'refused:', body.replace('\n', ' | '), '' if ok else (r['status'], r.get('answer')))
print('%d failed' % failed)
sys.exit(1 if failed else 0)
