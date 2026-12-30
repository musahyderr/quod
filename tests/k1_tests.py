"""Quod's claim certificates replayed by the independent checker K1 (kernel/k1/kernel.py, written without
Quod's source). Each certificate is checked as Quod writes it, and again damaged: a damaged one must be rejected.

  python -I -B tests/k1_tests.py            (K1_KERNEL=path/to/kernel.py to use another copy)
"""
import hashlib
import json
import os
import subprocess
import sys
import tempfile
from fractions import Fraction

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from quod import program  # noqa: E402

KERNEL = os.environ.get('K1_KERNEL', os.path.join(ROOT, 'kernel', 'k1', 'kernel.py'))
FAILED = []


def expect(name, cond, got=None):
    print('%s %s' % ('PASS' if cond else 'FAIL', name), '' if cond else got)
    if not cond:
        FAILED.append(name)


def run(*lines):
    shared, qs = program.parse_program('question 1\n' + '\n'.join(lines) + '\nanswer t\nend\n', 't.flk')
    return program.run_question(qs[0], shared)


def k1(query, proof):
    """K1's verdict line for a query line and a proof line"""
    with tempfile.TemporaryDirectory() as d:
        qp, pp = os.path.join(d, 'q.json'), os.path.join(d, 'p.jsonl')
        with open(qp, 'w', encoding='utf-8') as f:
            f.write(query + '\n')
        with open(pp, 'w', encoding='utf-8') as f:
            f.write(proof + '\n')
        r = subprocess.run([sys.executable, '-I', '-B', '-X', 'utf8', KERNEL, qp, pp], capture_output=True, text=True, timeout=600)
    return r.stdout.strip() or r.stderr.strip()[-300:]


def q(x):
    return Fraction(x) if isinstance(x, int) else Fraction(*map(int, x.split('/')))


def uniquely_covering(boxes):
    """the index of an interval [a, b] (one unknown) holding a point that no other interval holds, and that point"""
    spans = [(q(a), q(b)) for a, b in boxes]
    for i, (a, b) in enumerate(spans):
        for x in (a, b, (a + b) / 2):
            if not any(c <= x <= d for j, (c, d) in enumerate(spans) if j != i):
                return i, x
    return None, None


if not os.path.exists(KERNEL):
    print('FAIL K1 not found at %s (set K1_KERNEL)' % KERNEL)
    sys.exit(1)
print('K1 kernel.py SHA256', hashlib.sha256(open(KERNEL, 'rb').read()).hexdigest())

# 1. C18: no x in [-1, 1] has x^4 - 2x^2 + 2 = 0 ((x^2 - 1)^2 + 1 >= 1): FALSE by a cover of the domain
r = run('var x in [-1, 1]', 'find t = exists x^4 - 2x^2 + 2 = 0')
expect('C18 answered false', r.get('answer') == 'false', r)
cert = r.get('k1')
expect('C18 has a certificate', cert is not None, r.get('k1_unsupported'))
if cert:
    expect('C18 query is exactly the claim asked (some x in [-1, 1]: 2 - 2x^2 + x^4 = 0)',
           cert['query'] == '["claim","some",[[-1,1]],[[2,[0]],[-2,[2]],[1,[4]]],"="]', cert['query'])
    v = k1(cert['query'], cert['proof'])
    expect('C18 certificate accepted by K1', v.startswith('ACCEPT'), v)
    proof = json.loads(cert['proof'])
    boxes = [b[0] for b in proof['inputs'][1][1]]
    i, x = uniquely_covering(boxes)
    expect('C18 has a box covering a point no other box covers', i is not None, boxes)
    if i is not None:
        proof['inputs'][1][1].pop(i)
        v = k1(cert['query'], json.dumps(proof, separators=(',', ':')))
        expect('C18 with that box removed (x = %s uncovered) rejected by K1' % x, v.startswith('REJECT') and 'uncovered' in v, v)
    proof = json.loads(cert['proof'])
    proof['result'] = 'TRUE'
    v = k1(cert['query'], json.dumps(proof, separators=(',', ':')))
    expect('C18 with the verdict flipped rejected by K1', v.startswith('REJECT'), v)

# 2. a counterexample: x^2 <= 4 fails at x = -3 on [-3, 3]
r = run('var x in [-3, 3]', 'find t = forall x^2 <= 4')
cert = r.get('k1')
expect('x^2 <= 4 answered false with a certificate', r.get('answer') == 'false' and cert is not None, r)
if cert:
    v = k1(cert['query'], cert['proof'])
    expect('counterexample certificate accepted by K1', v.startswith('ACCEPT'), v)
    proof = json.loads(cert['proof'])
    proof['inputs'][1][1] = [0]  # at x = 0 the claim holds: no counterexample
    v = k1(cert['query'], json.dumps(proof, separators=(',', ':')))
    expect('a witness where the claim holds is rejected by K1', v.startswith('REJECT'), v)

# 3. a true claim over two unknowns, by a cover: x^2 + y^2 + 1 > 0
r = run('var x in [-2, 2]', 'var y in [-1, 3]', 'find t = forall x^2 + y^2 + 1 > 0')
cert = r.get('k1')
expect('x^2 + y^2 + 1 > 0 answered true with a certificate', r.get('answer') == 'true' and cert is not None, r)
if cert:
    v = k1(cert['query'], cert['proof'])
    expect('two-unknown cover accepted by K1', v.startswith('ACCEPT'), v)

# 4. what the format cannot express gets no certificate (never a partial one)
for name, lines in (('a quotient', ['var x in [0, 3]', 'find t = forall x/(1 + x) < 3/4']),
                    ('an open interval', ['var x in (0, 1)', 'find t = exists x^2 = 1/4']),
                    ('an irrational end', ['var x in [0, pi]', 'find t = forall x^2 + 1 > 0'])):
    r = run(*lines)
    expect('no certificate with %s' % name, 'k1' not in r and r.get('k1_unsupported'), r.get('k1_unsupported'))

# 5. claims with givens (claim_given, base reason; approved by Musa 27 December). Until K1 has the rule it answers OPEN,
# which is reported, not failed; once it has it, every certificate must be accepted and every damaged one rejected.
def k1_given(name, query, proof, want_accept):
    v = k1(query, proof)
    if v.startswith('OPEN') and 'unlisted' in v:
        print('NOTE %s: K1 has no claim_given rule yet (%s)' % (name, v))
        return
    expect(name, v.startswith('ACCEPT') if want_accept else v.startswith('REJECT'), v)


SPEC = {  # ChatGPT's examples A-D: the evidence her spec writes for them
    'A': (['var x in [-1, 1]', 'given x >= 1/2', 'find t = exists x <= -1/2'], 'false',
          ['cover', [[[[-1, 0]], ['impossible', 1]], [[[0, 1]], ['impossible', 2]]]]),
    'B': (['var x in [-1, 1]', 'given x >= 0', 'find t = forall x > 0'], 'false', ['witness', [0]]),
    'C': (['var x in [-1, 1]', 'given x > 0', 'given x^2 <= 1/4', 'find t = exists 2x = 1'], 'true', ['witness', ['1/2']]),
    'D': (['var x in [-1, 1]', 'given x > 0', 'find t = forall x >= -1/2'], 'true',
          ['cover', [[[[-1, 0]], ['impossible', 1]], [[[0, 1]], ['impossible', 2]]]]),
}
for k, (lines, want, evidence) in SPEC.items():
    r = run(*lines)
    cert = r.get('k1')
    expect('example %s answered %s with a claim_given certificate' % (k, want), r.get('answer') == want and cert is not None
           and json.loads(cert['query'])[0] == 'claim_given', (r.get('answer'), r.get('k1_unsupported')))
    if not cert:
        continue
    proof = json.loads(cert['proof'])
    expect('example %s evidence is the one in the spec' % k, proof['inputs'][1] == evidence, proof['inputs'][1])
    k1_given('example %s accepted by K1' % k, cert['query'], cert['proof'], True)
    bad = json.loads(cert['proof'])
    if evidence[0] == 'cover':
        for e in bad['inputs'][1][1]:
            e[1][1] = 3 - e[1][1]  # swap the two reasons
        k1_given('example %s with its reasons swapped rejected by K1' % k, cert['query'], json.dumps(bad), False)
    elif k == 'B':
        bad['inputs'][1][1] = [-1]  # the goal fails at -1, but the given does not hold there
        k1_given('example B with the witness -1 (given false there) rejected by K1', cert['query'], json.dumps(bad), False)

# a given the exporter cannot express gives no certificate, even when the claim is decided
r = run('var x in [0, 3]', 'given 1/(1 + x) > 0', 'find t = forall x >= 0')
expect('a quotient in a given: no certificate', 'k1' not in r and r.get('k1_unsupported'), r.get('k1_unsupported'))

# M07 (audit 81321db): without givens every cover box must also pass K1's own bound, splitting a box when needed
for goal in ('(1-x)^2+1/2>0', 'x^2-x+1>0'):
    r = run('var x in [0, 1]', 'find t = forall ' + goal)
    cert = r.get('k1')
    expect('M07 forall %s answered true' % goal, r.get('answer') == 'true', r)
    if cert:
        v = k1(cert['query'], cert['proof'])
        expect('M07 forall %s certificate accepted by K1' % goal, v.startswith('ACCEPT'), v)

print('%d failed: %s' % (len(FAILED), ', '.join(FAILED)))
sys.exit(1 if FAILED else 0)
