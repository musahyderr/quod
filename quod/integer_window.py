"""Check a proposed finite search over Z without relying on the search itself."""
import re

from . import guard, polys
from ._eval_values import FlkError, Inconclusive
from .parse import FlkSyntaxError, parse_expr

BOUND = re.compile(r'bound\s+([A-Za-z_]\w*)\s+in\s+([+-]?\d+)\s*\.\.\s*([+-]?\d+)'
                   r'\s+because\s+not\s*\((.+)\)')
SYNTAX = 'Declare one integer window per unknown with bound NAME in L..U because not (CONDITION).'
HAND = 'Search range chosen by hand and not checked.'
SCOPE = 'The search covers only the stated integer range.'
NOTE = re.compile(r'range (?:chosen|restated) by hand:\s*([A-Za-z_]\w*)')


def declare(q, line):
    m = BOUND.fullmatch(line)
    if m:
        name, a, b, reason = m.groups()
        try:
            lo, hi, g = int(a), int(b), parse_expr(reason)
        except (ValueError, FlkSyntaxError):
            pass  # report a declaration error, including inside a labelled reading
        else:
            if lo <= hi:
                q.windows.append((name, lo, hi, g))
                q.vars.append((name, f'{lo}..{hi}'))
                return
    q.windows.append(None)


def malformed(q):
    return any(w is None or sum(name == w[0] for name, _ in q.vars) != 1 for w in q.windows)


def warnings(q):
    named = {m[1] for note in q.notes if (m := NOTE.fullmatch(note))}
    general = any(s == 'restated by hand' or s.startswith(('restated by hand:', 'restated by hand '))
                  for s in q.notes)
    checked = {w[0] for w in q.windows if w}
    for name, domain in q.vars:
        if name not in checked and '..' in domain and domain[0] not in '[(' and (name in named or general):
            yield f'{name} in {domain}. {HAND if name in named else SCOPE}'


def polynomial(t, name, variable):
    """Only total polynomial operations on the literal syntax of the given."""
    if t[0] == 'num':
        return t[1]
    if variable is not None and t == ('name', name):
        return variable
    if t[0] == 'neg':
        return polys.arith('*', -1, polynomial(t[1], name, variable))
    if t[0] == 'bin':
        _, op, a, b = t
        if op == '/':
            # A denominator may be an exact constant expression, never a
            # function of the unknown, even if cancellation looks possible.
            divisor = polynomial(b, name, None)
            if isinstance(divisor, polys.Poly):
                divisor = divisor.c[0] if divisor.c else 0
            return polys.arith('/', polynomial(a, name, variable), divisor)
        if (op in ('+', '-', '*')
                or op == '^' and b[0] == 'num' and b[1].denominator == 1 and 1 <= b[1] <= polys.MAX_DEGREE):
            return polys.arith(op, polynomial(a, name, variable), polynomial(b, name, variable))
    raise FlkError('unsupported polynomial operation')


def proved(q, name, lo, hi, g):
    if (len(q.vars) != 1 or g[0] != 'cmp' or len(g[1]) != 1 or g[1][0] not in ('<', '<=', '>', '>=')
            or not any(g in guard.conjuncts(given) for given in q.givens)):
        return False
    op, (a, b) = g[1][0], g[2]
    if op in ('>', '>='):
        a, b = b, a
    # For a <= b, prove a-b > 0. For a < b, equality on a tail is safe.
    # The two rays include all omitted integers, starting at t = 0.
    for start, step in ((lo - 1, -1), (hi + 1, 1)):
        x = polys.Poly([start, step])
        c = polys.arith('-', polynomial(a, name, x), polynomial(b, name, x)).c
        if any(v < 0 for v in c) or (op in ('<=', '>=') and (not c or not c[0])):
            return False
    return True


def require(q):
    for name, lo, hi, g in q.windows:
        try:
            if proved(q, name, lo, hi, g):
                continue
        except (FlkError, Inconclusive, OverflowError, RecursionError):
            pass  # no proof, so no finite search
        raise Inconclusive(f'Could not prove that the givens exclude every integer outside {lo}..{hi} for {name}.')
