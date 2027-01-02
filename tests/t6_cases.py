"""Shared inputs and exact evaluator for T6."""
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from quod import program, symdiff
from quod.evaluate import Ev
from quod.parse import parse_expr

source = (ROOT / 'tests/review/t6.quod').read_text(encoding='utf8')
CASES = {block.split()[1]: block for block in re.findall(r'(?ms)^question .*?^end$', source)}


def run(name):
    shared, (q,) = program.parse_program(CASES[name])
    return program.run_question(q, shared)


def reduce(tree, lets=None):
    return symdiff.peval(tree, lambda e: ('ok', Ev(lets=lets).ev(e, {})))
