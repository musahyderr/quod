"""Undefined real radicals must not become true by complex promotion."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from quod import program

bad = []


def check(name, body, expect):
    shared, (q,) = program.parse_program('question example\n' + body + '\nend')
    row = program.run_question(q, shared)
    ok = (row['status'] == 'ANSWERED' and row['answer'] == expect if expect is not None
          else row['status'] != 'ANSWERED')
    print('ok' if ok else 'FAIL', name, row['status'], row.get('answer'))
    if not ok:
        bad.append(name)


def count(name, condition, expect, domain='-2..2', definition=''):
    body = definition + 'var x in ' + domain + '\ngiven ' + condition + '\nfind c = count x\nanswer c'
    check(name, body, expect)


count('shifted', 'sqrt(x-1)!=1', '1')
count('reversed', '1!=sqrt(1-x)', '3')
count('two roots', 'sqrt(x)!=sqrt(1-x)', '2')
count('negated equality', 'not (sqrt(x)=1)', '2')
count('cancelled imaginary factors', 'sqrt(x)*sqrt(x)!=1', '2')
count('inlined helper', 'f(x)!=1', '2', definition='f(u) := sqrt(u)\n')
count('undefined everywhere', 'sqrt(x)!=1', None, '-4..-1')
count('lazy branch', 'cases(x<0,0,sqrt(x))!=1', '4')
count('explicit complex comparison', 'sqrt(x)=i', '1')
check('explicit complex value', 'answer sqrt(-1)=i', 'true')
sys.exit(int(bool(bad)))
