"""Independent re-check of `find s = set x` (used by quod/final_check.py only; shares no code with quod/realset.py).

The conditions are solved again with SymPy (solveset over the reals, a different library and algorithm), with the
same meaning: the unknown's domain, `and`/`or`/`not`, and no point where a denominator is zero. The engine's printed
answer is read back from its text and compared piece by piece: the same number of pieces, the same open or closed
ends, and equal ends (exact ends exactly, by the minimal polynomial of their difference; an enclosure must contain
the exact end). Anything SymPy does not settle (a ConditionSet, an unsupported form, no SymPy) is not re-checked."""
import re
from fractions import Fraction


class Unchecked(Exception):
    pass


try:
    import sympy
    from sympy import S, Interval, FiniteSet, Union, EmptySet, Complement, Intersection
except ImportError:  # the re-check is optional
    sympy = None

ENCL = re.compile(r'^(-?[\d.]+(?:e[+-]?\d+)?) \(\+/- ([\d.]+(?:e[+-]?\d+)?)\)$')


def _rat(v):
    if isinstance(v, bool) or not isinstance(v, (int, Fraction)):
        raise Unchecked('a constant that is not rational')
    v = Fraction(v)
    return sympy.Rational(v.numerator, v.denominator)


class _Conv:
    def __init__(self, name, x, ev):
        self.name, self.x, self.ev, self.dens = name, x, ev, []

    def __call__(self, e):
        t = e[0]
        if t == 'num':
            return _rat(e[1])
        if t == 'name':
            if e[1] == self.name:
                return self.x
            try:
                return _rat(self.ev.ev(e, {}))
            except Unchecked:
                raise
            except Exception:
                raise Unchecked('the name %s' % e[1])
        if t == 'neg':
            return -self(e[1])
        if t == 'call' and e[1] == 'abs' and len(e[2]) == 1:
            return sympy.Abs(self(e[2][0]))
        if t != 'bin':
            raise Unchecked('a form other than a rational function or abs')
        op = e[1]
        if op == '^':
            k = e[3]
            k = k[1] if k[0] == 'num' else -k[1][1] if k[0] == 'neg' and k[1][0] == 'num' else None
            if not isinstance(k, (int, Fraction)) or isinstance(k, bool) or Fraction(k).denominator != 1:
                raise Unchecked('a power that is not a whole number')
            b = self(e[2])
            if k < 0:
                self.dens.append(b)
            return b ** int(k)
        a, b = self(e[2]), self(e[3])
        if op == '+':
            return a + b
        if op == '-':
            return a - b
        if op == '*':
            return a * b
        if op == '/':
            self.dens.append(b)
            return a / b
        raise Unchecked('the operation %s' % op)


REL = {'<': lambda a, b: a < b, '<=': lambda a, b: a <= b, '>': lambda a, b: a > b, '>=': lambda a, b: a >= b,
       '=': lambda a, b: sympy.Eq(a, b)}


def _set(c, conv, x):
    t = c[0]
    if t == 'and':
        return Intersection(*[_set(p, conv, x) for p in c[1:]])
    if t == 'or':
        return Union(*[_set(p, conv, x) for p in c[1:]])
    if t == 'not':
        return Complement(S.Reals, _set(c[1], conv, x))
    if t != 'cmp':
        raise Unchecked('a condition that is not a comparison')
    parts = []
    for op, a, b in zip(c[1], c[2], c[2][1:]):
        A, B = conv(a), conv(b)
        if A.has(sympy.Abs) or B.has(sympy.Abs):  # solveset leaves some abs inequalities unsolved; by cases it does not
            A, B = A.rewrite(sympy.Piecewise), B.rewrite(sympy.Piecewise)
        if op == '!=':
            got = Complement(S.Reals, sympy.solveset(sympy.Eq(A, B), x, S.Reals))
        elif op in REL:
            rel = REL[op](A, B)
            got = S.Reals if rel is sympy.true else EmptySet if rel is sympy.false else sympy.solveset(rel, x, S.Reals)
        else:
            raise Unchecked('the comparison %s' % op)
        parts.append(got)
    return Intersection(*parts)


def _domain(spec, ev, parse_expr):
    spec = spec.strip()
    if spec == 'R':
        return S.Reals
    if not (spec[:1] in '[(' and spec[-1:] in '])') or spec.count(',') != 1:
        raise Unchecked('the domain %s' % spec)
    a, b = [s.strip() for s in spec[1:-1].split(',')]
    lo = -sympy.oo if a == '-inf' else _rat(ev.ev(parse_expr(a), {}))
    hi = sympy.oo if b == 'inf' else _rat(ev.ev(parse_expr(b), {}))
    return Interval(lo, hi, spec[0] == '(', spec[-1] == ')')


def solve(q, ev, parse_expr):
    """The solution set of q's conditions in its one real unknown, as SymPy computes it."""
    if sympy is None:
        raise Unchecked('SymPy is not installed')
    if len(q.vars) != 1:
        raise Unchecked('not one unknown')
    name, spec = q.vars[0]
    x = sympy.Symbol(name, real=True)
    conv = _Conv(name, x, ev)
    T = _domain(spec, ev, parse_expr)
    for g in q.givens:
        T = Intersection(T, _set(g, conv, x))
    for d in conv.dens:
        T = Complement(T, sympy.solveset(sympy.Eq(d, 0), x, S.Reals))
    T = sympy.simplify(T) if not isinstance(T, (Interval, FiniteSet)) else T
    return _pieces(T)


def _pieces(T):
    if T is EmptySet or T == EmptySet:
        return []
    if isinstance(T, Interval):
        return [(T.left, not T.left_open, T.right, not T.right_open)]
    if T == S.Reals:
        return [(-sympy.oo, False, sympy.oo, False)]
    if isinstance(T, FiniteSet):
        if not all(p.is_real for p in T.args):
            raise Unchecked('a point that is not known to be real')
        return [(p, True, p, True) for p in sorted(T.args, key=lambda p: sympy.N(p, 30))]
    if isinstance(T, Union):
        out = [piece for a in T.args for piece in _pieces(a)]
        return sorted(out, key=lambda p: sympy.N(p[0], 30) if p[0] != -sympy.oo else -float('inf'))
    raise Unchecked('SymPy left the set as %s' % type(T).__name__)


def _end(s):
    m = ENCL.match(s)
    if m:
        return ('approx', Fraction(m.group(1)), Fraction(m.group(2)))
    if not re.fullmatch(r'[\d\s()+\-*/sqrt]+', s):
        raise Unchecked('an end written as %r' % s)
    return sympy.sympify(s, locals={'sqrt': sympy.sqrt}, rational=True)


def read(text, name):
    """The engine's printed set as pieces (lo, lo_closed, hi, hi_closed); None for an infinite end."""
    if text == 'no real %s' % name:
        return []
    if text == 'every real %s' % name:
        return [(None, False, None, False)]
    v = re.escape(name)
    out = []
    for part in text.split(' or '):
        m = re.fullmatch(r'%s = (.+)' % v, part)
        if m:
            e = _end(m.group(1))
            out.append((e, True, e, True))
            continue
        m = re.fullmatch(r'%s (<=|<|>=|>) (.+)' % v, part)
        if m:
            e = _end(m.group(2))
            out.append((None, False, e, m.group(1) == '<=') if m.group(1)[0] == '<' else (e, m.group(1) == '>=', None, False))
            continue
        m = re.fullmatch(r'(.+?) (<=|<) %s (<=|<) (.+)' % v, part)
        if m:
            out.append((_end(m.group(1)), m.group(2) == '<=', _end(m.group(4)), m.group(3) == '<='))
            continue
        raise Unchecked('the answer %r is not read back' % text)
    return out


def _same(claimed, exact):
    if claimed is None:
        return exact in (sympy.oo, -sympy.oo)
    if exact in (sympy.oo, -sympy.oo):
        return False
    if isinstance(claimed, tuple):
        _, mid, err = claimed
        slack = err * Fraction(11, 10) + abs(mid) / 10 ** 11
        lo, hi = mid - slack, mid + slack
        return bool(exact >= sympy.Rational(lo.numerator, lo.denominator)) and \
            bool(exact <= sympy.Rational(hi.numerator, hi.denominator))
    y = sympy.Symbol('y')
    return sympy.minimal_polynomial(claimed - exact, y) == y


def agrees(exact_pieces, text, name):
    """Is the engine's printed set the set SymPy found? True or False; Unchecked if it cannot be compared."""
    claimed = read(text, name)
    if len(claimed) != len(exact_pieces):
        return False
    for (a, ac, b, bc), (A, Ac, B, Bc) in zip(claimed, exact_pieces):
        if (a is not None and ac) != bool(Ac and A != -sympy.oo) or (b is not None and bc) != bool(Bc and B != sympy.oo):
            return False
        if not _same(a, A) or not _same(b, B):
            return False
    return True


class Exact:
    """A set found by the re-check, compared with the engine's text by final_check.agrees."""
    def __init__(self, name, pieces):
        self.name, self.pieces = name, pieces

    def agrees(self, text):
        return agrees(self.pieces, text, self.name)
