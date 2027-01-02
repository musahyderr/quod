"""Check the scope of real-root computations separately for each reading."""
from contextvars import ContextVar
from . import polys
from ._eval_values import FlkError, Inconclusive, Inexact

NOTE = 'reading: real roots only'
WARNING = 'Real roots only. This polynomial also has non-real roots.'
REFUSAL = ('This polynomial has non-real roots. State which roots are meant. '
           'For real roots only, add note reading: real roots only.')
UNKNOWN = 'Could not check whether all roots are real.'
current = ContextVar('root_scope', default=None)


class Scope:
    def __init__(self, q):
        self.explicit = NOTE in q.notes
        self.warning = self.failure = None
        self.checked = {}

    def inspect(self, coeffs, dedicated=False):
        if self.explicit:
            return
        # Compare with the original degree, never the length of a distinct list.
        c = tuple(coeffs)
        if len(c) <= 1:
            return
        if c not in self.checked:
            from .exactcore import adapter
            r = polys.second_check(adapter.call('countroots_mult', c))
            self.checked[c] = r['value'] if r['level'] == 'EXACT' else None
        n = self.checked[c]
        if n == len(c) - 1:
            return
        message = UNKNOWN if n is None else WARNING if dedicated else REFUSAL
        if dedicated:
            self.warning = message
        else:
            # Remember it even if a solver retries the evaluation another way.
            self.failure = message
            raise Inconclusive(message)


def check_equation(x, g, mk):
    """One inlined equality over the whole real line. Never clear denominators."""
    scope = current.get()
    if scope is None or scope.explicit or g[:2] != ('cmp', ['=']):
        return
    try:
        probe = mk('exact')
        probe.flags, probe.letcache = set(), {}
        c = polys.coefficients(probe, ('bin', '-', *g[2]), x, {})
    except (FlkError, Inexact, ZeroDivisionError, TypeError):
        # Non-polynomial operators can require a numeric point (e.g. the
        # smoothness test at a corner). Only a successful coefficient
        # extraction identifies a polynomial. Certificate checks stay outside.
        return
    scope.inspect(c)


def run(q, fn, *args):
    scope = Scope(q)
    token = current.set(scope)
    try:
        row = fn(q, *args)
    finally:
        current.reset(token)
    if scope.failure:
        return dict(q=q.qid, defects=q.defects, status='INCONCLUSIVE', answer=None, option=None,
                    level=row['level'], time=row['time'], detail=scope.failure)
    if scope.warning:
        row.setdefault('warnings', []).append(scope.warning)
    if scope.explicit and row['status'] == 'ANSWERED':
        row['root_reading'] = NOTE
    return row
