"""Bind points by declared names, including the finite quantified path."""
from copy import deepcopy
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from quod import k1runner, k1status, program

bad = []


def check(name, ok):
    print('ok' if ok else 'FAIL', name)
    if not ok:
        bad.append(name)


def exercise(name, body, changes):
    shared, (q,) = program.parse_program('question case\n' + body + '\nanswer t\nend')
    good = program.run_question(q, shared)
    check(name + ' original', k1status.marked(good))
    for label, witness in changes:
        row = deepcopy(good)
        if witness is None:
            row.pop('witness', None)
        else:
            row['witness'] = witness
        check(name + ' display ' + label, not k1status.marked(row))
        try:
            counted = k1status.coverage(shared, [q], [row])['checked']
        except ValueError:
            counted = 0
        check(name + ' saved ' + label, not counted)
        k1runner.attach(q, shared, row)
        check(name + ' replay ' + label, not row.get('k1_mark') and 'k1_receipt' not in row)


exercise('order', 'var z,a in [0,1]\ngiven z=1\nfind t = exists a=0',
         [('swapped', {'a': '1', 'z': '0'}), ('missing', None),
          ('extra', {'a': '0', 'z': '1', 'w': '0'})])
exercise('cover', 'var x in [0,1]\nfind t = forall x>=0', [('invented', {'x': '0'})])
exercise('finite exists', 'var n in 1..4\ngiven n!=2\nfind t = exists n>=2',
         [('given', {'n': '2'}), ('outside', {'n': '5'}), ('false', {'n': '1'})])
exercise('finite forall', 'var n in -2..2\nfind t = forall n>=0',
         [('true', {'n': '1'}), ('noninteger', {'n': '-1/2'})])
sys.exit(int(bool(bad)))
