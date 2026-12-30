"""Parse a term f(k) into a sum of monomials

    c * s^k * exp(al*k) * P(k)/Q(k) * prod (a*k + b)!^e * log(k)^L

c: interval constant; s, al: rationals; P, Q: polynomials in k over Q (lowest first);
(a, b, e): integers, a >= 1.  Only k, integer literals, + - * / ** ^, factorial, exp, log/ln
and the constant e are accepted; anything else is refused.
"""
import ast
from fractions import Fraction

from ..core import Refusal
from .interval import Iv, exp_iv, log_iv


# ---------- polynomials over Q ----------

def ptrim(p):
    p = list(p)
    while p and p[-1] == 0:
        p.pop()
    return p


def padd(a, b, cb=1):
    n = max(len(a), len(b))
    return ptrim([(a[i] if i < len(a) else 0) + cb * (b[i] if i < len(b) else 0) for i in range(n)])


def pmul(a, b):
    if not a or not b:
        return []
    o = [Fraction(0)] * (len(a) + len(b) - 1)
    for i, x in enumerate(a):
        if x:
            for j, y in enumerate(b):
                o[i + j] += x * y
    return ptrim(o)


def pval(p, x):
    v = 0
    for c in reversed(p):
        v = v * x + c
    return v


def pdivmod(a, b):
    a, b = [Fraction(x) for x in ptrim(a)], ptrim(b)
    q = [Fraction(0)] * max(len(a) - len(b) + 1, 0)
    for k in range(len(q) - 1, -1, -1):
        c = a[k + len(b) - 1] / b[-1]
        q[k] = c
        for j, y in enumerate(b):
            a[k + j] -= c * y
    return ptrim(q), ptrim(a)


def pgcd(a, b):
    a, b = ptrim(a), ptrim(b)
    while b:
        a, b = b, pdivmod(a, b)[1]
    return [x / a[-1] for x in a]


def pcompose_affine(p, u, v):
    """p(u*x + v)."""
    out, pw = [], [Fraction(1)]
    for c in p:
        out = padd(out, [c * x for x in pw])
        pw = pmul(pw, [Fraction(v), Fraction(u)])
    return out


def reduce_rat(P, Q):
    P, Q = ptrim(P), ptrim(Q)
    if not P:
        return [], [Fraction(1)]
    g = pgcd(P, Q)
    if len(g) > 1:
        P, Q = pdivmod(P, g)[0], pdivmod(Q, g)[0]
    lc = Q[-1]
    return [x / lc for x in P], [x / lc for x in Q]


# ---------- monomials ----------

class Mono:
    __slots__ = ('c', 's', 'al', 'P', 'Q', 'f', 'L')

    def __init__(self, c=None, s=1, al=0, P=None, Q=None, f=(), L=0):
        self.c = Iv(1) if c is None else c
        self.s, self.al = Fraction(s), Fraction(al)
        self.P = [Fraction(1)] if P is None else P
        self.Q = [Fraction(1)] if Q is None else Q
        self.f, self.L = tuple(sorted(f)), L

    def key(self):
        return (self.s, self.al, self.f, self.L)

    def trivial(self):
        return self.key() == (1, 0, (), 0)

    def mul(self, o):
        fs = {}
        for a, b, e in self.f + o.f:
            fs[(a, b)] = fs.get((a, b), 0) + e
        P, Q = reduce_rat(pmul(self.P, o.P), pmul(self.Q, o.Q))
        return Mono(self.c * o.c, self.s * o.s, self.al + o.al, P, Q,
                    [(a, b, e) for (a, b), e in fs.items() if e], self.L + o.L)

    def inv(self):
        if not ptrim(self.P) or self.s == 0 or (self.c.lo <= 0 <= self.c.hi):
            raise Refusal('division by zero (or by an interval containing 0)')
        P, Q = reduce_rat(self.Q, self.P)
        return Mono(self.c.inv(), 1 / self.s, -self.al, P, Q, [(a, b, -e) for a, b, e in self.f], -self.L)

    def to_dict(self):
        return {'c': (self.c.lo, self.c.hi), 's': self.s, 'al': self.al, 'P': list(self.P), 'Q': list(self.Q),
                'f': [list(x) for x in self.f], 'L': self.L}


def normalize(ms):
    """Fold exact constants into P and add monomials with equal keys (rational parts added exactly)."""
    groups, out = {}, []
    for m in ms:
        if not ptrim(m.P):
            continue
        if m.c.exact():
            m = Mono(Iv(1), m.s, m.al, [x * m.c.lo for x in m.P], m.Q, m.f, m.L)
            k = m.key()
            if k in groups:
                g = groups[k]
                P, Q = reduce_rat(padd(pmul(g.P, m.Q), pmul(m.P, g.Q)), pmul(g.Q, m.Q))
                groups[k] = Mono(Iv(1), g.s, g.al, P, Q, g.f, g.L)
            else:
                groups[k] = m
        else:
            out.append(m)
    return [g for g in groups.values() if ptrim(g.P)] + out


# ---------- parser ----------

E_MARK = 'e'
ALLOWED_CALLS = {'factorial', 'fact', 'exp', 'log', 'ln'}


def const_value(ms):
    """Iv if the sum is a constant, else None."""
    tot = Iv(0)
    for m in normalize(ms) if all(x.c.exact() for x in ms) else ms:
        if not m.trivial() or len(m.Q) != 1 or len(ptrim(m.P)) > 1:
            return None
        tot = tot + m.c * (ptrim(m.P)[0] / m.Q[0] if ptrim(m.P) else 0)
    return tot


def affine(ms):
    """(alpha, beta) rationals if the sum is alpha*k + beta exactly, else None."""
    ms = normalize(ms)
    if not ms:
        return (Fraction(0), Fraction(0))
    if len(ms) != 1 or not ms[0].trivial() or len(ms[0].Q) != 1 or len(ms[0].P) > 2:
        return None
    # Only exact scalars were folded into P. A residual interval cannot be dropped.
    if not ms[0].c.exact() or ms[0].c.lo != 1:
        return None
    P = [x / ms[0].Q[0] for x in ms[0].P] + [Fraction(0)] * 2
    return P[1], P[0]


def _mul(A, B):
    if len(A) * len(B) > 400:
        raise Refusal('expression too large')
    return normalize([a.mul(b) for a in A for b in B])


_GUARDS = []      # domain conditions recorded before any simplification: ('nz', P) or ('ge', P)


def _inv(A):
    A = normalize(A)
    if len(A) == 1:
        _GUARDS.append(('nz', list(A[0].P)))
        if A[0].L:
            _GUARDS.append(('nz', [Fraction(-1), Fraction(1)]))     # log(k) = 0 at k = 1
        return [A[0].inv()]
    if A and all(m.trivial() and m.c.exact() for m in A):
        _GUARDS.append(('nz', list(normalize(A)[0].P)))                    # one rational function after normalize
    raise Refusal('cannot divide by this sum (only by a rational function of k or a single product)')


def _pow(A, Bn):
    if A == E_MARK:
        return _exp(Bn)
    n = const_value(Bn)
    if n is not None and n.exact() and n.lo.denominator == 1:
        n = int(n.lo)
        if abs(n) > 64:
            raise Refusal('exponent too large')
        out = [Mono()]
        for _ in range(abs(n)):
            out = _mul(out, A)
        return _inv(out) if n < 0 else out
    base, af = const_value(A), affine(Bn)
    if base is not None and base.exact() and base.lo != 0 and af is not None \
            and af[0].denominator == 1 and af[1].denominator == 1:
        c, a1, b = base.lo, int(af[0]), int(af[1])
        return [Mono(Iv(c) ** b, s=c ** a1)]
    raise Refusal('unsupported power (allowed: integer powers, rational ** (integer*k + integer), e ** ...)')


def _exp(A):
    v = const_value(A)
    if v is not None:
        return [Mono(exp_iv(v))]
    af = affine(A)
    if af is None:
        raise Refusal('exp of a non-affine argument is not supported')
    return [Mono(exp_iv(af[1]), al=af[0])]


def _log(A):
    v = const_value(A)
    if v is not None:
        if v.lo <= 0:
            raise Refusal('log of a non-positive constant')
        return [Mono(log_iv(v))]
    af = affine(A)
    if af is None or af[1] != 0 or af[0] <= 0:
        raise Refusal('log is supported only for positive constants and c*k')
    _GUARDS.append(('pos', [Fraction(0), af[0]]))                    # c k > 0
    out = [Mono(L=1)]
    if af[0] != 1:
        out.append(Mono(log_iv(af[0])))
    return out


def _fact(A):
    af = affine(A)
    if af is None or af[0].denominator != 1 or af[1].denominator != 1 or af[0] < 0:
        raise Refusal('factorial needs an argument a*k + b with integers a >= 0, b')
    a, b = int(af[0]), int(af[1])
    _GUARDS.append(('ge', [Fraction(b), Fraction(a)]))
    if a == 0:
        if b < 0:
            raise Refusal('factorial of a negative integer')
        v = 1
        for i in range(2, b + 1):
            v *= i
        return [Mono(Iv(v))]
    return [Mono(f=[(a, b, 1)])]


def _ev(node):
    if isinstance(node, ast.Expression):
        return _ev(node.body)
    if isinstance(node, ast.Constant) and type(node.value) is int:
        return [Mono(Iv(node.value))]
    if isinstance(node, ast.Name):
        if node.id == 'k':
            return [Mono(P=[Fraction(0), Fraction(1)])]
        if node.id == 'e':
            return E_MARK
        raise Refusal('unknown name %r (the summation variable is k)' % node.id)
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.USub, ast.UAdd)):
        v = _val(node.operand)
        return v if isinstance(node.op, ast.UAdd) else _mul([Mono(Iv(-1))], v)
    if isinstance(node, ast.BinOp):
        if isinstance(node.op, ast.Pow):
            base = _ev(node.left)
            return _pow(base, _val(node.right))
        A, B = _val(node.left), _val(node.right)
        if isinstance(node.op, ast.Add):
            return normalize(A + B)
        if isinstance(node.op, ast.Sub):
            return normalize(A + _mul([Mono(Iv(-1))], B))
        if isinstance(node.op, ast.Mult):
            return _mul(A, B)
        if isinstance(node.op, ast.Div):
            return _mul(A, _inv(B))
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in ALLOWED_CALLS \
            and len(node.args) == 1 and not node.keywords:
        A = _val(node.args[0])
        return {'factorial': _fact, 'fact': _fact, 'exp': _exp, 'log': _log, 'ln': _log}[node.func.id](A)
    raise Refusal('unsupported syntax in the term: %s' % type(node).__name__)


def _val(node):
    v = _ev(node)
    return _exp([Mono()]) if v == E_MARK else v


def parse_term(text):
    if not isinstance(text, str) or len(text) > 2000:
        raise Refusal('term must be a string of at most 2000 characters')
    try:
        tree = ast.parse(text.replace('^', '**'), mode='eval')
    except SyntaxError as e:
        raise Refusal('syntax error in the term: %s' % e.msg)
    _GUARDS.clear()
    return normalize(_val(tree))


def parse_term_guarded(text):
    """(monomials, guards): every guard must hold at every integer k >= k0 for the term to be defined."""
    ms = parse_term(text)
    return ms, list(_GUARDS)
