"""Certify a finite computational claim from a paper.

    python -I -B tools/certify_claim.py claim.json out_folder

Quod computes the claim. Only if its final check confirms the result independently is a folder written:
CLAIM.md (the claim in words), certificate.json and replay.py, which needs the Python standard library alone.
Exit 0: written. Exit 1: no certificate, with the reason. Claims (JSON):

    {"claim": "roots", "poly": "x^3 - 2*x" or [0, -2, 0, 1], "a": "0", "b": "2", "count": 2}
    {"claim": "positive", "poly": ..., "a": ..., "b": ...}                 p > 0 on [a, b]
    {"claim": "identity", "lhs": "1/(x-1) - 1/(x+1)", "rhs": "2/(x^2-1)"}  one variable, + - * / ^
    {"claim": "count", "ranges": {"a": [1, 50]}, "condition": "(a*a) % 7 == 2", "count": 14}
"""
import ast
import json
import os
import shutil
import sys
import tempfile
from fractions import Fraction

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.dirname(HERE), HERE]
import certify_replay as replay

SYMBOLS = {ast.Add: '+', ast.Sub: '-', ast.Mult: '*', ast.Div: '/', ast.Pow: '^', ast.USub: '-', ast.UAdd: '+',
           ast.And: 'and', ast.Or: 'or', ast.Eq: '=', ast.NotEq: '!=', ast.Lt: '<', ast.LtE: '<=', ast.Gt: '>', ast.GtE: '>='}


def flk(node):
    """A checked expression tree in Quod's writing."""
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Constant):
        if type(node.value) not in (int, bool):  # a string here would be written into the program as it stands
            raise replay.Bad('%r is not allowed' % node.value)
        return str(node.value)
    if isinstance(node, ast.BoolOp):
        return '(%s)' % (' %s ' % SYMBOLS[type(node.op)]).join(map(flk, node.values))
    if isinstance(node, ast.UnaryOp):
        return '(%s %s)' % ('not' if isinstance(node.op, ast.Not) else SYMBOLS[type(node.op)], flk(node.operand))
    if isinstance(node, ast.Compare):
        return '(%s %s %s)' % (flk(node.left), SYMBOLS[type(node.ops[0])], flk(node.comparators[0]))
    if isinstance(node.op, ast.Mod):
        return 'mod(%s, %s)' % (flk(node.left), flk(node.right))
    return '(%s %s %s)' % (flk(node.left), SYMBOLS[type(node.op)], flk(node.right))


def program(c):
    """(the .quod text, the answer that the claim predicts). The claim has already passed replay.witness's parsing."""
    kind, var = c['claim'], c.get('var', 'x')
    for name in [var, *c.get('ranges', {})]:
        if not str(name).isidentifier():
            raise replay.Bad('not a name: %r' % name)
    if kind in ('roots', 'positive'):
        p = replay.polynomial(c['poly'], var)
        text = ' + '.join('(%s)*%s^%d' % (k, var, i) for i, k in enumerate(p) if k) or '0'
        a, b = (flk(replay.parse(c[end])) for end in ('a', 'b'))
        roots = 'len(roots(p(%s), %s, %s, %s))' % (var, var, a, b)
        head = 'p(%s) := %s\n' % (var, text)
        if kind == 'roots':
            return head + 'answer ' + roots, str(c['count'])
        return head + 'answer [%s, p(%s) > 0]' % (roots, a), '[0, true]'
    if kind == 'identity':
        # equal at more points than the degree of the cross difference means equal as rational functions
        (n, d), (m, e) = (replay.rational(replay.parse(c[side]), var) for side in ('lhs', 'rhs'))
        need = max(len(n) + len(e), len(m) + len(d))
        points, x = [], 0
        while len(points) < need:
            if replay.value(d, Fraction(x)) and replay.value(e, Fraction(x)):
                points.append(x)
            x += 1
        if need > 2000:
            raise replay.Bad('the degree is too large for this tool')
        # ponytail: a pole that cancels inside a side could still be hit; Quod then refuses and no certificate is written
        lhs, rhs = (flk(replay.parse(c[side])) for side in ('lhs', 'rhs'))
        return 'f(%s) := %s\ng(%s) := %s\nanswer count(1 for %s in %s if f(%s) != g(%s))' % (
            var, lhs, var, rhs, var, points, var, var), '0'
    spans = ' '.join('for %s in %d..%d' % (n, lo, hi) for n, (lo, hi) in c['ranges'].items())
    return 'answer count(1 %s if %s)' % (spans, flk(replay.parse(c['condition']))), str(c['count'])


def not_confirmed(row, expected):
    """Why this Quod result carries no certificate; None if it does."""
    if row.get('status') != 'ANSWERED':
        return 'Quod did not answer: %s %s' % (row.get('status'), row.get('detail') or '')
    if row.get('confirmed') != 'independent':
        return 'not independently confirmed (%s): %s' % (row.get('confirmed'), row.get('final'))
    if row.get('answer') != expected:
        return 'the claim is not what Quod finds: it computes %s, the claim needs %s' % (row.get('answer'), expected)
    return None


def certify(claim, out):
    """Write the certificate folder; raise replay.Bad with the reason if there is none."""
    from quod import isolate
    if os.path.exists(out):
        raise replay.Bad('%s exists already' % out)
    proof = replay.witness(claim)  # first: it rejects anything that is not one of the allowed forms
    text, expected = program(claim)
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, 'claim.quod')
        open(path, 'w', encoding='utf-8').write('question claim\n%s\nend\n' % text)
        row = list(isolate.run_file(path))[0]
    why = not_confirmed(row, expected)
    if why:
        raise replay.Bad(why)
    os.makedirs(out)
    shutil.copyfile(os.path.join(HERE, 'certify_replay.py'), os.path.join(out, 'replay.py'))
    with open(os.path.join(out, 'certificate.json'), 'w', encoding='utf-8', newline='\n') as f:
        json.dump({'claim': claim, 'witness': proof}, f, indent=1)
    with open(os.path.join(out, 'CLAIM.md'), 'w', encoding='utf-8', newline='\n') as f:
        f.write('# Claim\n\n%s\n\n# Checking it\n\n    python -I -B replay.py\n\nIt needs Python 3 and nothing else: it proves the '
                'claim again with exact rational arithmetic and compares the data in certificate.json.\n' % replay.sentence(claim))


def main(argv):
    if len(argv) != 2:
        print(__doc__)
        return 2
    try:
        claim = json.load(open(argv[0], encoding='utf-8'))
        certify(claim, argv[1])
    except Exception as ex:
        print('NO CERTIFICATE: %s' % (ex if isinstance(ex, replay.Bad) else '%s: %s' % (type(ex).__name__, ex)))
        return 1
    print('certificate written to %s: %s' % (argv[1], replay.sentence(claim)))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
