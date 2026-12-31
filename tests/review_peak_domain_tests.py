"""A simplified extremum needs a witness in the original objective domain."""
from fractions import Fraction
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from quod import program

src = (Path(__file__).parent / 'review/peak_domain.flk').read_text(encoding='utf8')
want = dict(P05=None, P22=None, P23=4, P25=0, P11=None, Infimum=2,
            OtherHole=2, OtherMany=4, Alias=None, ClosedPi=1, OpenPi=None, ReversedPi=1)
for j, a in enumerate([1, 2, 3]):
    for label, kind, sign, cut in [('Missing', 'min', 1, a), ('Upper', 'max', -1, a),
                                    ('Valid', 'min', 1, -a)]:
        name = label + str(j)
        src += f'\nquestion {name}\nvar x in (0,inf)\nfind m = {kind} {sign}*(x+{a*a}/x) + 0/(x-({cut}))\nanswer m\nend\n'
        want[name] = None if cut == a else 2*a
sh, qs = program.parse_program(src, 'peak_domain')
assert [q.qid for q in qs] == list(want)
failed = 0
for q in qs:
    row = program.run_question(q, sh)
    target = want[q.qid]
    if target is None:
        ok = (row['status'] == 'INCONCLUSIVE' and row['answer'] is None and not row.get('refuted')
              and not row.get('witness') and 'up to -inf' not in (row.get('detail') or '')
              and 'up to inf' not in (row.get('detail') or '') and any(s in (row.get('detail') or '')
                                                 for s in ('reached', 'attain', 'undefined')))
    else:
        m = re.fullmatch(r'(\S+)(?: \(\+/- (\S+)\))?', row['answer'] or '')
        ok = row['status'] == 'ANSWERED' and row['level'] in ('EXACT', 'BOUNDED') and bool(m)
        if ok:
            mid, radius = Fraction(m[1]), Fraction(m[2] or '0')
            ok = abs(mid-target) <= radius < Fraction(1, 10**7)
    print('ok' if ok else 'FAIL', q.qid, row['status'], row['answer'], row['level'], row.get('detail'), flush=True)
    failed += not ok
sys.exit(int(bool(failed)))
