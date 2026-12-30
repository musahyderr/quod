"""A periodic component with zero mean need not tend to zero."""
from fractions import Fraction
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from quod import program


def variants():
    for period, start, base, sign in [(2, 1, 3, -1), (3, 0, 2, 1), (4, 2, 5, -1)]:
        # A whole period sums to zero, but some terms stay away from zero.
        p = f'{sign}*(2*mod(k,{period})-{period-1})'
        yield f'D{period}', f'{p}+1/{base}^k', start, None
        # With geometric damping the whole period repeats at ratio base^-period.
        block = sum(Fraction(sign * (2*(k % period)-period+1), base**k)
                    for k in range(start, start+period))
        yield f'C{period}', f'({p})/{base}^k', start, block / (1-Fraction(1, base**period))


src = (Path(__file__).parent / 'review' / 'regroup.flk').read_text(encoding='utf8')
expected = dict(R01=None, R02=None, R03=None, R11=Fraction(2, 3), R15=Fraction(2, 3))
for name, term, start, truth in variants():
    src += f'\nquestion {name}\nanswer suminf({term},k,{start})\nend\n'
    expected[name] = truth
shared, questions = program.parse_program(src, 'regroup')
assert [q.qid for q in questions] == list(expected)
failed = 0
for q in questions:
    r = program.run_question(q, shared)
    want = expected[q.qid]
    if want is None:
        ok = r['status'] == 'INCONCLUSIVE' and 'converge' in r['detail'] and r['answer'] is None
    else:
        ok = r['status'] == 'ANSWERED' and r['level'] == 'EXACT' and r['answer'] == str(want)
    failed += not ok
    print('ok' if ok else 'FAIL', q.qid, r['status'], r['answer'], r['level'], r.get('detail'))
sys.exit(int(bool(failed)))
