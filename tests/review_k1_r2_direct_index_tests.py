"""Raw verifier policy tests. Optional argument is the supplied kernel file."""
import json
from pathlib import Path
import runpy
import sys

path = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[1] / 'kernel/k1/kernel.py'
verify = runpy.run_path(str(path))['verify']
bad = []


def check(name, good):
    print('ok' if good else 'FAIL', name)
    if not good:
        bad.append(name)


for name, wrapped, logged in [('64', True, False), ('65', False, True), ('64+65', True, True)]:
    for i in (-3, -2, -1, 0, 1, 2):
        elt = ['index', ['list', 1, 8], i]
        if logged:
            expr = ['fold', 'count', [['range', 0, 0]], ['true'], ['logcmp', '>', elt, 2, 0]]
            result = int(i in (-1, 1))
        else:
            expr = elt
            result = 8 if i in (-1, 1) else 1
        q = ['finite', expr]
        if wrapped:
            q = ['integer', q]
        proof = {'rule': q[0], 'inputs': [q, []], 'result': result}
        status, reason = verify(json.dumps(q), json.dumps(proof))
        check(name + ' index ' + str(i) + ' ' + status, (status == 'ACCEPT') == (0 <= i < 2))
sys.exit(int(bool(bad)))
