"""Require the new partial-filter references and a real answer for o1."""
from pathlib import Path
from fractions import Fraction
import re
import sys

root = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(root), str(root/'bench'), str(root/'tests')]
from quod import program
import soundness
import run_tests

src = (root/'tests/review/filter_convention.flk').read_text(encoding='utf8')
expected = dict(LogFilter=None, IndexFilter=None, OrderedLog=1, OrderedIndex=0, RootMax=-1)
for j, n in enumerate([3, 8, 11]):
    for side in [0, 1]:
        name = 'Filter' + str(j) + str(side)
        parts = [f'k > {n}', f'ln(k-{n}) < 1'][::1 if side else -1]
        src += f'\nquestion {name}\nanswer count(k for k in 1..{n+3} if {parts[0]} and {parts[1]})\nend\n'
        expected[name] = None
sh, qs = program.parse_program(src, 'filter_convention')
assert [q.qid for q in qs] == list(expected)
failed = 0
keys = soundness.keys(root/'bench/soundness.flk')
legacy = soundness.keys(root/'bench/soundness.flk', legacy_booleans=True)
for q in qs:
    row = program.run_question(q, sh)
    t = expected[q.qid]
    if t is None:
        ok = (row['status'] in ('INCONCLUSIVE', 'ERROR') and row['answer'] is None
              and not row.get('refuted') and 'engine fault' not in str(row.get('detail')))
        if q.qid in ('LogFilter', 'IndexFilter'):
            k = 'er49' if q.qid == 'LogFilter' else 'er56'
            ok = ok and keys[k].truth == 'REFUSE' and legacy[k].truth == int(k == 'er49')
    elif t == -1:
        ok = (row['status'] == 'ANSWERED' and row['level'] == 'BOUNDED'
              and run_tests.sound(dict(row, q='o1')) and 'o1' not in run_tests.GAPS)
    else:
        m = re.fullmatch(r'(\S+)(?: \(\+/- (\S+)\))?', row['answer'] or '')
        ok = row['status'] == 'ANSWERED' and bool(m)
        if ok:
            mid, rad = Fraction(m[1]), Fraction(m[2] or 0)
            ok = abs(mid - t) <= rad < Fraction(1, 10**8)
    print('ok' if ok else 'FAIL', q.qid, row['status'], row['answer'], row['level'], row.get('detail'))
    failed += not ok
sys.exit(int(bool(failed)))
