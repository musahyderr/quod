"""Back-translation: say in plain English what a Quod program asks, so that a second reader
(a person or a different AI) can compare it with the question. No answer is computed or shown.

Usage:
  python -I -B tools/explain.py FILE.quod [ids]
  python -I -B tools/explain.py --compare QUESTIONS.md FILE.quod [OUT.html]
      writes one page with the question text on the left and the program in English on the right
      (default OUT: reports/compare/<FILE>.html). QUESTIONS may also be data/clean/<PAPER>.jsonl;
      only its question text and options are read, never its keys.
"""
import html
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from quod import symdiff, integer_window
from quod.parse import parse_expr, FlkSyntaxError
from quod.evaluate import FlkError
from quod.guard import conjuncts
from quod.program import DEFC_RE, LETC_RE, DEF_RE, LET_RE, FIND_RE, ODE_RE, READING_RE, DERIVED_RE, split_top, expect_items, warnings_of, Question

PREC = {'+': 5, '-': 5, '*': 6, '/': 6, '^': 8}
ATOM, PHRASE = 9, 0

PHRASES = {
    'dist': 'the distance between {0} and {1}', 'midpoint': 'the midpoint of {0} and {1}',
    'centroid': 'the centroid of the triangle {0}, {1}, {2}', 'area3': 'the area of the triangle {0}, {1}, {2}',
    'line_value': 'the left-hand side of the line [a, b, c] = {1} (ax + by + c) at the point {0}',
    'line_dist': 'the distance from the point {0} to the line ax + by + c = 0 with [a, b, c] = {1}',
    'on_line': 'the point {0} lies on the line ax + by + c = 0 with [a, b, c] = {1}',
    'foot': 'the foot of the perpendicular from {0} to the line ax + by + c = 0 with [a, b, c] = {1}',
    'reflect': 'the mirror image of {0} in the line ax + by + c = 0 with [a, b, c] = {1}',
    'line_through': 'the line through {0} and {1}', 'slope': 'the slope of the line through {0} and {1}',
    'proj': 'the projection of {0} on {1}', 'unit': 'the unit vector along {0}', 'box': 'the scalar triple product of {0}, {1}, {2}',
    'angle': 'the angle between the vectors {0} and {1}', 'dot': 'the dot product of {0} and {1}', 'cross': 'the cross product of {0} and {1}',
    'norm': 'the length of {0}', 'line_point_dist': 'the distance from {0} to the line through {1} with direction {2}',
    'skew_dist': 'the shortest distance between the line through {0} with direction {1} and the line through {2} with direction {3}',
    'foot3': 'the foot of the perpendicular from {0} to the line through {1} with direction {2}',
    'point_on3': 'the point {0} lies on the line through {1} with direction {2}',
    'common_perp': 'the common perpendicular direction of the lines with directions {1} and {3}',
    'plane_dist': 'the distance from {0} to the plane with normal {1} and constant {2}',
    'ap': 'term number {2} of the AP with first term {0} and common difference {1}',
    'gp': 'term number {2} of the GP with first term {0} and common ratio {1}',
    'ap_sum': 'the sum of the first {2} terms of the AP with first term {0} and common difference {1}',
    'prob': 'the probability {0} favourable out of {1}', 'pairs_on': 'all ordered pairs of elements of {0}',
    'relations': 'all relations on {0}', 'reflexive': '{0} is reflexive on {1}', 'symmetric': '{0} is symmetric',
    'transitive': '{0} is transitive', 'equivalence': '{0} is an equivalence relation on {1}',
    'consistent': 'the system with matrix {0} and right side {1} has a solution',
    'infinitely_many': 'the system with matrix {0} and right side {1} has infinitely many solutions',
    'infinitely_many_sq': 'the system with matrix {0} and right side {1} has infinitely many solutions',
    'cramer_zero': 'every Cramer determinant of the system with matrix {0} and right side {1} is zero',
    'ecc_ellipse': 'the eccentricity of the ellipse with semi-axes {0} (major) and {1} (minor)',
    'ecc_hyperbola': 'the eccentricity of the hyperbola with semi-axes {0} (transverse) and {1} (conjugate)',
    'latus_ellipse': 'the latus rectum of the ellipse with semi-axes {0} (major) and {1} (minor)',
    'latus_hyperbola': 'the latus rectum of the hyperbola with semi-axes {0} (transverse) and {1} (conjugate)',
    'asec': 'the principal value of arcsec({0})', 'acsc': 'the principal value of arccosec({0})', 'acosec': 'the principal value of arccosec({0})',
    'acot': 'the value of arccot({0}) in (0, pi)', 'asin': 'the principal value of arcsin({0})', 'acos': 'the principal value of arccos({0})',
    'atan': 'the principal value of arctan({0})', 'sqrt': 'the square root of {0}', 'cbrt': 'the cube root of {0}', 'root': 'the {1}-th root of {0}',
    'floor': 'the greatest integer not above {0}', 'ceil': 'the least integer not below {0}', 'frac': 'the fractional part of {0}',
    'ln': 'the natural logarithm of {0}', 'log2': 'the base-2 logarithm of {0}', 'log10': 'the base-10 logarithm of {0}',
    'sgn': 'the sign of {0}', 'C': 'the number of ways to choose {1} from {0}', 'P': 'the number of ordered arrangements of {1} from {0}',
    'fact': '{0} factorial', 'gcd': 'the greatest common divisor of {*}', 'lcm': 'the least common multiple of {*}',
    'mod': 'the remainder of {0} divided by {1}', 'vp': 'the exponent of the prime {1} in {0}', 'divisors': 'the divisors of {0}',
    'isprime': '{0} is prime', 'len': 'the number of items in {0}', 'sort': '{0} in increasing order', 'set': 'the distinct items of {0}',
    'permutations': 'all arrangements of {0}', 'tuples': 'all sequences of length {1} from {0}', 'pairs': 'all pairs from {0} and {1}',
    'concat': 'the items of {*} together', 'sumlist': 'the sum of the items of {0}', 'mean': 'the mean of {0}', 'variance': 'the variance of {0}',
    'wmean': 'the mean of the values {0} with frequencies {1}', 'wvariance': 'the variance of the values {0} with frequencies {1}',
    'det': 'the determinant of {0}', 'adj': 'the adjugate of {0}', 'inv': 'the inverse of {0}', 'transpose': 'the transpose of {0}',
    'trace': 'the trace of {0}', 'rank': 'the rank of {0}', 'diag': 'the diagonal matrix with entries {*}',
    'linsolve': 'the solution of the linear system with matrix {0} and right side {1}', 're': 'the real part of {0}', 'im': 'the imaginary part of {0}',
    'conj': 'the complex conjugate of {0}', 'arg': 'the principal argument of {0}', 'num': 'the numerator of {0} in lowest terms',
    'den': 'the denominator of {0} in lowest terms', 'rat': 'the simple fraction equal to {0}', 'int': 'the integer equal to {0}',
    'intrel': 'the integers [p, q] with {0} = p + q*({1})', 'localmaxima': 'the points where {0} has a local maximum',
    'localminima': 'the points where {0} has a local minimum', 'pos': 'the position (from 0) of {1} in the arrangement {0}',
    'together': 'the members of {1} stand together in {0}', 'adjacent': '{1} and {2} stand next to each other in {0}',
    'require': '{1}, provided that {0}', 'min': 'the smallest of {*}', 'max': 'the largest of {*}',
}
REL = {'=': 'equals', '!=': 'is not equal to', '<': 'is less than', '<=': 'is at most', '>': 'is greater than',
       '>=': 'is at least', 'in': 'is one of'}


def ordinal(n):
    return '%d%s' % (n, 'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th'))


def words(xs):
    xs = list(xs)
    return xs[0] if len(xs) == 1 else ', '.join(xs[:-1]) + ' and ' + xs[-1]


def say(e):
    return _say(e)[0]


def wrap(e, prec):
    s, p = _say(e)
    return '(%s)' % s if p < prec else s


def _say(e):
    """(English or formula text, binding strength)."""
    t = e[0]
    if t == 'num':
        q = e[1]
        return (str(q.numerator), ATOM) if q.denominator == 1 else ('%d/%d' % (q.numerator, q.denominator), PREC['/'])
    if t in ('name', 'str'):
        return e[1], ATOM
    if t == 'neg':
        return '-' + wrap(e[1], 7), PREC['-']
    if t == 'bin':
        op, p = e[1], PREC[e[1]]
        a, b = wrap(e[2], p + (op == '^')), wrap(e[3], p + (op != '^'))
        return a + (op if op in '*^/' else ' %s ' % op) + b, p
    if t == 'list':
        return '[%s]' % ', '.join(say(x) for x in e[1]), ATOM
    if t == 'index':
        k = e[2]
        # the program counts from 0; say it as a person would, so an off-by-one is visible
        at = ordinal(int(k[1]) + 1) if k[0] == 'num' and k[1].denominator == 1 else say(k) + ' counted from 0'
        return '%s[%s]' % (wrap(e[1], ATOM), at), ATOM
    if t == 'range':
        return 'the whole numbers from %s to %s' % (say(e[1]), say(e[2])), PHRASE
    if t == 'cmp':
        out = []
        for op, a, b in zip(e[1], e[2], e[2][1:]):
            truth = [x[0] in ('cmp', 'and', 'or', 'not') for x in (a, b)]
            l, rr = ('(%s)' % say(x) if w else say(x) for x, w in zip((a, b), truth))
            rel = 'exactly when' if op == '=' and all(truth) else REL[op]
            out.append('%s %s %s' % (l, rel, rr))
        return ' and '.join(out), PHRASE
    if t in ('and', 'or'):
        return '%s %s %s' % tuple([side(e[1], t), t, side(e[2], t)]), PHRASE
    if t == 'not':
        return 'it is not true that ' + say(e[1]), PHRASE
    if t == 'comp':
        return comp(e), PHRASE
    if t == 'call':
        return call(e[1], e[2])
    return str(e), PHRASE


def side(e, joiner):
    return '(%s)' % say(e) if e[0] in ('and', 'or') and e[0] != joiner else say(e)


def comp(e):
    _, agg, body, gens, cond = e
    over = []
    for v, it in gens:
        v = v if isinstance(v, str) else '(%s)' % ', '.join(v)
        over.append('%s from %s to %s' % (v, say(it[1]), say(it[2])) if it[0] == 'range' else '%s in %s' % (v, say(it)))
    rng = ', '.join('for ' + o for o in over) + (', where %s' % say(cond) if cond else '')
    word = {'sum': 'the sum of', 'prod': 'the product of', 'count': 'how many times', 'list': 'the list of', 'set': 'the distinct values of',
            'max': 'the largest of', 'min': 'the smallest of'}
    if agg == 'count':
        if body[0] in ('cmp', 'and', 'or', 'not'):
            return 'how many times it is true that %s, %s' % (say(body), rng)
        return 'the number of choices %s %s' % (say(body), rng)
    if agg == 'all':
        return '(%s: it is always true that %s)' % (rng, say(body))
    if agg == 'any':
        return '(%s: it is true at least once that %s)' % (rng, say(body))
    return '%s %s %s' % (word[agg], say(body), rng)


def over(r):
    """The range `x` or `x, lo, hi` of a claim"""
    return 'every real %s' % say(r[0]) if len(r) == 1 else 'every %s with %s < %s < %s' % (say(r[0]), say(r[1]), say(r[0]), say(r[2]))


def call(f, a):
    if f == 'abs' and len(a) == 1:
        return '|%s|' % say(a[0]), ATOM
    if f == 'integral' and len(a) == 4:
        return 'the integral of %s d%s from %s to %s' % (wrap(a[0], 6), say(a[1]), say(a[2]), say(a[3])), PHRASE
    if f == 'deriv' and len(a) in (3, 4):
        n = '' if len(a) == 3 else ' (order %s)' % say(a[3])
        return 'the derivative%s of %s with respect to %s, at %s = %s' % (n, wrap(a[0], 5), say(a[1]), say(a[1]), say(a[2])), PHRASE
    if f == 'limit' and len(a) in (3, 4):
        sd = '' if len(a) == 3 else {'1': ' from the right', '-1': ' from the left'}.get(say(a[3]), ' side ' + say(a[3]))
        return 'the limit of %s as %s tends to %s%s' % (wrap(a[0], 5), say(a[1]), say(a[2]), sd), PHRASE
    if f == 'limseq':
        return 'the limit of %s as %s tends to infinity' % (wrap(a[0], 5), say(a[1])), PHRASE
    if f == 'suminf':
        return 'the infinite sum of %s for %s = %s, %s + 1, ...' % (wrap(a[0], 5), say(a[1]), say(a[2]), say(a[2])), PHRASE
    if f == 'roots':
        r = '' if len(a) == 2 else ' between %s and %s' % (say(a[2]), say(a[3]))
        return 'the real roots, in increasing order, of %s = 0 in %s%s' % (say(a[0]), say(a[1]), r), PHRASE
    if f == 'coeffs':
        return 'the coefficients (constant term first) of %s as a polynomial in %s of degree %s' % (say(a[0]), say(a[1]), say(a[2])), PHRASE
    if f == 'area2' and len(a) == 7:
        return 'the area of the region of points (%s, %s) with %s from %s to %s and %s from %s to %s where %s' % (
            say(a[1]), say(a[4]), say(a[1]), say(a[2]), say(a[3]), say(a[4]), say(a[5]), say(a[6]), say(a[0])), PHRASE
    if f == 'antiderivative' and len(a) in (3, 5):
        return 'the derivative of %s is %s for %s' % (wrap(a[0], 5), say(a[1]), over(a[2:])), PHRASE
    if f == 'closed_form' and len(a) in (2, 3):
        return ('%s is exactly %s' % (wrap(a[0], 5), say(a[1])) if len(a) == 2 else '%s is within %s of %s' % (wrap(a[0], 5), say(a[2]), say(a[1]))), PHRASE
    if f == 'telescope' and len(a) in (3, 4):
        k = say(a[2])
        return '%s at %s + 1 minus the same at %s is %s for every whole number %s >= %s' % (wrap(a[0], 5), k, k, say(a[1]), k, say(a[3]) if len(a) == 4 else 1), PHRASE
    if f == 'substitution' and len(a) == 3:
        return 'the substitution by %s turns %s into %s, limits included' % (wrap(a[0], 5), say(a[1]), say(a[2])), PHRASE
    if f == 'identity' and symdiff.two_sides(a):
        return '%s is equal to %s for %s' % (wrap(a[0], 5), say(a[1]), over(a[2:])), PHRASE
    if f == 'identity' and len(a) > 1:
        return '%s holds for every %s' % (say(a[0]), words(say(x) for x in a[1:])), PHRASE
    if f == 'identity':
        return 'the identity matrix of size %s' % say(a[0]), PHRASE
    if f == 'cases':
        parts = ['%s if %s' % (say(a[k + 1]), say(a[k])) for k in range(0, len(a) - 1, 2)]
        return '{%s; otherwise %s}' % ('; '.join(parts), say(a[-1])), ATOM
    if f == 'log':
        return ('the natural logarithm of %s' % say(a[0]) if len(a) == 1 else 'the logarithm of %s to base %s' % (say(a[0]), say(a[1]))), PHRASE
    if f == 'subsets':
        return ('all subsets of %s' % say(a[0]) if len(a) == 1 else 'all subsets of %s with %s elements' % (say(a[0]), say(a[1]))), PHRASE
    if f in PHRASES and f not in _own:
        tpl = PHRASES[f]
        if '{*}' in tpl:
            return tpl.replace('{*}', words(say(x) for x in a)), PHRASE
        try:
            return tpl.format(*[say(x) for x in a]), PHRASE
        except IndexError:
            pass
    return '%s(%s)' % (f, ', '.join(say(x) for x in a)), ATOM


_own = set()  # names the question defines itself: never described with a library phrase


def domain(names, spec):
    names = [n.strip() for n in names]
    many = len(names) > 1
    be, num = ('are', 'real numbers') if many else ('is', 'a real number')
    who = words(names)
    if spec == 'R':
        return '%s %s any %s' % (who, be, 'real numbers' if many else 'real number')
    if '..' in spec and spec[0] not in '[(':
        a, b = spec.split('..')
        return '%s %s %s from %s to %s' % (who, be, 'whole numbers' if many else 'a whole number', a.strip(), b.strip())
    lo, hi = split_top(spec[1:-1], ',')
    parts = []
    if lo != '-inf':
        parts.append(('greater than ' if spec[0] == '(' else 'at least ') + say(parse_expr(lo)))
    if hi != 'inf':
        parts.append(('less than ' if spec[-1] == ')' else 'at most ') + say(parse_expr(hi)))
    return '%s %s %s %s' % (who, be, num, ' and '.join(parts))


FIND = {'value': 'the value of %s (the same for every solution)', 'solutions': 'the list of %s over all solutions', 'set': 'the set of all %s that meet the conditions',
        'max': 'the largest possible value of %s', 'min': 'the smallest possible value of %s',
        'sup': 'the least upper bound of %s', 'inf': 'the greatest lower bound of %s',
        'forall': 'true or false: the claim that %s holds for every value of the unknowns that meets the conditions',
        'exists': 'true or false: the claim that there is a value of the unknowns meeting the conditions for which %s'}


def sentences(s):
    """English lines for one statement."""
    m = DEFC_RE.match(s) or DEF_RE.match(s)
    if m:
        return ['Define %s(%s) as %s.' % (m.group(1), m.group(2), say(parse_expr(m.group(3))))]
    m = LETC_RE.match(s) or LET_RE.match(s)
    if m:
        return ['Let %s be %s.' % (m.group(1), say(parse_expr(m.group(2))))]
    if s.startswith('var '):
        out, names = [], []
        for item in split_top(s[4:], ','):
            n, _, dom = item.partition(' in ')
            names.append(n)
            if dom:
                out.append('Unknown: %s.' % domain(names, dom.strip()))
                names = []
        return out
    if s.startswith('given '):
        return ['Condition: %s.' % say(c) for c in conjuncts(parse_expr(s[6:]))]
    m = FIND_RE.match(s)
    if m:
        name, kind, body = m.groups()
        if kind == 'count':
            return ['Let %s be the number of solutions.' % name]
        return ['Let %s be %s.' % (name, FIND[kind] % say(parse_expr(body)))]
    m = ODE_RE.match(s)
    if m:
        name, var, primes, rest = m.groups()
        parts = split_top(rest, ',')
        start = ' with ' + words(parts[1:]) if parts[1:] else ''
        return ["%s is the function of %s satisfying %s%s = %s%s." % (name, var, name, primes, say(parse_expr(parts[0])), start)]
    if s.startswith('bound '):
        m = integer_window.BOUND.fullmatch(s)
        if not m:
            raise FlkError(integer_window.SYNTAX)
        name, lo, hi, reason = m.groups()
        return [f'Unknowns: {name} over all integers, searching {lo}..{hi} only if '
                f'{say(parse_expr(reason))} is proved false outside it.']
    if s.startswith('answer '):
        return ['ASKED: %s.' % say(parse_expr(s[7:]))]
    if s.startswith('pick '):
        return ['ASKED: the option OPT for which %s.' % say(parse_expr(s[5:]))]
    if s.startswith('options '):
        return ['Options: ' + '   '.join('(%d) %s' % (k + 1, say(parse_expr(o))) for k, o in enumerate(split_top(s[8:], '|')))]
    if s == 'integer':
        return ['The answer is entered as a whole number.']
    if s.startswith('expect '):
        out = []
        for item, kind, target in expect_items(s[7:]):
            who = 'The answer' if target is None else say(target)[:1].upper() + say(target)[1:]
            what = {'integer': 'a whole number', 'probability': 'a probability (0 to 1)'}.get(kind, kind) if isinstance(kind, str) else item.partition(' of ')[0].strip()
            out.append('Sanity bound: %s must be %s.' % (who, what))
        return out
    m = DERIVED_RE.match(s)
    if m:
        why = 'because ' + say(parse_expr(m.group(3))) if m.group(3) else 'NO REASON GIVEN, so the answer will only be TESTED'
        return ['Worked out by hand: %s = %s, %s.' % (m.group(1), say(parse_expr(m.group(2))), why)]
    if s.startswith('check '):
        return ['Check afterwards (ANS is the answer): %s.' % say(c) for c in conjuncts(parse_expr(s[6:]))]
    if s.startswith('note '):
        t = s[5:].strip()
        return ['Reading chosen: %s' % t[8:].strip() if t.startswith('reading:') else 'Note: %s' % t]
    if s.startswith('defect '):
        return ['Defect in the source: %s' % s[7:]]
    raise FlkError('unknown statement')


def translate(text):
    """[(question id, [English lines])] in file order; paper-wide definitions come under 'shared'."""
    out, cur = [], None
    shared = []
    blocks = {}
    for raw in text.splitlines():
        s = raw.split('#', 1)[0].strip()
        if not s:
            continue
        if s.startswith('question'):
            cur = s[8:].strip()
            blocks[cur] = []
        elif s == 'end':
            cur = None
        else:
            (shared if cur is None else blocks[cur]).append(s)
    for qid, lines in ([('shared', shared)] if shared else []) + list(blocks.items()):
        _own.clear()
        for s in lines:
            m = READING_RE.match(s)
            m = DEFC_RE.match(m.group(2) if m else s) or DEF_RE.match(m.group(2) if m else s)
            if m:
                _own.add(m.group(1))
        res = []
        for s in lines:
            m = READING_RE.match(s)
            head, body = ('Reading %s only - ' % m.group(1), m.group(2)) if m else ('', s)
            try:
                res += [head + x for x in sentences(body)]
            except (FlkSyntaxError, FlkError, ValueError, KeyError) as ex:
                res.append('%sCANNOT BE READ: %s (%s)' % (head, body, ex))
        q = Question(qid, 0)
        q.notes = [s[5:] for s in lines if s.startswith('note ')]
        q.readings = [s for s in lines if READING_RE.match(s)]
        res += ['WARNING: ' + w for w in warnings_of(q)]
        out.append((qid, res))
    return out


def restate(q, shared):
    """At most six lines saying what a parsed question asks, so that a wrong translation shows. No answer is used."""
    mine = dict(shared.defs, **q.defs)
    _own.clear()
    _own.update(mine)
    parts = {k: [] for k in ('Unknowns', 'Given', 'With', 'Find', 'Options', 'Bounds')}
    used = ' '.join(line for _, line in q.lines)
    definitions = []
    for name, value in reversed([(n, v) for n, v in list(shared.lets.items()) + list(shared.defs.items())]):
        if re.search(r'\b%s\b' % name, used):  # newest first, so that what a used definition needs is found too
            if name in shared.defs:
                params, body = value
                definitions.append('%s(%s) = %s' % (name, ', '.join(params), say(body)))
            else:
                definitions.append('%s = %s' % (name, say(value)))
            used += ' ' + str(value)
    parts['With'] = definitions[::-1]
    for label, line in q.lines:
        head = '(reading %s) ' % label if label else ''
        try:
            m = DEFC_RE.match(line) or DEF_RE.match(line)
            if m:
                parts['With'].append(head + '%s(%s) = %s' % (m.group(1), m.group(2), say(parse_expr(m.group(3)))))
                continue
            m = LETC_RE.match(line) or LET_RE.match(line)
            if m:
                parts['With'].append(head + '%s = %s' % (m.group(1), say(parse_expr(m.group(2)))))
                continue
            if line == 'integer':
                parts['Bounds'].append(head + 'the question promises an integer answer')
                continue
            if line.startswith(('note ', 'defect ', 'check ')):
                continue
            for x in sentences(line):
                x = x.rstrip('.')
                if line.startswith(('var ', 'bound ')):
                    parts['Unknowns'].append(head + x.partition(': ')[2])
                elif line.startswith('given '):
                    parts['Given'].append(head + x.partition(': ')[2])
                elif line.startswith('options '):
                    parts['Options'].append(head + x.partition(': ')[2])
                elif line.startswith('expect '):
                    parts['Bounds'].append(head + x.partition(': ')[2])
                elif x.startswith('ASKED: '):
                    parts['Find'].append(head + 'answer ' + x[7:])
                elif FIND_RE.match(line):
                    parts['Find'].append(head + re.sub(r'^Let (\S+) be ', r'\1 = ', x))
                else:
                    parts['With'].append(head + x)
        except Exception:  # a restatement must never cost the answer
            parts['With'].append(head + 'cannot be read: ' + line)
    out = ['%s: %s' % (k, '; '.join(v)) for k, v in parts.items() if v]
    return out or ['Nothing can be restated: the question has no readable line']


def explain_text(text, ids=None):
    out = []
    for qid, lines in translate(text):
        if not ids or qid in ids:
            out.append('Question %s' % qid if qid != 'shared' else 'Shared by all questions')
            out += ['  ' + x for x in lines] + ['']
    return '\n'.join(out)


def load_questions(path):
    """{id: question text with options}. From a .jsonl only text and options are taken."""
    out = {}
    if path.endswith('.jsonl'):
        for line in open(path, encoding='utf-8'):
            r = json.loads(line)
            opts = ['(%d) %s' % (k + 1, o) for k, o in enumerate(r.get('options') or [])]
            out[str(r['n'])] = '\n'.join([r['text'], ''] + opts).strip()
        return out
    cur = None
    for line in open(path, encoding='utf-8'):
        m = re.match(r'^##\s+Question\s+(\S+)', line)
        if m:
            cur = m.group(1)
            out[cur] = ''
        elif cur is not None:
            out[cur] += line
    return {k: v.strip() for k, v in out.items()}


PAGE = '''<!doctype html><html lang="en"><meta charset="utf-8"><title>%s</title>
<style>:root{color-scheme:light dark}body{font:16px/1.5 system-ui,sans-serif;margin:24px auto;max-width:1200px;padding:0 16px}
.q{display:grid;grid-template-columns:1fr 1fr;gap:0 28px;border-top:1px solid #8886;padding:16px 0}
.q h2{grid-column:1/-1;font-size:1.05em;margin:0 0 8px}.q div{white-space:pre-wrap;overflow-wrap:anywhere}
.q p{margin:0 0 6px;overflow-wrap:anywhere}.w{color:#c33;font-weight:600}@media(max-width:700px){.q{grid-template-columns:1fr}}</style>
<h1>%s</h1><p>Left: the question as printed. Right: what the program says, in English. Do both ask the same thing?
Look for a changed condition, a missing one, or an added one. No answers are shown.</p>
%s</html>
'''


def compare(questions, flk, out):
    """Write the side-by-side page; returns the number of questions on it."""
    asked = load_questions(questions)
    said = dict(translate(open(flk, encoding='utf-8').read()))
    shared = said.pop('shared', [])
    ids = list(asked) + [q for q in said if q not in asked]
    esc = lambda s: html.escape(s, quote=False)
    rows = []
    if shared:
        rows.append('<section class="q"><h2>Shared by all questions</h2><div></div><section>%s</section></section>' % ''.join('<p>%s</p>' % esc(x) for x in shared))
    for q in ids:
        left = esc(asked[q]) if q in asked else '<span class="w">NOT IN THE QUESTION FILE</span>'
        right = ''.join('<p%s>%s</p>' % (' class="w"' if x.startswith('WARNING') else '', esc(x)) for x in said[q]) if q in said else '<p class="w">NOT TRANSLATED</p>'
        if q in said and q in asked:
            from quod.mismatch import flags
            right = ''.join('<p class="w">CHECK: %s</p>' % esc(f) for f in flags(asked[q], said[q])) + right
        rows.append('<section class="q"><h2>Question %s</h2><div>%s</div><section>%s</section></section>' % (esc(q), left, right))
    name = esc(os.path.basename(flk))
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    with open(out, 'w', encoding='utf-8', newline='\n') as f:
        f.write(PAGE % (name, name, '\n'.join(rows)))
    return len(ids)


if __name__ == '__main__':
    args = sys.argv[1:]
    if args[:1] == ['--compare']:
        base = os.path.basename(args[2])[:-4]
        target = args[3] if len(args) > 3 else os.path.join('reports', 'compare', base + '.html')
        print('%d questions written to %s' % (compare(args[1], args[2], target), target))
    else:
        sys.stdout.reconfigure(errors='replace')
        print(explain_text(open(args[0], encoding='utf-8').read(), set(args[1:])))
