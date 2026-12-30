"""Porting the planner to main: a failing plan must fall back to the ordinary answer, never crash the question."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from quod import program, plan

SRC = 'question s\nanswer sum(floor((7*k+3)/11) for k in 1..100000)\nend\n'


def ordinary():
    sh, (q,) = program.parse_program(SRC, 't')
    return program.run_question(q, sh)


def planned_with(error):
    old = plan.select

    def broken(q, shared):
        raise error('planner part missing')
    plan.select = broken
    try:
        sh, (q,) = program.parse_program(SRC, 't')
        return plan.run_question(q, sh)
    finally:
        plan.select = old


failed = 0
want = ordinary()
for error in (ImportError, AttributeError, AssertionError, NameError):
    try:
        row = planned_with(error)
        ok = row['status'] == want['status'] and row['answer'] == want['answer'] and 'finite_receipt' not in row
    except Exception as e:
        ok, row = False, {'crash': repr(e)[:80]}
    failed += not ok
    print('ok  ' if ok else 'FAIL', '%s inside a plan falls back to the ordinary answer' % error.__name__, '' if ok else row)
print('%d failed' % failed)
sys.exit(1 if failed else 0)
