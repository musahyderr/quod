"""A cases guard must make sense before an identity proof uses it."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from quod import program


def variants():
    for i, a in enumerate((-3, 0, 2)):
        test = f'0/(x-({a}))=0' if i != 1 else '0=0/x'
        # The pole is inside the first open interval and outside the second.
        for prefix, lo in [('P', a-1), ('V', a)]:
            yield f'{prefix}{i}', f'identity(cases({test},7,8),7,x,{lo},{a+1})', prefix == 'V'
    yield 'Unused', 'identity(cases(x^2+1>0,1,cases(0/x=0,2,3)),1,x)', True


src = (Path(__file__).parent / 'review' / 'partial_identity.flk').read_text(encoding='utf8')
prove = dict(R04=False, R10=False, R14=True)
for name, expr, valid in variants():
    src += f'\nquestion {name}\nanswer {expr}\nend\n'
    prove[name] = valid
shared, questions = program.parse_program(src, 'partial_identity')
assert [q.qid for q in questions] == list(prove)
failed = 0
for q in questions:
    r = program.run_question(q, shared)
    if prove[q.qid]:
        ok = r['status'] == 'ANSWERED' and r['answer'] == 'true' and r['level'] == 'EXACT'
    else:
        ok = r['status'] == 'INCONCLUSIVE' and 'denominator' in r['detail'] and r['answer'] is None
    failed += not ok
    print('ok' if ok else 'FAIL', q.qid, r['status'], r['answer'], r['level'], r.get('detail'))
sys.exit(int(bool(failed)))
