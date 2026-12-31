"""The search box may contain points the question excludes."""
from fractions import Fraction
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from quod import program

src = (Path(__file__).parent / 'review' / 'endpoints.flk').read_text(encoding='utf8')
want = dict(T02='false', T03='false', ThinOpen='42')
for i, (a, b) in enumerate([(1, 3), (-2, 3), (1, 10), (-1, 10)]):
    x = f'({a}/{b})'
    for side, domain, op in [('Lo', f'({x},2]', '>'), ('Hi', f'[-2,{x})', '<')]:
        for tag, condition, truth in [('Out', f'exists x={x}', 'false'),
                                       ('All', f'forall x{op}{x}', 'true'),
                                       ('In', f'exists x={x}', 'true')]:
            name = f'{side}{tag}{i}'
            spec = domain if tag != 'In' else domain.replace('(', '[', 1) if side == 'Lo' else domain[:-1]+']'
            src += f'\nquestion {name}\nvar x in {spec}\nfind t = {condition}\nanswer t\nend\n'
            want[name] = truth
for i, (domain, outside, inside) in enumerate([
        ('[sqrt(2),2]', 1, 2), ('[-2,-sqrt(2)]', -1, -2),
        ('[pi,5]', 3, 4), ('[-5,-pi]', -3, -4)]):
    for tag, x, truth in [('Bad', outside, 'false'), ('Good', inside, 'true')]:
        name = f'Finite{tag}{i}'
        src += f'\nquestion {name}\nvar x in {domain}\nfind t = exists x={x}\nanswer t\nend\n'
        want[name] = truth

shared, questions = program.parse_program(src, 'endpoints')
assert [q.qid for q in questions] == list(want)
failed = 0
for q in questions:
    r = program.run_question(q, shared)
    ok = (r['status'] == 'ANSWERED' and r['answer'] == want[q.qid]
          and r['level'] in ('EXACT', 'BOUNDED'))
    if q.qid.startswith('FiniteGood'):
        ok = ok and r['level'] == 'BOUNDED'
    if r['answer'] == 'false' and 'exists' == q.finds[0][1]:
        ok = ok and 'witness' not in r
    if q.qid.startswith(('LoIn','HiIn')):
        i = int(q.qid[-1])
        a, b = [(1,3),(-2,3),(1,10),(-1,10)][i]
        ok = ok and r.get('witness', {}).get('x') == str(Fraction(a,b))
    failed += not ok
    print('ok' if ok else 'FAIL', q.qid, r['status'], r['answer'], r['level'], r.get('witness'), r.get('detail'))
sys.exit(int(bool(failed)))
