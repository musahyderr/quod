"""Optional isolated K1 replay. Nothing here changes the solver or final_check verdict."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

from . import k1bind, k1status
from .sandbox import Job

# Wait for the job assignment before loading the pinned script or the inputs.
_START = ("import runpy,sys\n"
          "if sys.stdin.buffer.read(1) != b'g': sys.exit(2)\n"
          "runpy.run_path(sys.argv.pop(1), run_name='__main__')")


def replay(query, proof):
    """Use K1's CLI protocol, with both the exit code and the reply checked."""
    code = k1status.KERNEL.read_bytes()
    if hashlib.sha256(code).hexdigest() != k1status.SHA256:
        return 'OPEN'
    with tempfile.TemporaryDirectory() as tmp:
        paths = [Path(tmp) / name for name in ('kernel.py', 'approved.json', 'proof.jsonl')]
        for path, content in zip(paths, (code, query.encode(), proof.encode())):
            path.write_bytes(content)
        job, proc = Job(256), None
        try:
            proc = subprocess.Popen([sys.executable, '-I', '-B', '-S', '-X', 'utf8', '-c', _START, *paths],
                                    stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                    **job.popen_kwargs())
            job.add(proc)
            out, err = proc.communicate(b'g', timeout=5)
            if not job.over and not err and proc.returncode == 0 and out.splitlines() == [b'ACCEPT replayed']:
                return 'ACCEPT'
            if proc.returncode == 1 and out.startswith(b'REJECT '):
                return 'REJECT'
            return 'OPEN'
        finally:
            job.close()
            if proc is not None and proc.poll() is None:
                proc.kill()
                proc.communicate()


def clear(row):
    for k in ('k1_status', 'k1_mark', 'k1_receipt'):
        row.pop(k, None)


def wire(value):
    return json.dumps(value, separators=(',', ':'), allow_nan=False)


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
    result = json.loads(proof.rstrip('\n').rsplit('\n', 1)[-1])['result']
    if wire(result) != wire(k1bind.expected(query, row['answer'])):
        return 'REJECT'
    return replay(approved, proof)


def attach(q, shared, row):
    """Always discard old marks. Only a full, bound ACCEPT earns a new one."""
    clear(row)
    if 'k1' not in row:
        if (not k1status.eligible(row) or q.finds or row.get('option') is not None
                or row.get('conventions') or row['answer'] != row.get('value')):
            return
        try:
            from .k1values import certificate
            query = k1bind.approved(q, shared, row['answer'])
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
            row['k1_receipt'] = k1status.receipt(q, shared, row)
            row['k1_mark'] = k1status.MARK
        row['k1_status'] = status
    except k1bind.Unsupported:
        row['k1_status'] = 'OPEN'
    except (KeyError, ValueError, TypeError, IndexError, ArithmeticError):
        row['k1_status'] = 'REJECT'
    except Exception:  # Missing checker, timeout or adapter failure cannot change the existing result.
        clear(row)
        row['k1_status'] = 'OPEN'
