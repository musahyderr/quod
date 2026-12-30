"""Polynomial integration must inspect both factors before reducing a product to zero."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from quod import program


def variants():
    for i, (a, b) in enumerate([(-2, 1), (4, 2)]):
        for prefix, term in [('Z', '0/(x-x)'), ('L', '0*ln(0)'), ('V', '0/(x-x+1)')]:
            # Only V is a polynomial function on the integration interval.
            yield f'{prefix}{i}', f'closed_form({b-a},integral(1+{term},x,{a},{b}))', prefix


src = (Path(__file__).parent / 'review' / 'integrand.flk').read_text(encoding='utf8')
expected = dict(R05='Z', R06='L', R12='V')
for name, expr, kind in variants():
    src += f'\nquestion {name}\nanswer {expr}\nend\n'
    expected[name] = kind
shared, questions = program.parse_program(src, 'integrand')
assert [q.qid for q in questions] == list(expected)
failed = 0
for q in questions:
    r = program.run_question(q, shared)
    kind = expected[q.qid]
    if kind == 'V':
        ok = r['status'] == 'ANSWERED' and r['answer'] == 'true' and r['level'] == 'EXACT'
    else:
        reason = 'a singular point' if kind == 'Z' else 'integrand undefined'
        ok = r['status'] == 'INCONCLUSIVE' and r['answer'] is None and reason in r['detail']
    failed += not ok
    print('ok' if ok else 'FAIL', q.qid, r['status'], r['answer'], r['level'], r.get('detail'))
sys.exit(int(bool(failed)))
