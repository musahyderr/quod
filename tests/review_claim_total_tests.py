"""A witness decides truth only after accounting for the predicate's domain."""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from quod import program

src = (Path(__file__).parent / 'review/claim_total.flk').read_text(encoding='utf8')
want = dict(T17=None, U08=None, Excluded='true', Gap='false', Log=None,
            Counter=None, Domain='false', Tail=None, Mixed=None)
for j, n in enumerate([-5, 1, 4, 19]):
    for label, predicate in [('Some', '<0'), ('All', '>0'), ('Safe', '<0')]:
        key = label + str(j)
        kind = 'forall' if label == 'All' else 'exists'
        guard = f'given k != {n}\n' if label == 'Safe' else ''
        src += f'\nquestion {key}\nvar k in {n-2}..{n+1}\n{guard}find t = {kind} 1/(k-({n})){predicate}\nanswer t\nend\n'
        want[key] = 'true' if guard else None
sh, qs = program.parse_program(src, 'claim_total')
assert [q.qid for q in qs] == list(want)
failed = 0
for q in qs:
    row = program.run_question(q, sh)
    t = want[q.qid]
    if t is None:
        ok = (row['answer'] is None and not row.get('refuted') and not row.get('witness')
              and not row.get('k1') and row['status'] in ('ERROR', 'INCONCLUSIVE')
              and any(s in (row.get('detail') or '') for s in ('no value', 'defined', 'domain')))
    else:
        ok = row['status'] == 'ANSWERED' and row['answer'] == t and bool(row.get('witness')) and row['level'] != 'TESTED'
    print('ok' if ok else 'FAIL', q.qid, row['status'], row['answer'], row['level'], row.get('detail'))
    failed += not ok
sys.exit(int(bool(failed)))
