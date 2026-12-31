"""Every result says separately how far it can be trusted (field `trust`), and TESTED never reads as proved.

trust is one of: 'proved, independently confirmed' | 'proved by the engine only' |
'sampled, not proved' | 'abstained'. Answered rows carry exactly one `confirmed` label;
unanswered rows carry none."""
import json, os, subprocess, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from quod.final_check import label, trust

ELIM = 'chosen by elimination: the other options are proved wrong, this one is not proved; assumes exactly one option is right'
TRUST = {'proved, independently confirmed', 'proved by the engine only', 'sampled, not proved', 'abstained', ELIM}


def unit():
    bad = []
    t = {'status': 'ANSWERED', 'level': 'TESTED', 'confirmed': 'independent', 'final': 'confirmed'}
    if 'not proved' not in (label(t) or ''):
        bad.append('a TESTED, independently re-checked label must say not proved: %r' % label(t))
    if trust(t) != 'sampled, not proved':
        bad.append('TESTED independent -> %r' % trust(t))
    e = {'status': 'ANSWERED', 'level': 'EXACT', 'confirmed': 'independent', 'final': 'confirmed'}
    if trust(e) != 'proved, independently confirmed':
        bad.append('EXACT independent -> %r' % trust(e))
    o = {'status': 'ANSWERED', 'level': 'BOUNDED', 'confirmed': 'engine-only', 'final': 'not re-checked: limit'}
    if trust(o) != 'proved by the engine only':
        bad.append('BOUNDED engine-only -> %r' % trust(o))
    u = {'status': 'INCONCLUSIVE', 'level': 'EXACT'}
    if trust(u) != 'abstained' or label(u) is not None:
        bad.append('unanswered -> %r %r' % (trust(u), label(u)))
    return bad


def smoke():
    py = sys.executable
    p = subprocess.run([py, '-I', '-B', os.path.join(ROOT, 'run.py'), os.path.join(ROOT, 'tests', 'smoke.flk')],
                       capture_output=True, text=True, cwd=ROOT)
    return checked_output(p, ['s%d' % k for k in range(1, 16)])[1]


def checked_output(p, ids):
    from pathlib import Path
    sys.path.insert(0, str(Path(ROOT) / 'bench'))
    from strict_score import coverage
    try:
        rows = [json.loads(l) for l in p.stdout.splitlines()]
        coverage(ids, rows, p.returncode)
    except ValueError as ex:
        return [], [str(ex)]
    return rows, check_rows(rows)


def check_rows(rows):
    bad = []
    for r in rows:
        answered = r.get('status') == 'ANSWERED'
        if r.get('trust') not in TRUST:
            bad.append('%s: trust %r' % (r.get('q'), r.get('trust')))
        if answered and r.get('confirmed') not in ('independent', 'engine-only'):
            bad.append('%s: answered without one confirmed label' % r.get('q'))
        if not answered and not r.get('refuted') and r.get('confirmed'):
            bad.append('%s: unanswered row carries confirmed=%r' % (r.get('q'), r.get('confirmed')))
        if r.get('level') == 'TESTED' and answered and r.get('trust') != 'sampled, not proved':
            bad.append('%s: TESTED but trust %r' % (r.get('q'), r.get('trust')))
        if not answered and not r.get('refuted') and r.get('trust') != 'abstained':
            bad.append('%s: unanswered but trust %r' % (r.get('q'), r.get('trust')))
    return bad


def elimination():
    """An option chosen only because every other option is proved wrong must say so, not 'proved'."""
    py = sys.executable
    p = subprocess.run([py, '-I', '-B', os.path.join(ROOT, 'run.py'), os.path.join(ROOT, 'tests', 'data', 'elimination.flk')],
                       capture_output=True, text=True, cwd=ROOT)
    rows, bad = checked_output(p, ['e1', 'e2'])
    for r in rows:
        if r.get('status') == 'ANSWERED' and (r.get('trust') != ELIM or not r.get('elimination')):
            bad.append('%s: elimination not marked (trust %r)' % (r['q'], r.get('trust')))
        if r.get('status') == 'ANSWERED' and 'elimination' not in (r.get('label') or ''):
            bad.append('%s: label does not say elimination: %r' % (r['q'], r.get('label')))
    import mcp_claim, mcp_server
    for r in rows:
        if r.get('status') == 'ANSWERED':
            if mcp_claim.judge(r, r['option'])[0] == mcp_claim.CORRECT:
                bad.append('%s: verify_answer says PROVED CORRECT for an elimination choice' % r['q'])
            other = 1 if r['option'] != 1 else 2
            if mcp_claim.judge(r, other)[0] != mcp_claim.WRONG:
                bad.append('%s: a proved-wrong other option is not PROVED WRONG' % r['q'])
            if mcp_server.verdict(r).startswith('PROVED'):
                bad.append('%s: check_flk verdict says proved: %r' % (r['q'], mcp_server.verdict(r)))
    if len(rows) != 2:
        bad.append('elimination.flk: %d rows' % len(rows))
    return bad


if __name__ == '__main__':
    bad = unit() + smoke() + elimination()
    for b in bad:
        print('FAIL', b)
    print('labels: %d problems' % len(bad))
    sys.exit(1 if bad else 0)
