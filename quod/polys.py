"""The operators of the exact core (quod/exactcore): countroots, unitcircle, mahler, ...

Two steps. The expression is evaluated by the engine itself with the polynomial `x` in the place of the bound
variable: what comes out is the polynomial, or an error if the expression is none. Then the adapter of the core
computes, replays its own certificate, and only then releases a value. A refusal is INCONCLUSIVE with its reason."""
from fractions import Fraction
from .interval import I
from ._eval_values import FlkError, Inconclusive, Inexact, CI, creal, _names

MAX_DEGREE = 2000
# functions that only add and multiply the entries they get
PLAIN = {'det', 'adj', 'transpose', 'trace', 'dot', 'cross', 'sumlist', 'prod', 'len', 'diag', 'identity', 'concat'}
DIFFERENTIATE = {'deriv', 'slope__', 'smooth'}
# operator: how many arguments may follow (expression, variable)
OPERATORS = {'countroots': (0, 2), 'countroots_mult': (0, 2), 'unitcircle': (0,), 'boxroots': (4,),
             'realroots': (0, 1), 'maxrealroot': (0, 1), 'complexroots': (0, 1),
             'mahler': (0, 1), 'cyclotomic': (0,), 'tracepoly': (0,), 'classify': (0, 1), 'powersums': (1,)}


class Poly:
    """A polynomial with rational coefficients, lowest degree first. It has no order and no truth value."""
    __slots__ = ('c',)
    __hash__ = None

    def __init__(self, c):
        c = [Fraction(x) for x in c]
        while c and c[-1] == 0:
            c.pop()
        self.c = c

    def refuse(self, *_):
        raise FlkError('the expression is not a polynomial: it compares or tests the variable')
    __eq__ = __ne__ = __lt__ = __le__ = __gt__ = __ge__ = __bool__ = __abs__ = __float__ = __int__ = refuse


def arith(op, a, b):
    if not all(isinstance(v, (Poly, int, Fraction)) and not isinstance(v, bool) for v in (a, b)):
        if isinstance(a, (I, CI)) or isinstance(b, (I, CI)):
            raise Inexact('a coefficient is only known as a range')
        raise FlkError('the coefficients must be rational numbers')
    if op in '/^' and isinstance(b, Poly):
        raise FlkError('the expression is not a polynomial: the variable stands in a denominator or an exponent')
    p = a.c if isinstance(a, Poly) else [Fraction(a)]
    if op == '/':
        if b == 0:
            raise FlkError('division by zero')
        return Poly([x / b for x in p])
    if op == '^':
        n = Fraction(b)
        if n.denominator != 1 or n < 0:
            raise FlkError('the expression is not a polynomial: the exponent %s' % n)
        if max(len(p) - 1, 0) * n > MAX_DEGREE:
            raise Inconclusive('the degree is over %d' % MAX_DEGREE)
        r, n = Poly([1]), int(n)
        while n:
            if n & 1:
                r = arith('*', r, a)
            n >>= 1
            if n:
                a = arith('*', a, a)
        return r
    q = b.c if isinstance(b, Poly) else [Fraction(b)]
    if op == '*':
        if len(p) + len(q) > MAX_DEGREE + 2:
            raise Inconclusive('the degree is over %d' % MAX_DEGREE)
        out = [Fraction(0)] * max(len(p) + len(q) - 1, 0)
        for i, x in enumerate(p):
            if x:
                for j, y in enumerate(q):
                    out[i + j] += x * y
        return Poly(out)
    s = 1 if op == '+' else -1
    at = lambda c, k: c[k] if k < len(c) else 0
    return Poly([at(p, k) + s * at(q, k) for k in range(max(len(p), len(q)))])


def has_poly(v):
    return isinstance(v, Poly) or isinstance(v, list) and any(has_poly(x) for x in v)


def check_call(ev, f, args, env):
    """Only functions that are known to keep a polynomial may see the variable: conj(z) of a polynomial z is none."""
    for x, v in env.items():
        if isinstance(v, Poly) and f in ev.SPECIAL and f not in DIFFERENTIATE:
            seen, todo = set(), set()
            _names(args, todo)
            while todo - seen:
                n = (todo - seen).pop()
                seen.add(n)
                body = (ev.defs.get(n[2:].rstrip("'")) or (None, None))[1] if n.startswith('()') else ev.lets.get(n)
                _names(body, todo)
            if x in seen:
                raise FlkError('the expression is not a polynomial in %s: %s' % (x, f))


def check_builtin(f, vals):
    if f not in PLAIN and has_poly(vals):
        raise FlkError('the expression is not a polynomial: %s of the variable' % f)


def exactly(ev, e, env, what):
    """Evaluate with exact numbers only. A number that is only known as a range refuses; an irrational one is an error."""
    env = {n: Fraction(v.lo) if isinstance(v, I) and v.lo == v.hi and v.lo - v.lo == 0 else v for n, v in env.items()}
    save, ev.mode = ev.mode, 'exact'
    try:
        return creal(ev.ev(e, env))
    except Inexact as ex:
        if any(isinstance(v, (I, CI)) for v in env.values()):
            raise Inconclusive('%s: a number in it is only known as a range' % what)
        raise FlkError('%s must be made of exact rational numbers (%s)' % (what, ex))
    finally:
        ev.mode = save


def coefficients(ev, e, x, env):
    save, ev.poly = ev.poly, True
    try:
        v = exactly(ev, e, {**env, x: Poly([0, 1])}, 'the polynomial')
    finally:
        ev.poly = save
    if isinstance(v, Poly):
        return v.c or [Fraction(0)]
    if isinstance(v, (int, Fraction)) and not isinstance(v, bool):
        return [Fraction(v)]
    raise FlkError('a polynomial in %s with rational coefficients is needed' % x)


def rational(ev, e, env):
    if e == ('name', 'inf') or e == ('neg', ('name', 'inf')):
        return 'inf' if e[0] == 'name' else '-inf'
    v = exactly(ev, e, env, 'an end, width or corner')
    if isinstance(v, bool) or not isinstance(v, (int, Fraction)):
        raise FlkError('an end, width or corner must be an exact rational number')
    return Fraction(v)


def simple(c):
    """The polynomial with every root once, proved by the certificate of the core."""
    from math import lcm
    from .exactcore import squarefree_part, check_certificate
    scale = lcm(*(x.denominator for x in c))
    r = squarefree_part([int(x * scale) for x in c])
    return list(r.value) if r.status == 'EXACT' and check_certificate(r.certificate) else c


def disc(d):
    """(re, im, radius) of a disc of the core."""
    if len(d) == 2:
        (x, y), r = d
    else:
        x, y, r = d
    return Fraction(x), Fraction(y), Fraction(r)


class Known(I):
    """The enclosure of a number whose exact rational value is proved: comparisons use the value, all else the enclosure."""
    __slots__ = ('exact',)


def rational_root(c, lo, hi):
    """The root in [lo, hi], which holds exactly one, if it is rational; else None. With whole coefficients,
    (first coefficient) * (rational root) is a whole number, so few candidates are left; each is put in exactly."""
    from math import ceil, floor, lcm
    lo, hi = Fraction(lo), Fraction(hi)
    lead = abs(int(c[-1] * lcm(*(x.denominator for x in c))))
    first, last = ceil(lo * lead), floor(hi * lead)
    if last - first < 100:
        for m in range(first, last + 1):
            r, v = Fraction(m, lead), Fraction(0)
            for q in reversed(c):
                v = v * r + q
            if v == 0:
                return r
    return None


def root(ev, c, lo, hi, width=None):
    v = between(ev, lo, hi, width)
    r = rational_root(c, lo, hi) if lo != hi else None
    if r is not None:
        v = Known(v.lo, v.hi)
        v.exact = r
    return v


def between(ev, lo, hi, width=None):
    """The number in [lo, hi]: exact if the ends agree, else an enclosure (rounded outwards)."""
    if lo == hi:
        return ev.num(Fraction(lo))
    v = I(I.of(Fraction(lo)).lo, I.of(Fraction(hi)).hi)
    if width is not None and Fraction(v.hi) - Fraction(v.lo) > max(width, 0) * Fraction(101, 100):
        raise Inconclusive('a number carries about 16 digits here, the width asked for needs more')
    return v


def second_check(r):
    """With QUOD_CPPCHECK=1, a certificate the Python checker accepted is replayed by the C++ checker too (cppcheck.py)."""
    from . import cppcheck
    if r['level'] in ('EXACT', 'BOUNDED') and r.get('certificate') and cppcheck.enabled():
        why = cppcheck.second(r['certificate'])
        if why:
            return dict(r, level='INCONCLUSIVE', value=None, reason=why)
    return r


def run(ev, name, args, env):
    from .root_scope import current
    if len(args) - 2 not in OPERATORS[name] or args[1][0] != 'name':
        raise FlkError(' '.join((getattr(ev, 'sp_' + name).__doc__ or name).split('\n')[0].split(':')[0].split()))
    c = coefficients(ev, args[0], args[1][1], env)
    scope = current.get()
    if name == 'realroots' and scope is not None:
        # Check the original polynomial even on a cache hit or a square-free retry.
        scope.inspect(c)
    more = [rational(ev, a, env) for a in args[2:]]
    if name == 'powersums':
        more = [ev.as_int(more[0])] if isinstance(more[0], Fraction) else more
    key = ('exact core', name, tuple(c), tuple(more))
    r = ev.letcache.get(key)
    if r is None:
        from .exactcore import adapter
        r = adapter.call(name, c, *more)
        if name in ('realroots', 'maxrealroot') and r['reason'] == 'certificate failed replay':
            r = adapter.call(name, simple(c), *more)  # the core refuses here when a root is repeated
        r = second_check(r)
        ev.letcache[key] = r
        ev.tick()
    if 'MemoryError' in (r['reason'] or ''):
        raise MemoryError
    if r['level'] == 'ERROR':
        raise FlkError('%s: %s' % (name, r['reason']))
    if r['level'] not in ('EXACT', 'BOUNDED'):
        raise Inconclusive('%s: %s' % (name, r['reason']))
    v = r['value']
    if scope is not None and name in ('countroots', 'countroots_mult') and (not more or more == ['-inf', 'inf']):
        scope.inspect(c, dedicated=True)
    if name == 'unitcircle':
        return [ev.num(Fraction(n)) for n in v]
    if name == 'realroots':
        return [root(ev, c, lo, hi, *more) for lo, hi in v]
    if name == 'maxrealroot':
        return root(ev, c, *v, *more)
    if name == 'complexroots':  # the parts enclose the root itself: the centre of its disc is not the root
        return [[between(ev, x - r, x + r), between(ev, y - r, y + r), ev.num(Fraction(r))] for x, y, r in map(disc, v)]
    number = lambda q: ev.num(Fraction(q))
    if name == 'mahler':
        return between(ev, *v, *more) if isinstance(v, tuple) else number(v)
    if name == 'cyclotomic':
        return [[[number(n), number(m)] for n, m in v['factors']], number(v['monomial']), [number(q) for q in v['cofactor']]]
    if name in ('tracepoly', 'powersums'):
        return [number(q) for q in v]
    if name == 'classify':
        return [list(v['class'])] + ([between(ev, *v['number'], *more)] if v['number'] else [])
    return number(v)


# --- certified infinite sums and the search for Salem numbers
def term_text(ev, e, x):
    """The term as written, as text for the core. The core refuses a term without a value at some k from the start on
    (it looks before it cancels anything), so nothing is simplified here: only parts without x are worked out."""
    from .symdiff import free_in
    text = lambda a: term_text(ev, a, x)
    if e == ('name', x):
        return 'k'
    if not free_in(e, x) or e[0] == 'comp':
        try:
            v = exactly(ev, e, {}, 'the term')
            if isinstance(v, (int, Fraction)) and not isinstance(v, bool):
                return '(%d/%d)' % Fraction(v).as_integer_ratio()
        except FlkError:
            pass
    if e == ('name', 'e'):
        return 'e'
    if e[0] == 'neg':
        return '(-%s)' % text(e[1])
    if e[0] == 'bin':
        return '(%s %s %s)' % (text(e[2]), e[1], text(e[3]))
    if e[0] == 'call' and len(e[2]) == 1 and e[1] in ('fact', 'factorial', 'exp', 'ln', 'log'):
        return '%s(%s)' % ({'fact': 'factorial', 'ln': 'log'}.get(e[1], e[1]), text(e[2][0]))
    raise Inconclusive('series: the term may contain %s, rational numbers, + - * / ^, fact, exp, ln and e' % x)


def certified(ev, name, *args):
    from .exactcore import adapter
    r = second_check(adapter.call(name, *args))
    ev.tick()
    if 'MemoryError' in (r['reason'] or ''):
        raise MemoryError
    if r['level'] == 'ERROR':
        raise FlkError('%s: %s' % (name, r['reason']))
    if r['level'] not in ('EXACT', 'BOUNDED'):
        if 'budget' in (r['reason'] or ''):
            raise Inconclusive('time limit')
        raise Inconclusive('%s: %s' % (name, r['reason']))
    return r['value']


def series(ev, args, env):
    if len(args) not in (3, 4) or args[1][0] != 'name':
        raise FlkError('series(expr, k, a [, tol])')
    from .symdiff import inline, subst
    x, k0 = args[1][1], ev.as_int(rational(ev, args[2], env))
    if k0 < 0:
        raise Inconclusive('series: the sum must start at 0 or later')
    tol = rational(ev, args[3], env) if len(args) == 4 else Fraction(1, 10 ** 20)
    if isinstance(tol, str) or tol <= 0:
        raise FlkError('series: the width must be a positive rational number')
    lets = {n: v for n, v in ev.lets.items() if v[0] != 'const' and n != x and n not in env}
    e = inline(args[0], ev.defs, lets)
    known = {n: v for n, v in {**{n: v[1] for n, v in ev.lets.items() if v[0] == 'const'}, **env}.items() if n != x}
    fixed = {}
    for n in {t for t in _free(e) if t in known}:
        v = known[n]
        v = Fraction(v.lo) if isinstance(v, I) and v.lo == v.hi and v.lo - v.lo == 0 else v
        if isinstance(v, bool) or not isinstance(v, (int, Fraction)):
            raise Inconclusive('series: %s in the term is only known as a range' % n)
        fixed[n] = ('num', Fraction(v))
    e = subst(e, fixed)
    width = [tol] if len(args) == 4 else []
    return between(ev, *certified(ev, 'series', term_text(ev, e, x), k0, tol), *width)


def _free(e):
    out = set()
    _names(e, out)
    return {n for n in out if not n.startswith('()')}
