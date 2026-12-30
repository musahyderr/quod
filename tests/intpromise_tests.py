"""`integer` promises a whole-number answer. Quod picks the whole number in the enclosure only when the enclosure
lies within 1e-4 of it, and labels the answer as resting on that promise. A wider enclosure, or one far from every
whole number, is refused: a translation whose value is not whole must show, not be rounded away."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from quod import program


def run(body):
    sh, (q,) = program.parse_program('question t\ninteger\n%s\nend\n' % body, 't')
    return program.run_question(q, sh)


picked = [('answer 7', '7', False), ('answer sqrt(2)^2 + 3', '5', False), ('answer floor(pi) + 1', '4', False),
          ('answer integral(3x^2, x, 0, 2)', '8', True), ('answer exp(ln(6))', '6', True)]
refused = ['A := area2(x^4 + y^4 <= 1, x, 0, 1, y, 0, 1)\nB := area2(y^4 + x^4 <= 1, x, 0, 1, y, 0, 1)\nanswer 3 + 10*(A - B)',  # wide box count: not shown whole
           'answer 9/4', 'answer sqrt(5)', 'answer 2 + 1/10^3', 'answer integral(exp(-x^2), x, -10, 10)^2']
failed = 0
for body, want, promised in picked:
    r = run(body)
    ok = r['status'] == 'ANSWERED' and r['answer'] == want and (not promised or 'promise' in (r.get('basis') or ''))
    failed += not ok
    print('ok  ' if ok else 'FAIL', body, '' if ok else (r['status'], r.get('answer'), r.get('basis'), (r.get('detail') or '')[:60]))
for body in refused:
    r = run(body)
    ok = r['status'] != 'ANSWERED'
    failed += not ok
    print('ok  ' if ok else 'FAIL', 'refused:', body, '' if ok else (r['status'], r.get('answer')))
print('%d failed' % failed)
sys.exit(1 if failed else 0)
