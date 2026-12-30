"""forall / exists over an unbounded domain must account for the whole domain, also beyond the searched pieces
(|x| up to about e^40): a claim decided only on the searched part is refused, never answered.
Cases from ChatGPT's repairs_tests (sign cells) and my own."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from quod import program


def run(body):
    sh, (q,) = program.parse_program('question t\n%s\nend\n' % body, 't')
    return program.run_question(q, sh)


# (domain, claim, truth): the answer must be the truth or a refusal, never the opposite
cases = [
    ('R', 'exists x > 10^101', 'true'),
    ('R', 'forall x < 10^101', 'false'),
    ('R', 'exists x < -10^30', 'true'),
    ('R', 'forall x > -10^30', 'false'),
    ('(0, inf)', 'exists x > 10^50', 'true'),
    ('(0, inf)', 'forall x^2 < 10^60', 'false'),
    ('(-inf, 0)', 'exists x < -10^40', 'true'),
    ('[1, inf)', 'forall 1/x < 10^-30', 'false'),
]
# must still be answered (decided inside the searched part, or on the whole domain)
answered = [
    ('R', 'exists x > 5', 'true'),
    ('R', 'forall x^2 + 1 > 0', 'true'),
    ('R', 'forall x < 5', 'false'),
    ('(0, inf)', 'forall x > 0', 'true'),
]
failed = 0
for dom, claim, truth in cases:
    r = run('var x in %s\nfind t = %s\nanswer t' % (dom, claim))
    ok = r['status'] != 'ANSWERED' or r['answer'] == truth
    failed += not ok
    print('ok  ' if ok else 'FAIL', dom, claim, r['status'], r.get('answer'), '' if ok else 'want %s or a refusal' % truth)
for dom, claim, truth in answered:
    r = run('var x in %s\nfind t = %s\nanswer t' % (dom, claim))
    ok = r['status'] == 'ANSWERED' and r['answer'] == truth
    failed += not ok
    print('ok  ' if ok else 'FAIL', dom, claim, r['status'], r.get('answer'), (r.get('detail') or '')[:60])
print('%d failed' % failed)
sys.exit(1 if failed else 0)
