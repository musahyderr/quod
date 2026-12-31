"""A binder may only account for clipping in its own evaluation."""
from fractions import Fraction
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from quod import program


src = (Path(__file__).parent / 'review' / 'binder_scope.flk').read_text(encoding='utf8')
expect = dict(T13=None, Nested=None, Before=None, After=None, Numeric=None,
              Valid='true', Unused='true', Vector=None, Endpoint=None, Twice='true',
              Slope=0, Joint=0, Peak=Fraction(1, 2), PeakSibling=None, SlopeSibling=None)
for i, (a, b) in enumerate([(-3, -1), (0, 1), (1, 4)]):
    integral = f'(integral(1,t,{a},{b}) > 0)'
    for prefix, argument in [('Bad', f'{i+1}*pi-{i+1}*pi'), ('Good', '1')]:
        name = f'{prefix}{i}'
        clauses = [f'(ln({argument}) < {i+1})', integral]
        src += f'\nquestion {name}\nanswer ' + ' and '.join(clauses[::-1] if i % 2 else clauses) + '\nend\n'
        expect[name] = None if prefix == 'Bad' else 'true'

shared, questions = program.parse_program(src, 'binder_scope')
assert [q.qid for q in questions] == list(expect)
failed = 0
for q in questions:
    r = program.run_question(q, shared)
    if expect[q.qid] is None:
        ok = r['status'] == 'INCONCLUSIVE' and 'domain' in r['detail'] and r['answer'] is None
    elif expect[q.qid] != 'true':
        m = re.fullmatch(r'(\S+) \(\+/- (\S+)\)', r['answer'] or '')
        ok = (r['status'] == 'ANSWERED' and r['level'] == 'TESTED' and bool(m)
              and abs(Fraction(m[1])-expect[q.qid]) <= Fraction(m[2]) <= Fraction(1, 10**9))
    else:
        ok = r['status'] == 'ANSWERED' and r['answer'] == 'true' and r['level'] == 'BOUNDED'
    failed += not ok
    print('ok' if ok else 'FAIL', q.qid, r['status'], r['answer'], r['level'], r.get('detail'))
sys.exit(int(bool(failed)))
