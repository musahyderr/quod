"""The tail estimate for sin and cos requires defined arguments at every index."""
from fractions import Fraction
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from quod import program


def variants():
    for i, (func, start, offset) in enumerate([('sin', 0, 64), ('cos', 1, 100), ('sin', 2, 5001)]):
        pole = start + offset
        yield f'Pole{i}', f'suminf({func}(1/({pole}-k))/2^k,k,{start})', None
        # The pole is now just below the start. The cosine is identically one.
        yield f'Valid{i}', f'suminf(cos(0/(k-({start-1})))/2^k,k,{start})', Fraction(2, 2**start)
    yield 'Alternating', 'suminf(cos(k*pi)/2^k,k,0)', Fraction(2, 3)


src = (Path(__file__).parent / 'review' / 'series_domain.flk').read_text(encoding='utf8')
expected = dict(T12=None)
for name, expr, want in variants():
    src += f'\nquestion {name}\nanswer {expr}\nend\n'
    expected[name] = want
shared, questions = program.parse_program(src, 'series_domain')
assert [q.qid for q in questions] == list(expected)
failed = 0
for q in questions:
    r = program.run_question(q, shared)
    want = expected[q.qid]
    if want is None:
        ok = r['status'] == 'INCONCLUSIVE' and 'infinite sum' in r['detail'] and r['answer'] is None
    else:
        m = re.fullmatch(r'(\S+) \(\+/- (\S+)\)', r['answer'] or '')
        ok = (r['status'] == 'ANSWERED' and r['level'] == 'BOUNDED' and bool(m)
              and abs(Fraction(m[1])-want) <= Fraction(m[2]) <= Fraction(1, 10**8))
    failed += not ok
    print('ok' if ok else 'FAIL', q.qid, r['status'], r['answer'], r['level'], r.get('detail'))
sys.exit(int(bool(failed)))
