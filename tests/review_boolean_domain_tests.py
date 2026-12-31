"""Every operand must have a value. Unreached cases branches are separate."""
from fractions import Fraction
from pathlib import Path
import re
import sys

root = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(root), str(root / 'bench')]
from quod import program
import soundness

src = (root / 'tests/review/boolean_domain.flk').read_text(encoding='utf8')
want = dict(T10='x > 0', Reverse='x > 0', IntegerLeft='7', IntegerRight='7', Root='1',
            Open=None, OpenReverse=None, Ordered='5', BadGuard=None, Total='[true, false]',
            Area=Fraction(17, 24), AreaReverse=Fraction(17, 24), Any='4')
for j, n in enumerate((-7, 0, 4)):
    for op, decided in [('or', '1=1'), ('and', '1=2')]:
        for side in range(2):
            name = 'Invalid' + op + str(side) + str(j)
            parts = [decided, f'1/({n}-({n})) > 0'][::1 if side else -1]
            src += f'\nquestion {name}\nanswer {parts[0]} {op} {parts[1]}\nend\n'
            want[name] = None
shared, qs = program.parse_program(src, 'boolean_domain')
assert [q.qid for q in qs] == list(want)
failed = 0
for q in qs:
    row = program.run_question(q, shared)
    t = want[q.qid]
    if t is None:
        ok = (row['answer'] is None and not row.get('refuted')
              and row['status'] in ('ERROR', 'INCONCLUSIVE'))
    elif isinstance(t, Fraction):
        m = re.fullmatch(r'(\S+) \(\+/- (\S+)\)', row['answer'] or '')
        ok = row['status'] == 'ANSWERED' and row['level'] == 'BOUNDED' and bool(m)
        if ok:
            mid, rad = map(Fraction, m.groups())
            ok = abs(mid - t) <= rad <= Fraction(1, 100)
    else:
        ok = row['status'] == 'ANSWERED' and row['answer'] == t
        if q.qid in ('T10', 'Reverse'):
            ok = ok and row['level'] == 'EXACT' and row['confirmed'] == 'independent'
    print('ok' if ok else 'FAIL', q.qid, row['status'], row['answer'], row['level'], row.get('detail'))
    failed += not ok
keys = soundness.keys(root / 'bench/soundness.flk')
for k, t in dict(er11=7, er12=7, er13='REFUSE', er14='REFUSE', er15=1, t7=Fraction(17, 24)).items():
    if keys[k].truth != t:
        print('Stale convention for', k)
        failed += 1
sys.exit(int(bool(failed)))
