"""The selected position and the selected mathematical value must agree."""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from quod import program, final_check

src = (Path(__file__).parent / 'review/reading_pick.flk').read_text(encoding='utf8')
want = dict(T15=None, Same=(1, '2'), Position=None, Local=None, Close=None, Second=(2, '4'))
for i, n in enumerate([-17, 0, 5, 10**28]):
    for label, offset in [('Disagree', 1), ('Agree', 0)]:
        name = label + str(i)
        src += f'\nquestion {name}\nreading A: options {n+3} | {n}\nreading B: options {n+7} | {n+offset}\npick OPT < {n+2}\nend\n'
        want[name] = None if offset else (2, str(n))
shared, qs = program.parse_program(src, 'reading_pick')
assert [q.qid for q in qs] == list(want)
failed = 0
for q in qs:
    row = program.run_question(q, shared)
    t = want[q.qid]
    if t is None:
        ok = (row['status'] == 'INCONCLUSIVE' and row['answer'] is None and not row.get('refuted')
              and all(x['status'] == 'ANSWERED' for x in row.get('readings', [])) and len(row.get('readings', [])) == 2)
    else:
        k, value = t
        ok = (row['status'] == 'ANSWERED' and row['option'] == k and row['answer'] == str(k)
              and row['level'] == 'EXACT' and all(x.get('options', [])[k-1:k] == [value] for x in row['readings']))
    print('ok' if ok else 'FAIL', q.qid, row['status'], row['answer'], row['level'], row.get('detail'))
    failed += not ok
sys.exit(int(bool(failed)))
