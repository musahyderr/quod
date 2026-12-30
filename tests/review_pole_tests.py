"""Eliminating x must not make a minimum attainable at an excluded point."""
from fractions import Fraction
from pathlib import Path
import sys
import re

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from quod import program


def variants():
    for i, c in enumerate((-2, 3)):
        # On R the infimum (one for Zero, zero otherwise) is never attained.
        yield f'Div{i}', 'R', f'({c}/({c}/y))^2', None
        yield f'Pow{i}', 'R', f'({c}/y)^(-2)', None
        yield f'Zero{i}', 'R', f'y^2+({c}/y)^0', None
        # Away from the pole the same reduction is valid and the minimum exists.
        yield f'Safe{i}', f'[{i+1},4]', f'({c}/({c}/y))^2', (i+1)**2


src = (Path(__file__).parent / 'review' / 'pole.flk').read_text(encoding='utf8')
expected = dict(R07=None, R08=None, R09=None, R13=0)
for name, domain, term, want in variants():
    src += f'\nquestion {name}\nvar x,y in {domain}\ngiven x=y\nfind m = min {term}\nanswer m\nend\n'
    expected[name] = want
shared, questions = program.parse_program(src, 'pole')
assert [q.qid for q in questions] == list(expected)
failed = 0
for q in questions:
    r = program.run_question(q, shared)
    want = expected[q.qid]
    if want is None:
        ok = r['status'] == 'INCONCLUSIVE' and r['answer'] is None and 'engine fault' not in r['detail']
    else:
        m = re.fullmatch(r'(\S+) \(\+/- (\S+)\)', r['answer'] or '')
        if want == 0:
            ok = r['status'] == 'ANSWERED' and r['level'] == 'EXACT' and r['answer'] == '0'
        elif m:
            ok = (r['status'] == 'ANSWERED' and r['level'] == 'BOUNDED'
                  and abs(Fraction(m[1])-want) <= Fraction(m[2]) <= Fraction(1, 10**8))
        else:
            ok = r['status'] == 'ANSWERED' and r['level'] == 'EXACT' and r['answer'] == str(want)
    failed += not ok
    print('ok' if ok else 'FAIL', q.qid, r['status'], r['answer'], r['level'], r.get('detail'), flush=True)
sys.exit(int(bool(failed)))
