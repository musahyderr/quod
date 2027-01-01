"""Optional isolated K1 replay. Nothing here changes the solver or final_check verdict."""
import json
import subprocess
import sys

from . import k1bind, k1status
from .sandbox import Job

# The child loads only bytes matching the pin, after Job assignment. A waiting
# process reads exactly one pair of strings, verifies it and exits. No temp
# files live across requests and EOF before a request also ends the process.
_START = """import sys
stream = sys.stdin.buffer
if stream.read(1) != b'g': sys.exit(2)
import hashlib, json, os
path, digest = sys.argv[1:]
with open(path, 'rb') as source:
    code = source.read()
if hashlib.sha256(code).hexdigest() != digest: sys.exit(2)
kernel = {'__name__': 'k1', '__file__': path}
exec(compile(code, path, 'exec'), kernel)
line = stream.readline()
if not line: sys.exit(2)
query, proof = json.loads(line)
status, reason = kernel['verify'](query, proof)
print(status, reason, flush=True)
sys.stderr.flush()
os._exit({'ACCEPT': 0, 'REJECT': 1, 'OPEN': 2}[status])
"""
_spare = None


def _close(job, proc):
    job.close()
    if proc is not None and proc.poll() is None:
        proc.kill()
        proc.communicate()


def _start():
    job, proc = Job(256), None
    try:
        proc = subprocess.Popen([sys.executable, '-I', '-B', '-S', '-X', 'utf8', '-c', _START,
                                 str(k1status.KERNEL), k1status.SHA256],
                                stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                **job.popen_kwargs())
        job.add(proc)
        proc.stdin.write(b'g')
        proc.stdin.flush()
        return job, proc
    except BaseException:
        _close(job, proc)
        raise


def discard():
    global _spare
    spare, _spare = _spare, None
    if spare:
        _close(*spare)


def prepare():
    """Called only by a waiting MCP question worker. Cold replay remains available."""
    global _spare
    discard()
    try:
        _spare = _start()
    except OSError:
        pass


def replay(query, proof):
    """Consume the spare once. Recheck the pinned bytes even after a long idle."""
    global _spare
    pair, _spare = _spare, None
    try:
        if not k1status.frozen(k1status.KERNEL):
            return 'OPEN'
        if pair is None:
            pair = _start()
        job, proc = pair
        request = json.dumps([query, proof]).encode('ascii') + b'\n'
        out, err = proc.communicate(request, timeout=5)
        if not job.over and not err and proc.returncode == 0 and out.splitlines() == [b'ACCEPT replayed']:
            return 'ACCEPT'
        if proc.returncode == 1 and out.startswith(b'REJECT '):
            return 'REJECT'
        return 'OPEN'
    finally:
        if pair:
            _close(*pair)


def clear(row):
    for k in ('k1_status', 'k1_mark', 'k1_receipt', 'k1_witness'):
        row.pop(k, None)


def wire(value):
    return json.dumps(value, separators=(',', ':'), allow_nan=False)


def check_witness(q, row, query, terminal):
    """The original proof has already passed. Bind the point displayed beside it."""
    if query[0] in ('claim', 'claim_given'):
        how, point = terminal['inputs'][1]
        if how == 'witness':
            expected = {name: str(x) for (name, _), x in zip(q.vars, point, strict=True)}
            return 'ACCEPT' if row.get('witness') == expected else 'REJECT'
    if query[0] == 'finite' and q.finds and q.finds[0][1] in ('forall', 'exists'):
        _, kind, domains, guard, body = query[1]
        result = terminal['result']
        if (kind == 'find_exists') == (result == 'TRUE'):
            # A finite proof certifies the truth, not a particular assignment.
            # Restrict its original search to this point. An empty restriction
            # cannot prove exists TRUE or forall FALSE.
            point = row.get('witness')
            if type(point) is not dict or point.keys() != dict(q.vars).keys():
                return 'REJECT'
            for i, (name, _) in enumerate(q.vars):
                text = point[name]
                if type(text) is not str or str(int(text)) != text:
                    return 'REJECT'
                guard = ['and', guard, ['cmp', ['='], [['var', i], int(text)]]]
            restricted = ['finite', ['fold', kind, domains, guard, body]]
            proof = wire(dict(rule='finite', inputs=[restricted, []], result=result))
            return replay(wire(restricted), proof)
    return 'REJECT' if 'witness' in row else 'ACCEPT'


def verify(q, shared, row):
    if not k1status.eligible(row) or row.get('option') is not None or row.get('conventions'):
        return 'OPEN'
    if row.get('q') != q.qid or row.get('answer') != row.get('value'):
        return 'REJECT'
    query = k1bind.approved(q, shared, row['answer'])
    cert = row['k1']
    approved = wire(query)
    proof = cert['proof']
    if len(approved) + len(proof) > 1000000:
        return 'OPEN'
    # K1 also verifies the terminal's own query echo and its mathematics.
    # Compare canonical JSON to avoid Python's True == 1 coercion.
    if cert['query'] != approved:
        return 'REJECT'
    terminal = json.loads(proof.rstrip('\n').rsplit('\n', 1)[-1])
    if wire(terminal['result']) != wire(k1bind.expected(query, row['answer'])):
        return 'REJECT'
    status = replay(approved, proof)
    return check_witness(q, row, query, terminal) if status == 'ACCEPT' else status


def attach(q, shared, row):
    """Always discard old marks. Only a full, bound ACCEPT earns a new one."""
    clear(row)
    if 'k1' not in row:
        if (not k1status.eligible(row) or row.get('option') is not None
                or row.get('conventions') or row['answer'] != row.get('value')):
            return
        try:
            from .k1values import certificate
            query = k1bind.approved(q, shared, row['answer'])
            if q.finds and query[0] not in ('finite', 'extremum', 'linear', 'disk', 'peak', 'abs_ext', 'compare_ext', 'integer', 'contact', 'means', 'harmonic', 'unbounded_range', 'split_ext'):
                return  # Existing real-box claims require the solver's own evidence.
            row['k1'] = certificate(query, k1bind.expected(query, row['answer']))
        except k1bind.Unsupported:
            return
        except Exception:  # A failed proposal must never change the engine result.
            row['k1_status'] = 'OPEN'
            return
    try:
        # Reconstruct the approved query again. Never repair a damaged certificate.
        status = verify(q, shared, row)
        if status == 'ACCEPT':
            if 'witness' in row:
                # Readers lack the source question. Keep a separate checked copy.
                row['k1_witness'] = row['witness'].copy()
            row['k1_receipt'] = k1status.receipt(q, shared, row)
            row['k1_mark'] = k1status.mark_for(q)
        row['k1_status'] = status
    except k1bind.Unsupported:
        row['k1_status'] = 'OPEN'
    except (KeyError, ValueError, TypeError, IndexError, ArithmeticError):
        row['k1_status'] = 'REJECT'
    except Exception:  # Missing checker, timeout or adapter failure cannot change the existing result.
        clear(row)
        row['k1_status'] = 'OPEN'
