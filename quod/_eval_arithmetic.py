"""Arithmetic, comparison and elementary functions of the evaluator."""
import math
from fractions import Fraction
from . import interval as iv
from . import polys, symdiff
from .interval import I, EmptyDomain
from ._eval_values import (
    CI, QC, FlkError, Inconclusive, Inexact, NOWHERE, NoValue, creal,
    is_matrix, is_real_exact, _exact_log, _exact_power, _iroot,
)


class _Arithmetic:
    # ---------------------------------------------------------- arithmetic
    def arith(self, op, a, b):
        self.tick()
        if a.__class__ is I and b.__class__ is I and self.mode != 'exact':  # the common case, without the type tests below
            if a.lo == a.hi and b.lo == b.hi and op in ('+', '-', '*', '/') and math.isfinite(a.lo) and math.isfinite(b.lo) \
                    and (a.lo.is_integer() and b.lo.is_integer()) and (op != '/' or b.lo != 0):
                # two whole numbers held exactly (loop indices, decided floors): keep the result exact
                return self.earith(op, Fraction(int(a.lo)), Fraction(int(b.lo)))
            if op == '^' and _exact_power(a, b):
                # 10^15 as an interval is about 7.5 wide (2n ulps each side), so a root there could not be told from
                # its neighbours ((x - 1)*(x - 10^15) = 0 counted 1 root); a power of whole numbers is kept exact
                return self.earith(op, Fraction(int(a.lo)), Fraction(int(b.lo)))
            return self.iarith(op, a, b, b)
        la, lb = isinstance(a, list), isinstance(b, list)
        if la or lb:
            return self.list_arith(op, a, b)
        if isinstance(a, bool) or isinstance(b, bool):
            raise FlkError('arithmetic on a truth value')
        if self.poly and (isinstance(a, polys.Poly) or isinstance(b, polys.Poly)):
            return polys.arith(op, a, b)
        if self.mode == 'exact' and (isinstance(a, (I, CI)) or isinstance(b, (I, CI))):
            raise Inexact('interval operand')
        if isinstance(a, (QC, CI)) or isinstance(b, (QC, CI)):
            return creal(self.carith(op, a, b))
        if self.mode == 'exact':
            return self.earith(op, a, b)
        if op in ('+', '-', '*', '/') and (is_real_exact(a) or is_real_exact(b)):
            # an exact number (a decided floor) with another exact value, such as a point enclosure of a
            # whole number: the result is exact; rounding outwards would only blur a decided comparison
            p, q = (v if is_real_exact(v) else Fraction(v.lo) if isinstance(v, I) and v.lo == v.hi and math.isfinite(v.lo) else None
                    for v in (a, b))
            if p is not None and q is not None and (op != '/' or q != 0):
                return self.earith(op, Fraction(p), Fraction(q))
        return self.iarith(op, I.of(a), I.of(b) if not isinstance(b, I) else b, b)

    def earith(self, op, a, b):
        if op == '+':
            return a + b
        if op == '-':
            return a - b
        if op == '*':
            return a * b
        if op == '/':
            if b == 0:
                raise NoValue('division by zero')
            return Fraction(a) / b
        if op == '^':
            b = Fraction(b)
            if b.denominator == 1:
                if a == 0 and b < 0:
                    raise NoValue('division by zero')
                return Fraction(a) ** int(b)
            return self.eroot(Fraction(a), b)
        raise FlkError('bad operator %s' % op)

    def eroot(self, a, b):
        """a^(p/q) exactly if a is a perfect q-th power."""
        p, q = b.numerator, b.denominator
        if a < 0:
            if q % 2 == 0:
                raise NoValue('even root of a negative number')
            r = self.eroot(-a, Fraction(1, q))  # positive real q-th root of |a|
            return (-r) ** p
        n, d = _iroot(a.numerator, q), _iroot(a.denominator, q)
        if n is None or d is None:
            raise Inexact('irrational power')
        return Fraction(n, d) ** p

    def iarith(self, op, a, b, braw):
        if op == '+':
            return a + b
        if op == '-':
            return a - b
        if op == '*':
            return a * b
        if op == '/':
            return a / b
        if op == '^':
            if b.lo == b.hi and b.lo == math.floor(b.lo) and abs(b.lo) < 10 ** 6:
                return a.ipow(int(b.lo))
            if isinstance(braw, (int, Fraction)) and Fraction(braw).denominator % 2 == 1 and a.lo < 0:
                q = Fraction(braw)
                r = iv.exp(I.of(Fraction(1, q.denominator)) * iv.log(iv.iabs(a)))
                if a.hi < 0:
                    r = -r
                elif a.lo < 0:
                    r = r.hull(-r)
                return r.ipow(q.numerator)
            if isinstance(braw, (int, Fraction)) and braw > 0 and a.lo == 0 <= a.hi:  # E04: 0^q = 0 for q > 0
                return I(0, iv.power(I.of(a.hi), b).hi) if a.hi > 0 else I.of(0)
            return iv.power(a, b)
        raise FlkError('bad operator %s' % op)

    def carith(self, op, a, b):
        if self.mode == 'exact':
            a = a if isinstance(a, QC) else QC(a, 0)
            b = b if isinstance(b, QC) else QC(b, 0)
            if op == '+':
                return QC(a.re + b.re, a.im + b.im)
            if op == '-':
                return QC(a.re - b.re, a.im - b.im)
            if op == '*':
                return QC(a.re * b.re - a.im * b.im, a.re * b.im + a.im * b.re)
            if op == '/':
                den = b.re ** 2 + b.im ** 2
                if den == 0:
                    raise NoValue('division by zero')
                return QC((a.re * b.re + a.im * b.im) / den, (a.im * b.re - a.re * b.im) / den)
            if op == '^':
                if isinstance(b, QC) and b.im == 0 and b.re.denominator == 1:
                    return self.cpow(a, int(b.re))
                raise Inexact('complex power')
        a = a if isinstance(a, CI) else CI(I.of(a), I(0.0))
        b = b if isinstance(b, CI) else CI(I.of(b), I(0.0))
        if op == '+':
            return CI(a.re + b.re, a.im + b.im)
        if op == '-':
            return CI(a.re - b.re, a.im - b.im)
        if op == '*':
            return CI(a.re * b.re - a.im * b.im, a.re * b.im + a.im * b.re)
        if op == '/':
            den = b.re.ipow(2) + b.im.ipow(2)
            return CI((a.re * b.re + a.im * b.im) / den, (a.im * b.re - a.re * b.im) / den)
        if op == '^':
            if b.im.lo == b.im.hi == 0 and b.re.lo == b.re.hi and b.re.lo == math.floor(b.re.lo):
                return self.cpow(a, int(b.re.lo))
            # principal power via exp(b log a)
            return self.cexp(self.carith('*', b, self.clog(a)))
        raise FlkError('bad operator %s' % op)

    def cpow(self, a, n):
        if n < 0:
            return self.carith('/', QC(1, 0) if self.mode == 'exact' else CI(1, 0), self.cpow(a, -n))
        r = QC(1, 0) if self.mode == 'exact' else CI(1, 0)
        base = a
        while n:
            if n & 1:
                r = self.carith('*', r, base)
            base = self.carith('*', base, base)
            n >>= 1
        return r

    def cexp(self, z):
        m = iv.exp(z.re)
        return CI(m * iv.cos(z.im), m * iv.sin(z.im))

    def clog(self, z):
        return CI(iv.log(self.cabs(z)), self.carg(z))

    def cabs(self, z):
        return iv.sqrt(z.re.ipow(2) + z.im.ipow(2))

    def carg(self, z):
        x, y = z.re, z.im
        if x.lo > 0:
            return iv.atan(y / x)
        if y.lo > 0:
            return iv.PI / 2 - iv.atan(x / y)
        if y.hi < 0:
            return -iv.PI / 2 - iv.atan(x / y)
        if x.hi < 0 and (y.lo >= 0):
            return iv.atan(y / x) + iv.PI
        return I(-math.pi - 1e-15, math.pi + 1e-15)

    def list_arith(self, op, a, b):
        la, lb = isinstance(a, list), isinstance(b, list)
        if op == '*' and la and lb:
            if is_matrix(a) and is_matrix(b):
                if len(a[0]) != len(b):
                    raise FlkError('matrix sizes do not match for product')
                return [[self.sum_([self.arith('*', a[r][k], b[k][c]) for k in range(len(b))])
                         for c in range(len(b[0]))] for r in range(len(a))]
            if is_matrix(a) and not is_matrix(b):
                if len(a[0]) != len(b):  # E05
                    raise FlkError('matrix and vector sizes do not match for product')
                return [self.sum_([self.arith('*', row[k], b[k]) for k in range(len(b))]) for row in a]
            raise FlkError('vector * vector is ambiguous: use dot(u, v) or cross(u, v)')
        if op == '^' and la and is_matrix(a):
            n = self.as_int(b)
            size = len(a)
            r = [[self.num(1 if i == j else 0) for j in range(size)] for i in range(size)]
            base = a
            if n < 0:
                base, n = self.inv(a), -n
            while n:
                if n & 1:
                    r = self.list_arith('*', r, base)
                base = self.list_arith('*', base, base)
                n >>= 1
            return r
        if op in ('+', '-'):
            if not (la and lb) or len(a) != len(b):
                raise FlkError('%s needs two lists of the same length' % op)
            return [self.arith(op, x, y) for x, y in zip(a, b)]
        if op == '*':
            s, v = (a, b) if lb else (b, a)
            return [self.arith('*', s, x) if not isinstance(x, list) else self.list_arith('*', s, x) for x in v]
        if op == '/' and la and not lb:
            return [self.arith('/', x, b) for x in a]
        raise FlkError('operator %s is not defined for lists here' % op)

    def sum_(self, xs):
        r = self.num(0)
        for x in xs:
            r = self.arith('+', r, x)
        return r

    # ---------------------------------------------------------- comparison
    def compare(self, e, env):
        ops, xs = e[1], e[2]
        try:
            vals = [self.ev(x, env) for x in xs]
        except Inexact:
            r = self.compare_roots(ops, xs, env)
            if r is None:
                raise
            return r
        res = True
        for k, (op, a, b) in enumerate(zip(ops, vals, vals[1:])):
            r = self.cmp1(op, a, b)
            if r is None and self.mode == 'interval' and op in ('=', '!=', '<', '>', '<=', '>='):
                r = self.cmp_by_sign(op, xs[k], xs[k + 1], env)
            if r is False:
                return False
            if r is None:
                res = None
        return res

    def compare_roots(self, ops, xs, env):
        """sqrt(u) against a rational number or another root, exactly: by the squares. None if it is not of this kind."""
        if self.mode != 'exact':
            return None
        try:
            keys = []
            for x in xs:
                root = x[0] == 'call' and x[1] == 'sqrt' and len(x[2]) == 1 and 'sqrt' not in self.defs
                v = self.ev(x[2][0] if root else x, env)
                if isinstance(v, bool) or not isinstance(v, (int, Fraction)) or root and v < 0:
                    return None
                keys.append(Fraction(v) if root else Fraction(v) * abs(v))  # v -> v|v| keeps the order
        except Inexact:
            return None
        res = [self.cmp1(op, a, b) for op, a, b in zip(ops, keys, keys[1:])]
        return False if False in res else None if None in res else True

    def cmp_by_sign(self, op, ea, eb, env):
        """Decide expr <op> 0 from the signs of factors (exp > 0, even powers >= 0, ...)."""
        if eb == ('num', Fraction(0)):
            sg = self.sign_of(ea, env, 0)
        elif ea == ('num', Fraction(0)):
            sg = self.sign_of(eb, env, 0)
            sg = None if sg is None else -sg
        else:
            return None
        if sg is None:
            return None
        table = {'=': sg == 0, '!=': sg != 0, '<': sg < 0, '>': sg > 0, '<=': sg <= 0, '>=': sg >= 0}
        return table[op]

    def sign_of(self, e, env, depth):
        """+1, -1, 0 if the sign of e is certain on the whole box, else None."""
        if depth > 12:
            return None
        t = e[0]
        if t == 'num':
            return (e[1] > 0) - (e[1] < 0)
        if t == 'neg':
            s1 = self.sign_of(e[1], env, depth + 1)
            return None if s1 is None else -s1
        if t == 'call' and e[1] in ('exp', 'cosh') and len(e[2]) == 1:
            # Positivity holds only on the real axis.
            arg = creal(self.ev(e[2][0], env))
            return 1 if isinstance(arg, (int, Fraction, I)) and not isinstance(arg, bool) else None
        if t == 'bin' and e[1] in ('*', '/'):
            s1 = self.sign_of(e[2], env, depth + 1)
            if s1 == 0:
                return 0 if e[1] == '*' else None
            s2 = self.sign_of(e[3], env, depth + 1)
            if s1 is None or s2 is None:
                return None
            if e[1] == '/' and s2 == 0:
                return None
            return s1 * s2
        if t == 'bin' and e[1] == '^' and e[3][0] == 'num' and e[3][1].denominator == 1:
            n = int(e[3][1])
            s1 = self.sign_of(e[2], env, depth + 1)
            if s1 is None or n < 0 and s1 == 0:
                return None
            if n == 0:
                return 1
            return s1 if n % 2 else abs(s1)
        try:
            v = self.ev(e, env)
        except (EmptyDomain, FlkError, ZeroDivisionError, OverflowError):
            return None
        if isinstance(v, (int, Fraction)):
            return (v > 0) - (v < 0)
        if isinstance(v, I):
            if v.lo > 0:
                return 1
            if v.hi < 0:
                return -1
            if v.lo == 0 and v.hi == 0:
                return 0
        return None

    def cmp1(self, op, a, b):
        if op == 'in':
            if not isinstance(b, list):
                raise FlkError("'in' needs a list on the right")
            res = False
            for x in b:
                r = self.cmp1('=', a, x)
                if r is True:
                    return True
                if r is None:
                    res = None
            return res
        if isinstance(a, list) or isinstance(b, list):
            if op not in ('=', '!='):
                raise FlkError('lists can only be compared with = or !=')
            if a is None or b is None:
                return None
            if not (isinstance(a, list) and isinstance(b, list)):
                raise FlkError('a list is compared with a single value')
            if len(a) != len(b):
                return op == '!='
            r = True
            for x, y in zip(a, b):
                q = self.cmp1('=', x, y)
                if q is False:
                    r = False
                    break
                if q is None:
                    r = None
            return r if op == '=' else (None if r is None else not r)
        if isinstance(a, str) and isinstance(b, str) and op in ('=', '!='):  # letters of a string
            return (a == b) == (op == '=')
        if isinstance(a, (QC, CI)) or isinstance(b, (QC, CI)):
            if op not in ('=', '!='):
                a, b = creal(a), creal(b)
                if isinstance(a, (QC, CI)) or isinstance(b, (QC, CI)):
                    unreal = any(z.im != 0 if isinstance(z, QC) else z.im.lo > 0 or z.im.hi < 0 for z in (a, b) if isinstance(z, (QC, CI)))
                    raise (NoValue if unreal else FlkError)('complex numbers cannot be ordered')
                return self.cmp1(op, a, b)
            d = self.arith('-', a, b)
            if isinstance(d, (QC, CI)):
                re = d.re
                im = d.im
                r1 = self.cmp1('=', re, self.num(0))
                r2 = self.cmp1('=', im, self.num(0))
                r = False if (r1 is False or r2 is False) else (True if (r1 and r2) else None)
            else:
                r = self.cmp1('=', d, self.num(0))
            return r if op == '=' else (None if r is None else not r)
        if a is None or b is None:
            return None  # one side is undecided, and that is not false
        if isinstance(a, bool) or isinstance(b, bool):
            if not (isinstance(a, bool) and isinstance(b, bool)):
                raise FlkError('a truth value is compared with a number')
            if op == '=':
                return a == b
            if op == '!=':
                return a != b
            raise FlkError('truth values cannot be ordered')
        if self.mode == 'exact' and is_real_exact(a) and is_real_exact(b):
            return {'=': a == b, '!=': a != b, '<': a < b, '<=': a <= b, '>': a > b, '>=': a >= b}[op]
        if isinstance(a, polys.Known) or isinstance(b, polys.Known):
            p, q = (v.exact if isinstance(v, polys.Known) else Fraction(v.lo) if isinstance(v, I) and v.lo == v.hi and math.isfinite(v.lo) else v
                    for v in (a, b))
            if is_real_exact(p) and is_real_exact(q):
                return {'=': p == q, '!=': p != q, '<': p < q, '<=': p <= q, '>': p > q, '>=': p >= q}[op]
        A, B = I.of(a), I.of(b)
        if op == '=':
            return iv.eq(A, B)
        if op == '!=':
            r = iv.eq(A, B)
            return None if r is None else not r
        if op == '<':
            return iv.lt(A, B)
        if op == '<=':
            return iv.le(A, B)
        if op == '>':
            return iv.lt(B, A)
        if op == '>=':
            return iv.le(B, A)
        raise FlkError('bad comparison %s' % op)

    def lives(self, part, envs):
        """A part of a filter without a value at every item is a mistake, not a reason for the count 0."""
        for env in envs:
            try:
                self.ev(part, env)
            except NOWHERE:
                continue
            except (Inexact, Inconclusive):
                pass
            except FlkError as ex:
                if 'out of range' not in str(ex):  # w[3] behind len(w) > 3
                    raise
            self.letcache[('lives', id(part))] = part
            return
        raise FlkError('a part of the filter has no value for any item: nothing can satisfy it or fail it')

    # ---------------------------------------------------------- elementary
    def real_fn(self, name, x, exact=None):
        if isinstance(x, list):
            return [self.real_fn(name, y, exact) for y in x]
        if isinstance(x, (QC, CI)):
            x2 = creal(x)
            if isinstance(x2, (QC, CI)):
                return self.complex_fn(name, x2)
            x = x2
        if self.mode == 'exact':
            if isinstance(x, I):
                raise Inexact(name)
            if exact is not None:
                r = exact(Fraction(x))
                if r is not None:
                    return r
            raise Inexact(name)
        return getattr(iv, name)(I.of(x))

    def has_value(self, c, env):
        """The condition c came out true by enclosures, but one of them lay across the edge of a domain. Has c a value at
        this point? True, False or None (cannot be decided)."""
        exact = self._child('exact', {})
        point = {n: Fraction(v.lo) if isinstance(v, I) and v.lo == v.hi and math.isfinite(v.lo) else v for n, v in env.items()}

        def sign(u):
            for ev, here in ((exact, point), (self, env)):
                try:
                    v = creal(ev.ev(u, dict(here)))
                    if isinstance(v, (int, Fraction)):
                        return (v > 0) - (v < 0)
                    return None if not isinstance(v, I) or v.lo <= 0 <= v.hi else 1 if v.lo > 0 else -1
                except Inexact:
                    continue
                except NOWHERE:
                    return 'no value'
            return None

        def every(vs):
            vs = list(vs)
            return False if False in vs else None if None in vs else True

        def walk(e):
            if isinstance(e, list):
                return every(map(walk, e))
            if not isinstance(e, tuple) or not e or e[0] in ('num', 'name', 'str', 'const'):
                return True
            if e[0] == 'comp':
                return None
            u, least = None, 1
            if e[0] == 'bin' and e[1] == '/':
                u, least = e[3], 0
            elif e[0] == 'bin' and e[1] == '^' and e[3][0] != 'num':
                u = e[2]
            elif e[0] == 'bin' and e[1] == '^' and (e[3][1] < 0 or e[3][1].denominator != 1):
                u, least = e[2], 0 if e[3][1].denominator % 2 else 1
            elif e[0] == 'call' and e[1] in ('log', 'ln', 'log2', 'log10'):
                u = e[2][0]
            elif e[0] == 'call' and e[1] == 'sqrt':
                u, least = e[2][0], -1
            here = True
            if u is not None:
                s = sign(u)
                here = None if s is None else False if s == 'no value' else s != 0 if least == 0 else s >= 0 if least < 0 else s > 0
            return every([here] + [walk(p) for p in e[1:] if isinstance(p, (tuple, list))])
        return walk(symdiff.inline(c, self.defs, self.lets))

    def complex_fn(self, name, z):
        if self.mode == 'exact':
            raise Inexact(name)
        z = z if isinstance(z, CI) else CI(z.re, z.im)
        if name == 'exp':
            return self.cexp(z)
        if name == 'log':
            return self.clog(z)
        if name == 'sqrt':
            return self.carith('^', z, CI(I.of(Fraction(1, 2)), I(0.0)))
        raise FlkError('%s is not defined for complex numbers here' % name)

    def b_sqrt(self, x):
        if self.mode == 'exact' and is_real_exact(x) and x < 0:
            return QC(0, self.eroot(Fraction(-x), Fraction(1, 2)))
        if self.mode != 'exact' and isinstance(x, I) and x.hi < 0:
            return CI(I(0.0), iv.sqrt(-x))
        return self.real_fn('sqrt', x, lambda q: self.eroot(q, Fraction(1, 2)) if q >= 0 else None)

    def b_cbrt(self, x):
        if self.mode == 'exact':
            return self.eroot(Fraction(x), Fraction(1, 3))
        return self.iarith('^', I.of(x), I.of(Fraction(1, 3)), Fraction(1, 3))

    def b_root(self, x, n):
        n = self.as_int(n)
        if self.mode == 'exact':
            return self.eroot(Fraction(x), Fraction(1, n))
        return self.iarith('^', I.of(x), I.of(Fraction(1, n)), Fraction(1, n))

    def b_exp(self, x):
        return self.real_fn('exp', x, lambda q: Fraction(1) if q == 0 else None)

    def b_log(self, x, base=None):
        if base is not None:
            if self.mode == 'exact':
                if is_real_exact(x) and x <= 0:
                    raise NoValue('log of non-positive')
                r = _exact_log(Fraction(x), Fraction(base))
                if r is not None:
                    return r
                raise Inexact('log')
            return self.arith('/', self.b_log(x), self.b_log(base))
        if self.mode == 'exact' and is_real_exact(x) and x <= 0:
            raise NoValue('log of non-positive')
        return self.real_fn('log', x, lambda q: Fraction(0) if q == 1 else None)

    b_ln = b_log

    def b_log2(self, x):
        return self.b_log(x, self.num(2))

    def b_log10(self, x):
        return self.b_log(x, self.num(10))

    def b_sin(self, x):
        return self.real_fn('sin', x, lambda q: Fraction(0) if q == 0 else None)

    def b_cos(self, x):
        return self.real_fn('cos', x, lambda q: Fraction(1) if q == 0 else None)

    def b_tan(self, x):
        return self.real_fn('tan', x, lambda q: Fraction(0) if q == 0 else None)

    def b_cot(self, x):
        return self.arith('/', self.b_cos(x), self.b_sin(x))

    def b_sec(self, x):
        return self.arith('/', self.num(1), self.b_cos(x))

    def b_csc(self, x):
        return self.arith('/', self.num(1), self.b_sin(x))

    b_cosec = b_csc

    def b_asin(self, x):
        return self.real_fn('asin', x, lambda q: Fraction(0) if q == 0 else None)

    def b_acos(self, x):
        return self.real_fn('acos', x, lambda q: None)

    def b_atan(self, x):
        return self.real_fn('atan', x, lambda q: Fraction(0) if q == 0 else None)

    def b_sinh(self, x):
        return self.arith('/', self.arith('-', self.b_exp(x), self.b_exp(self.arith('*', self.num(-1), x))), self.num(2))

    def _imaginary_cosh(self, arg, env):
        """cosh(i*pi*q) = cos(pi*q). Match exact products only, never rounded angles."""
        from .attain import COS

        def product(e, scope, depth=0):
            if depth > 60:
                return None
            if e[0] == 'num':
                return Fraction(e[1]), 0, 0
            if e[0] == 'name':
                n = e[1]
                if n in scope:
                    v = scope[n]
                    return (Fraction(v), 0, 0) if type(v) in (int, Fraction) else None
                if n in self.lets:
                    return product(self.lets[n], self.definition_env(scope), depth + 1)
                if n in ('i', 'pi'):
                    return Fraction(1), int(n == 'i'), int(n == 'pi')
            if e[0] == 'neg':
                a = product(e[1], scope, depth + 1)
                return (-a[0], *a[1:]) if a else None
            if e[0] == 'bin' and e[1] in ('*', '/'):
                a = product(e[2], scope, depth + 1)
                if a is None:
                    return None
                b = product(e[3], scope, depth + 1)
                if b is not None:
                    if e[1] == '*':
                        return a[0]*b[0], a[1]+b[1], a[2]+b[2]
                    if b[0] and b[1:] == (0, 0):
                        return a[0]/b[0], a[1], a[2]
            return None

        term = product(arg, env)
        if term is not None and term[1:] == (1, 1):
            q = term[0] % 2
            value = COS.get(min(q, 2-q))
            if value is not None:
                return Fraction(value)
        return None

    def b_cosh(self, x):
        return self.arith('/', self.arith('+', self.b_exp(x), self.b_exp(self.arith('*', self.num(-1), x))), self.num(2))

    def b_abs(self, x):
        if isinstance(x, list):
            return self.b_norm(x)
        if isinstance(x, QC):
            return self.b_sqrt(x.re ** 2 + x.im ** 2)
        if isinstance(x, CI):
            return self.cabs(x)
        if self.mode == 'exact':
            return abs(x)
        return iv.iabs(I.of(x))

    def b_floor(self, x):
        if self.mode == 'exact':
            return Fraction(math.floor(Fraction(x)))
        if is_real_exact(x):
            return Fraction(math.floor(Fraction(x)))
        X = I.of(x)
        if math.isfinite(X.lo) and math.isfinite(X.hi) and math.floor(X.lo) == math.floor(X.hi):
            # the whole enclosure lies in one unit interval: the floor is that whole number exactly,
            # so later arithmetic and comparisons with it stay exact; it rests on the enclosure (BOUNDED)
            self.flags.add('BOUNDED')
            return Fraction(math.floor(X.lo))
        return iv.floor(X)

    def b_ceil(self, x):
        return self.arith('*', self.num(-1), self.b_floor(self.arith('*', self.num(-1), x)))

    def b_frac(self, x):
        if self.mode == 'exact':
            return Fraction(x) - math.floor(Fraction(x))
        X = I.of(x)
        if math.floor(X.lo) == math.floor(X.hi):
            return X - iv.floor(X)
        return I(0.0, 1.0)

    def b_sgn(self, x):
        if self.mode == 'exact':
            return Fraction((x > 0) - (x < 0))
        X = I.of(x)
        if X.lo > 0:
            return I(1.0)
        if X.hi < 0:
            return I(-1.0)
        if X.lo == 0 == X.hi:
            return I(0.0)
        return I(-1.0, 1.0)

    def several(self, name, xs):
        if len(xs) == 1 and not isinstance(xs[0], list):
            raise FlkError('%s needs a list or at least two numbers' % name)

    def b_min(self, *xs):
        self.several('min', xs)
        if len(xs) == 1 and isinstance(xs[0], list):
            xs = xs[0]
        return self.extremum(list(xs), 'min')

    def b_max(self, *xs):
        self.several('max', xs)
        if len(xs) == 1 and isinstance(xs[0], list):
            xs = xs[0]
        return self.extremum(list(xs), 'max')

    # ---------------------------------------------------------- complex helpers
    def b_re(self, z):
        if isinstance(z, (QC, CI)):
            return z.re
        return z

    def b_im(self, z):
        if isinstance(z, (QC, CI)):
            return z.im
        return self.num(0)

    def b_conj(self, z):
        if isinstance(z, QC):
            return creal(QC(z.re, -z.im))
        if isinstance(z, CI):
            return creal(CI(z.re, -z.im))
        return z

    def b_arg(self, z):
        if self.mode == 'exact':
            raise Inexact('arg')
        z = z if isinstance(z, CI) else CI(I.of(z), I(0.0))
        return self.carg(z)

    def b_cis(self, t):
        if self.mode == 'exact':
            if t == 0:
                return Fraction(1)
            raise Inexact('cis')
        T = I.of(t)
        return CI(iv.cos(T), iv.sin(T))
