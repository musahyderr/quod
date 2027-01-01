"""C1 applies to 'naturals' in a note, including when replaying a saved row."""
from copy import deepcopy
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from quod import program, k1runner, k1status

bad = []


def check(name, ok):
    print('ok' if ok else 'FAIL', name)
    if not ok:
        bad.append(name)


def parse(text):
    shared, (q,) = program.parse_program('question words\nnote ' + text +
                                        '\nanswer count(n for n in 1..3)\nend')
    return shared, q


base, original = parse('Count the integers in [1,3].')
old = program.run_question(original, base)
check('original', k1status.marked(old))
for note in ('natural number', 'natural numbers', 'the naturals.', 'NATURALS', 'Naturals below four'):
    shared, q = parse(note)
    fresh = program.run_question(q, shared)
    check(note + ' fresh', fresh.get('answer') == '3' and fresh.get('conventions') == ['C1']
          and not fresh.get('k1_mark'))
    row = deepcopy(old)
    k1runner.attach(q, shared, row)
    check(note + ' replay', not row.get('k1_mark') and 'k1_receipt' not in row)
for note in ('natural logarithm', 'supernaturals', 'naturalsuffix'):
    shared, q = parse(note)
    row = program.run_question(q, shared)
    check(note + ' boundary', not row.get('conventions') and k1status.marked(row))
sys.exit(int(bool(bad)))
