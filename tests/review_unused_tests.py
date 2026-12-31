"""A constant or unused find does not establish that the givens have a model."""
from pathlib import Path
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from quod import program, final_check

src = (Path(__file__).parent / 'review' / 'unused.flk').read_text(encoding='utf8')
expected = dict(T01=None, U21=None, EmptyCount='0', EmptyList='[]', Feasible='42',
                Hidden=None, RealOutside=None, RealInside='42', FalsePick=None,
                UsedViaLet='1', EmptyExists='false')
for i, start in enumerate((-7, 0, 4)):
    for suffix, offset, value in [('In', 2, '42'), ('Below', -1, None), ('Above', 4, None)]:
        name = f'V{i}{suffix}'
        src += f'\nquestion {name}\nvar k in {start}..{start+3}\ngiven k={start+offset}\nanswer 42\nend\n'
        expected[name] = value
shared, questions = program.parse_program(src, 'unused')
assert [q.qid for q in questions] == list(expected)
failed = 0
for q in questions:
    row = program.run_question(q, shared)
    want = expected[q.qid]
    if want is None:
        ok = (row['status'] == 'INCONCLUSIVE' and not row.get('refuted')
              and all(row.get(k) is None for k in ('answer', 'option', 'value'))
              and 'feasible' in row['detail'])
    else:
        ok = (row['status'] == 'ANSWERED' and row['answer'] == want
              and row['level'] in ('EXACT', 'EXHAUSTIVE', 'BOUNDED'))
    if q.qid in ('T01', 'U21'):
        # The final check must not confirm an injected constant on empty data.
        lib = program.stdlib()
        state, why = final_check.judge(q, shared, (lib.defs, lib.lets), dict(status='ANSWERED', answer='42'), time.time()+5)
        if state == 'confirmed':
            print('FAIL final check', q.qid, state, why)
            failed += 1
    failed += not ok
    print('ok' if ok else 'FAIL', q.qid, row['status'], row['answer'], row['level'], row.get('detail'))
sys.exit(int(bool(failed)))
