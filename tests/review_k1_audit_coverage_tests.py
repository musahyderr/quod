"""An invalid source must not inherit a checked archived result."""
from copy import deepcopy
from pathlib import Path
import sys

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
from quod import program, k1status

src = root / 'tests/review/k1_audit_archive.flk'
base = src.read_text(encoding='utf8')
shared, (q,) = program.parse_program(base, src.name)
old = program.run_question(q, shared)
bad = []


def check(name, ok):
    print('ok' if ok else 'FAIL', name)
    if not ok:
        bad.append(name)


def counted(s, question, row):
    try:
        return k1status.coverage(s, [question], [row])['checked'] != 0
    except ValueError:
        return False


check('original counted', k1status.marked(old) and counted(shared, q, old))
for name, text in [
        ('lost end', base.rsplit('\nend', 1)[0] + '\n'),
        ('condition after end', base + 'given n>=2\n'),
        ('integer after end', base + 'integer\n'),
        ('bad given', base.replace('find c', 'given n >\nfind c')),
        ('invalid answer', base.replace('answer c', 'answer c+\nanswer c')),
        ('bad var', base.replace('given n', 'var w\ngiven n')),
        ('bad pick', base.replace('answer c', 'answer c\npick (')),
        ('misplaced given', base + 'given xx\n')]:
    s, (edited,) = program.parse_program(text, src.name)
    fresh = program.run_question(edited, s)
    check(name + ' invalid source', fresh['status'] in ('ERROR', 'PROGRAM_ERROR'))
    check(name + ' archived coverage', not counted(s, edited, old))
for new in ('n<3', 'n>=2'):
    s, (edited,) = program.parse_program(base.replace('n<=3', new), src.name)
    check('valid edit ' + new, not counted(s, edited, old))
for field, value in [('answer', '2'), ('value', '2'), ('k1_receipt', 'stale')]:
    row = deepcopy(old)
    row[field] = value
    check('edited ' + field, not counted(shared, q, row))
sys.exit(int(bool(bad)))
