"""Medium findings E04 E07 E08 M04 X05 X06 of the audit at 81321db (M06 M07 in their own section below)."""
import json
import sys
from decimal import Decimal, getcontext
sys.path.insert(0, '.')
from quod import program
from quod.exactcore import check, real

getcontext().prec = 50
FAILED = []


def run(body):
    sh, qs = program.parse_program('question 1\n%s\nend\n' % body, 't')
    return program.run_question(qs[0], sh)


def expect(name, ok, got=''):
    print('%s %s' % ('PASS' if ok else 'FAIL', name), '' if ok else got)
    if not ok:
        FAILED.append(name)


def refused(r):
    return r.get('status') != 'ANSWERED'


def contains(r, v):
    mid, _, rad = str(r.get('answer')).partition('(+/-')
    mid, rad = Decimal(mid.strip()), Decimal(rad.strip(' )') or 0)
    return mid - rad <= v <= mid + rad


def replays(r):
    import copy
    try:
        return check.check_certificate(copy.deepcopy(r.certificate)) is True
    except Exception:
        return False


# E04: an odd root of a negative number keeps its value when another part needs interval mode
PI = Decimal('3.14159265358979323846264338327950288')
r = run('answer (-8)^(1/3)+pi')
expect('E04 (-8)^(1/3)+pi encloses pi-2', not refused(r) and contains(r, PI - 2), (r.get('status'), r.get('answer'), r.get('detail')))
r = run('answer [pi, 0^(1/2)]')
expect('E04 [pi, 0^(1/2)] answered', not refused(r), (r.get('status'), r.get('detail')))
r = run('answer (-8)^(1/3)')
expect('E04 control (-8)^(1/3) = -2', r.get('answer') == '-2', r.get('answer'))
# E07: and, or, not take truth values only
for body in ('answer 0 and true', 'answer 1 or false', 'answer not 0', 'answer true and 2'):
    r = run(body)
    expect('E07 %s refused' % body, refused(r), (r.get('status'), r.get('answer')))
expect('E07 control true and false', run('answer true and false').get('answer') == 'false')
# E08: `integer` does not accept a truth value
for v in ('true', 'false'):
    r = run('answer %s\ninteger' % v)
    expect('E08 %s with integer refused' % v, refused(r), (r.get('status'), r.get('answer')))
expect('E08 control 6/3 with integer', run('answer 6/3\ninteger').get('answer') == '2')
# M04: a multi-reading pick carries its own number of options
import mcp_claim  # noqa: E402
import mcp_server  # noqa: E402
prog = 'question m\nreading A: pick OPT^2 = 25\nreading B: pick OPT^3 = 125\noptions 1 | 2 | 3 | 4 | 5\nend\n'
res = mcp_server.verify_answer(program=prog, question_id='m', claimed='5')
res = json.loads(res) if isinstance(res, str) else res
expect('M04 five-option two-reading pick: claim 5 proved', 'CORRECT' in json.dumps(res) and 'CANNOT' not in json.dumps(res), str(res)[:200])
prog2 = 'question m\nreading A: pick OPT^2 = 25\nreading B: pick OPT^3 = 125\noptions 1 | 5\nend\n'
res = mcp_server.verify_answer(program=prog2, question_id='m', claimed='4')
res = json.loads(res) if isinstance(res, str) else res
expect('M04 a nonexistent option 4 of 2 is not proved wrong', 'PROVED WRONG' not in json.dumps(res), str(res)[:200])
# X05: a repeated root replays
for p in ([1, -2, 1], [-1, 3, -3, 1]):
    expect('X05 isolate_real_roots %s replays' % p, replays(real.isolate_real_roots(p)))
expect('X05 control x - 1', replays(real.isolate_real_roots([-1, 1])))
# X06: a nonzero constant has 0 real roots, and that replays
for p in ([7], [-3]):
    for m in (False, True):
        expect('X06 count_real_roots %s multiplicity=%s replays' % (p, m), replays(real.count_real_roots(p, multiplicity=m)))
expect('X06 control 7 + x', replays(real.count_real_roots([7, 1])))
# P02: two options tables in one question are refused, never one silently dropped
r = run('answer count(p for p in permutations(1..5) if together(p,[1,2]))\noptions 48 | 10\noptions 10 | 48')
expect('P02 a second options table is refused', r.get('status') != 'ANSWERED', (r.get('status'), r.get('option')))
r = run('answer count(p for p in permutations(1..5) if together(p,[1,2]))\noptions 48 | 10')
expect('P02 control: one table gives option 1', r.get('option') == 1, r.get('option'))
# X08: box isolation of a nonzero constant is the empty list, and replays
from quod.exactcore import cplx  # noqa: E402
r = cplx.isolate_roots_in_box([7], (-1, 1, -1, 1))
expect('X08 a constant has no root in a box', getattr(r, 'status', None) == 'EXACT' and r.value == [] and replays(r), getattr(r, 'status', r))
r = cplx.isolate_roots_in_box([0], (-1, 1, -1, 1))
expect('X08 control: the zero polynomial is refused', getattr(r, 'status', None) != 'EXACT', getattr(r, 'status', r))
# B02: the regression scorer counts an unanswered key (None) as no key, not as a wrong answer
sys.path.insert(0, 'bench')
import regress  # noqa: E402
expect('B02 regress has a mark function', hasattr(regress, 'mark'))
if hasattr(regress, 'mark'):
    A = {'status': 'ANSWERED', 'answer': '5'}
    expect('B02 no key gives 0, not wrong', regress.mark(A, None) == 0, regress.mark(A, None))
    expect('B02 right and wrong', regress.mark(A, '5') == 4 and regress.mark(A, '6') == -1)
# G1 (branch review): a limit side other than 1 or -1 is refused
for side in ('2', '0', '1/2'):
    r = run('answer limit(x,x,0,%s)' % side)
    expect('G1 limit side %s refused' % side, refused(r), (r.get('status'), r.get('answer')))
expect('G1 control: side 1', float(str(run('answer limit(abs(x)/x,x,0,1)').get('answer')).split()[0]) == 1)  # 1, as an enclosure or exactly
# G3 (branch review): the scorer judges truth values, lists and unreadable answers, never by an empty number match
sys.path.insert(0, 'bench')
import soundness  # noqa: E402
for a, b, ok in (('true', 'false', False), ('false', 'false', True), ('1', '[1]', False), ('[1]', '[1]', True), ('foo', 'bar', False),
                 ('1', '1/0', False), ('[1, 2]', '[1, 2]', True), ('2', '2', True)):
    try:
        got = soundness.verdict(a, dict(status='ANSWERED', level='EXACT', answer=b)) == 'right'
    except Exception as e:
        got = repr(e)
    expect('G3 scorer %s against %s' % (a, b), got is ok, got)
# M06: a claim with a line break in its expression exports and replays; an altered claim is still rejected
import os, subprocess, tempfile  # noqa: E401,E402
with tempfile.TemporaryDirectory() as d:
    cj, out = os.path.join(d, 'claim.json'), os.path.join(d, 'out')
    json.dump({"claim": "roots", "poly": "(x-1)^2*(x+\n1)", "a": "-1", "b": "1", "count": 2}, open(cj, 'w'))
    e = subprocess.run([sys.executable, '-I', '-B', 'tools/certify_claim.py', cj, out], capture_output=True, text=True)
    r = subprocess.run([sys.executable, '-I', '-B', os.path.join(out, 'replay.py')], capture_output=True, text=True) if e.returncode == 0 else e
    expect('M06 a multiline claim exports and replays', e.returncode == 0 and r.returncode == 0, (e.stderr or r.stdout + r.stderr)[-200:])
    if e.returncode == 0:
        md = os.path.join(out, 'CLAIM.md')
        open(md, 'w').write(open(md).read().replace('-1', '-2', 1))
        r = subprocess.run([sys.executable, '-I', '-B', os.path.join(out, 'replay.py')], capture_output=True, text=True)
        expect('M06 an altered claim text is rejected', r.returncode != 0, r.stdout[-200:])
print('%d failed: %s' % (len(FAILED), ', '.join(FAILED)))
sys.exit(1 if FAILED else 0)
