"""A narrow enclosure need not represent an integer."""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from quod import program, guard
from quod.interval import I

src = (Path(__file__).parent / 'review/integer_guard.flk').read_text(encoding='utf8')
want = dict(T16=False, Large=False, Uncertain=None, Rational=True, Noninteger=False, Let=False, U01=False, Lower=False, Inside='inside', Boundary='boundary', Custom=False)
for i, n in enumerate([1, 3, 7, 10]):
    for sign in ['+', '-']:
        name = 'Near' + str(i) + ('Up' if sign == '+' else 'Down')
        src += f'\nquestion {name}\nanswer -sqrt({n*n}{sign}1/10^10)\nexpect integer\nend\n'
        want[name] = False
shared, qs = program.parse_program(src, 'integer_guard')
assert [q.qid for q in qs] == list(want)
failed = 0
for q in qs:
    row = program.run_question(q, shared)
    t = want[q.qid]
    if t is None:
        ok = row['status'] == 'INCONCLUSIVE' and not row.get('refuted') and row['answer'] is None
    elif isinstance(t, str):
        from fractions import Fraction
        import re
        m = re.fullmatch(r'(\S+) \(\+/- (\S+)\)', row['answer'] or '')
        ok = row['status'] == 'ANSWERED' and row['level'] == 'BOUNDED' and bool(m)
        if ok:
            mid, rad = map(Fraction, m.groups())
            goal = 1 if t == 'boundary' else 1 - Fraction(1, 10**10)
            ok = 0 <= rad < Fraction(1, 10**9) and (mid-rad)**3 <= goal <= (mid+rad)**3
    elif t:
        ok = row['status'] == 'ANSWERED' and row['answer'] == '-6' and row['level'] == 'EXACT'
    else:
        ok = row['status'] == 'OUT_OF_BOUNDS' and row.get('refuted') and row['answer'] is None
    print('ok' if ok else 'FAIL', q.qid, row['status'], row['answer'], row['level'], row.get('detail'))
    failed += not ok
for x, truth in [(I(3.), True), (I(3., 3.00000000001), None), (I(-4.2, -4.1), False), (I(-1., 1.), None)]:
    if guard.is_integer(x) is not truth:
        print('Incorrect guard result', x)
        failed += 1
sys.exit(int(bool(failed)))
