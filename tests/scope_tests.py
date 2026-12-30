"""A loop index, a function argument or a bound variable is local: an outer let of the same name never replaces it,
also not on the refinement paths (floor of an irrational, high-precision comparisons). Cases from ChatGPT's W17-W19."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from quod import program


def run(body):
    sh, (q,) = program.parse_program('question t\n%s\nend\n' % body, 't')
    return program.run_question(q, sh)


cases = [
    ('k := 4\nanswer sum(floor(k + sqrt(2)) for k in 1..3)', '9'),
    ('k := 4\nanswer sum(floor(k + sqrt(2)) for k in 1..3)\noptions 9 | 15', '1'),
    ('k := 4\nanswer sum(floor(j + sqrt(2)) for j in 1..3)', '9'),
    ('k := 4\nf(t) := k + t\nanswer sum(f(0) for k in 1..3)', '12'),
    ('k := 4\nanswer sum(sum(k + j for k in 1..j) for j in 1..3)', '24'),
    ('k := 4\nf(t) := k + t\nanswer deriv(f(k), k, 0)', '1'),
    ('k := 4\nanswer sum(ceil(k*sqrt(3)) for k in 1..2)', '6'),
    ('x := 10\nanswer floor(integral(x, x, 0, 2) + sqrt(2))', '3'),
    ('n := 7\nanswer sum(floor(sqrt(n)) for n in 1..9)', '16'),
]
failed = 0
for body, want in cases:
    r = run(body)
    ok = r['status'] == 'ANSWERED' and float(r['answer'].split(' ')[0]) == float(want)
    failed += not ok
    print('ok  ' if ok else 'FAIL', body.replace('\n', ' | '), '' if ok else (r['status'], r.get('answer'), (r.get('detail') or '')[:60], 'want', want))
print('%d failed' % failed)
sys.exit(1 if failed else 0)
