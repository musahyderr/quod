"""A whole number is needed (an index, fact, a range end, mod): an enclosure that merely contains one whole number
is no proof that the value is that number (sqrt(1 + 10^-110) is not 1). Refused, never promoted. Exact whole
numbers, decided floors and point enclosures still work. Cases from ChatGPT's repairs_tests and my own."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from quod import program


def run(body):
    sh, (q,) = program.parse_program('question t\n%s\nend\n' % body, 't')
    return program.run_question(q, sh)


H = 'sqrt(1 + 1/10^110)'
refused = ['answer [0, 1, 2][%s]' % H, 'answer fact(%s)' % H, 'answer mod(7, %s)' % H,
           'answer sum(j for j in 0..%s)' % H, 'answer [5, 6, 7][exp(1/10^40)]']
answered = [('answer [0, 1, 2][floor(sqrt(2))]', '1'), ('answer fact(floor(pi))', '6'), ('answer [4, 5, 6][sqrt(4)]', '6'),
            ('answer sum(j for j in 0..floor(e))', '3'), ('answer mod(floor(10*pi), 7)', '3')]
failed = 0
for body in refused:
    r = run(body)
    ok = r['status'] != 'ANSWERED'
    failed += not ok
    print('ok  ' if ok else 'FAIL', 'refused:', body, '' if ok else (r['status'], r.get('answer')))
for body, want in answered:
    r = run(body)
    ok = r['status'] == 'ANSWERED' and float(r['answer'].split(' ')[0]) == float(want)
    failed += not ok
    print('ok  ' if ok else 'FAIL', body, '' if ok else (r['status'], r.get('answer'), (r.get('detail') or '')[:60]))
print('%d failed' % failed)
sys.exit(1 if failed else 0)
