"""A bounded outer operation cannot restore a missing tangent value."""
from fractions import Fraction
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from quod import interval, program


src = (Path(__file__).parent / 'review' / 'tangent.flk').read_text(encoding='utf8')
expected = dict(T14=None, U20=None, NestedTangent=None)
for i, n in enumerate((-5, -1, 1, 3)):
    for name, arg, want in [('Pole', f'{n}*pi/2', None), ('Safe', f'{n}*pi+1/4', Fraction(1, 4))]:
        qid = name + str(i)
        expected[qid] = want
        src += f'\nquestion {qid}\nanswer atan(tan({arg}))\nend\n'

shared, questions = program.parse_program(src, 'tangent')
assert [q.qid for q in questions] == list(expected)
failed = 0
for q in questions:
    r = program.run_question(q, shared)
    target = expected[q.qid]
    if target is None:
        ok = r['status'] == 'INCONCLUSIVE' and r['answer'] is None and 'domain' in r['detail']
    else:
        m = re.fullmatch(r'(\S+) \(\+/- (\S+)\)', r['answer'] or '')
        ok = (r['status'] == 'ANSWERED' and r['level'] == 'BOUNDED' and bool(m)
              and abs(Fraction(m[1])-target) <= Fraction(m[2]) <= Fraction(1, 10**9))
    failed += not ok
    print('ok' if ok else 'FAIL', q.qid, r['status'], r['answer'], r['level'], r.get('detail'))

for lo, hi, crosses in [(1, 2, True), (-9, 9, True), (0, float('inf'), True), (-1, 1, False)]:
    count = interval.brink[0]
    interval.tan(interval.I(lo, hi))
    if (interval.brink[0] > count) != crosses:
        failed += 1
        print('FAIL tan domain marker', lo, hi)
sys.exit(int(bool(failed)))
