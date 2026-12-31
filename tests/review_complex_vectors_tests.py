from fractions import Fraction as Q
from pathlib import Path
import sys

root = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(root), str(root / 'bench')]
from flint import arb, ctx
from quod import program
from strict_score import Key, verdict

with ctx.workprec(180):
    rt2, rt3 = arb(2).sqrt(), arb(3).sqrt()
    imag = -rt2 / 3
src = (root / 'tests/review/complex_vectors.flk').read_text(encoding='utf8')
expected = dict(V4001=5, V4002=5, V4003='true', V4004=rt2, V4005=rt2,
                V4015=Q(1, 3), V4016=Q(1, 3), V4023=Q(-1, 3),
                V4024=None, V4025=None, V4026=14, V5010=1,
                NullPair=rt2, BothComplex=[Q(1, 2), 0], Perpendicular=0,
                ZeroDirection=None, ShortDirection=None, Irrational=rt3,
                IrrationalProj=imag, IrrationalDot=None, RealProduct=[1, 1], LinearProduct=-1)
for k in (-4, -1, 1, 3):
    # <[1,ki],[0,1]> = -ki. Scaling the direction by i preserves its line.
    name = 'Scale' + ('N' if k < 0 else 'P') + str(abs(k))
    src += f'\nquestion {name}\nanswer im(proj([0,1],i*[1,({k})*i])[0])\nend\n'
    expected[name] = Q(-k, 1 + k*k)

shared, questions = program.parse_program(src, 'complex_vectors.flk')
assert [q.qid for q in questions] == list(expected)
failed = 0
for q in questions:
    row = program.run_question(q, shared)
    truth = expected[q.qid]
    if truth is None:
        ok = row['status'] == 'INCONCLUSIVE' and row['answer'] is None
        if q.qid in ('V4024', 'V4025', 'IrrationalDot'):
            message = row.get('detail', '').lower()
            ok = ok and all(word in message for word in ('dot', 'real', 'complex'))
    else:
        ok = row['status'] == 'ANSWERED' and verdict(Key(truth), row) == 'right'
    if q.qid in ('V4001', 'V4002', 'V4003', 'V4023', 'V4026', 'BothComplex', 'LinearProduct'):
        ok = ok and row['level'] == 'EXACT'
    print('ok' if ok else 'FAIL', q.qid, row['status'], row['answer'], row['level'], row.get('detail'))
    failed += not ok

sys.exit(int(bool(failed)))
