"""K2 mathematical envelope, modular powers and polynomial periods."""
import copy
import json
import random
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from experimental.k2 import k2
from quod import program, plan


def make(expr, value, extra=''):
    src = f'question example\nanswer {expr}\n{extra}\nend\n'
    s, (q,) = program.parse_program(src)
    row = plan.attempt(q, s)
    assert row and row['value'] == str(value), (expr, value, row)
    checked, = k2.replay(src, json.dumps(row))
    assert checked.get('value', checked['answer']) == str(value)
    return src, row


def refused(src, row):
    try:
        k2.replay(src, json.dumps(row))
    except k2.Rejected:
        return True
    return False


def check():
    block = 'count(p for p in permutations(1..6) if together(p,[1,2]))'
    total = 'sum(j for j in 1..1500)'
    got = []
    for source, row in (make(total, 1125750), make(block, 240)):
        for k, v in [('options',['3']), ('option_values',['3']), ('elimination',0),
                     ('refuted',True), ('interpretation_verified',True), ('witness',{'j':'0'})]:
            if not refused(source, dict(row, **{k:v})):
                got.append((row['value'],k))
    # The one-row scalar helper must not rely on its batch caller for scope checks.
    source, single = make(total, 1125750)
    pair, = k2.parse(source)
    assert k2.verify(pair, single)['answer'] == '1125750'
    for field, val in [('k1', {}), ('elimination', True), ('refuted', True),
                       ('interpretation_verified', True), ('block_receipt', {})]:
        try:
            k2.verify(pair, dict(single, **{field: val}))
        except k2.Rejected:
            continue
        got.append(('single', field))
    source, row = make(block, 240, 'options 120 | 240 | 480')
    assert row['option'] == 2 and row['answer'] == '2'
    assert refused(source, dict(row, option_values=['120','999','480']))
    assert refused(source, dict(row, option=True))
    assert not got, got
    print('PASS 4 legitimate calls and 19 conflicting result envelopes')


def cycles():
    # Every allowed modulus, including 1. Negative bases, fixed points, transients,
    # composite moduli, long cycles and large starts. Oracle computes every term.
    rng = random.Random(804029)
    for m in range(1, 257):
        base = rng.choice([-6, -1, 0, 1, 2, 6, rng.randint(-800,800)])
        lo = rng.choice([1, 2, 7, 10**20+3])
        hi = lo + 2500
        v = sum(pow(base,k,m) for k in range(lo, hi+1))
        source, row = make(f'sum(mod(({base})^j,{m}) for j in {lo}..{hi})', v)
        step, = row['finite_receipt']['steps']
        assert step[0] == 'orbit'
        bad = copy.deepcopy(row)
        bad['finite_receipt']['steps'][0][1] += 1
        assert refused(source, bad)
        bad = copy.deepcopy(row)
        bad['finite_receipt']['steps'][0][2] *= 2
        assert refused(source, bad)
        d = rng.randrange(2,13)
        l = rng.randint(-2000,100)
        value = sum((base*j**d - 2*j + 41) % m for j in range(l,l+2501))
        source,row = make(f'sum(mod(({base})*j^{d}-2*j+41,{m}) for j in {l}..{l+2500})',value)
        assert row['finite_receipt']['steps'] == [['residues',m]]
        row['finite_receipt']['steps'][0][1] += 1
        assert refused(source, row)
    print('PASS 512 sums vs direct enumeration and 768 rejected damages across all 256 moduli')


if __name__ == '__main__':
    cycles()
    check()
