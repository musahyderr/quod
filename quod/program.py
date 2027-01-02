"""Quod question programs (.quod and .flk): parse blocks, run them, match the answer."""
import inspect
import math
import re
import time
from fractions import Fraction
from pathlib import Path
from .parse import parse_expr, FlkSyntaxError
from .interval import I, EmptyDomain
from .evaluate import Ev, Inexact, Inconclusive, FlkError, Refuted, creal, QC, CI, LEVELS
from .evaluate import is_real_exact as _rational
from .solve import Solver, Var, Ode
from . import certify, checkpoint, root_scope, integer_window
from .symdiff import NotDifferentiable
from . import guard, final_check, derived as hand

STDLIB = Path(__file__).with_name('stdlib.flk')
TIME_LIMIT = 40.0


class Question:
    def __init__(self, qid, line):
        self.qid, self.line = qid, line
        self.defs, self.lets, self.odes = {}, {}, {}
        self.vars, self.givens, self.finds = [], [], []
        # Keep the original syntax for name checks, even if a later line
        # replaces a definition or a reading supplies its own answer.
        self.parameters, self.expressions = set(), []
        self.windows = []  # proof obligations, separate from the finite search domains
        self.answer = None
        self.options = None
        self.pick = None
        self.integer = False
        self.notes, self.defects = [], []
        self.expects, self.checks = [], []
        self.hints = []       # candidate solutions, untrusted (certify.py)
        self.derived = {}     # constant worked out by hand -> its reason, or None
        self.lines = []       # (reading label or None, statement), in source order
        self.readings = []    # labels, in order of appearance
        self.slips = []       # faults of writing found while reading the file


DEF_RE = re.compile(r"^def\s+([A-Za-z_]\w*)\s*\(([^)]*)\)\s*=\s*(.+)$")
LET_RE = re.compile(r"^let\s+([A-Za-z_]\w*)\s*=\s*(.+)$")
VAR_RE = re.compile(r"^var\s+([\w\s,]+?)\s+in\s+(.+)$")
FIND_RE = re.compile(r"^find\s+([A-Za-z_]\w*)\s*=\s*(value|solutions|count|set|max|min|sup|inf|forall|exists)\b\s*(.*)$")
DERIVED_RE = re.compile(r"^derived\s+([A-Za-z_]\w*)\s*:=\s*(.+?)(?:\s+because\s+(.+))?$")
READING_RE = re.compile(r"^reading\s+(\w+)\s*:\s*(.+)$")
ODE_RE = re.compile(r"^ode\s+([A-Za-z_]\w*)\s*\(\s*([A-Za-z_]\w*)\s*\)\s*:\s*\1('+)\s*=\s*(.+)$")


def split_top(s, sep):
    out, depth, cur = [], 0, ''
    for ch in s:
        if ch in '([':
            depth += 1
        elif ch in ')]':
            depth -= 1
        if ch == sep and depth == 0:
            out.append(cur)
            cur = ''
        else:
            cur += ch
    out.append(cur)
    return [x.strip() for x in out]


def parse_program(text, src='<input>'):
    qs, cur, shared = [], None, Question('_shared', 0)
    for n, raw in enumerate(text.splitlines(), 1):
        line = raw.split('#', 1)[0].strip()
        if not line:
            continue
        try:
            if line.startswith('question'):
                if cur is not None:  # costs that question, not the paper
                    cur.slips.append("it has no 'end' before line %d" % n)
                    qs.append(cur)
                parts = line.split(None, 1)
                cur = Question(parts[1].strip() if len(parts) > 1 else str(len(qs) + 1), n)
                continue
            if line == 'end':
                if cur is None:
                    raise FlkError("'end' without 'question'")
                if len(cur.readings) == 1 and getattr(cur, 'broken', None) is None:
                    cur.broken = 'line %d: only one reading (%s); give at least two, or use a note' % (n, cur.readings[0])
                qs.append(cur)
                cur = None
                continue
            if cur is None and qs and not (DEFC_RE.match(line) or LETC_RE.match(line) or line.startswith(('def ', 'let '))):
                qs[-1].slips.append("line %d stands after 'end' and would be ignored: %s" % (n, line))
            elif cur is None:
                if line.startswith('bound '):
                    raise FlkError('bound belongs inside a question')
                statement(shared, line)
                shared.__dict__.setdefault('raw', []).append((None, line))  # M02: for the hand-number scan
            else:
                question_line(cur, line)
        except (FlkSyntaxError, FlkError) as e:
            if cur is None or line.startswith('question') or line == 'end':
                raise FlkError('%s line %d: %s' % (src, n, e))
            # a broken line breaks only its own question; the rest of the paper still runs
            if getattr(cur, 'broken', None) is None:
                cur.broken = 'line %d: %s' % (n, e)
    if cur is not None:
        cur.slips.append("it has no 'end'")
        qs.append(cur)
    lines = {}
    for q in qs:
        lines.setdefault(q.qid, []).append(q.line)
    for q in qs:  # M01: results, restatements and grades are matched by id, so a repeated id could attach one to another
        if len(lines[q.qid]) > 1 and getattr(q, 'broken', None) is None:
            q.broken = 'question id %s is used %d times (lines %s): give each question its own id' % (
                q.qid, len(lines[q.qid]), ', '.join(map(str, lines[q.qid])))
    return shared, qs


DEFC_RE = re.compile(r"^([A-Za-z_]\w*)\s*\(([^)]*)\)\s*:=\s*(.+)$")
LETC_RE = re.compile(r"^([A-Za-z_]\w*)\s*:=\s*(.+)$")


def question_line(q, line):
    """One line of a question; `reading X: statement` belongs to reading X only."""
    m = READING_RE.match(line)
    if m is None:
        statement(q, line)
        q.lines.append((None, line))
        return
    label, body = m.groups()
    if READING_RE.match(body):
        raise FlkError('a reading cannot contain another reading')
    statement(Question(q.qid, q.line), body)  # syntax check
    if label not in q.readings:
        q.readings.append(label)
    q.lines.append((label, body))


def variant(q, label):
    """The question under one reading: the shared statements plus that reading's own.
    A reading's definition, answer or options replace the shared ones, wherever they stand."""
    out, own = Question(q.qid, q.line), Question(q.qid, q.line)
    for lab, line in q.lines:
        if lab is None or lab == label:
            statement(out, line)
        if lab == label:
            statement(own, line)
    for n in own.lets:
        out.derived.pop(n, None)
    for field in ('defs', 'lets', 'odes', 'derived'):
        getattr(out, field).update(getattr(own, field))
    names = {f[0] for f in own.finds}
    out.finds = [f for f in out.finds if f[0] not in names or f in own.finds]
    if own.options is not None:
        out.options = own.options
    if own.answer is not None or own.pick is not None:
        out.answer, out.pick = own.answer, own.pick
    return out


def expect_items(text):
    """expect probability | integer | positive | negative | nonnegative | nonzero | in DOMAIN,
    each optionally followed by `of EXPR` (default: the answer); several separated by commas."""
    out = []
    for item in split_top(text, ','):
        word, _, target = item.partition(' of ')
        word = word.strip()
        target = parse_expr(target) if target else None
        if word in guard.KINDS:
            out.append((item, word, target))
            continue
        if not word.startswith('in '):
            raise FlkError('unknown bound %r (use %s, or in [a, b])' % (word, ', '.join(sorted(guard.KINDS))))
        dom = word[3:].strip()
        if dom and dom[0] in '[(' and dom[-1] in '])':
            ends = split_top(dom[1:-1], ',')
            if len(ends) != 2:
                raise FlkError('a range needs two endpoints: %s' % dom)
            kind = ('in', parse_expr(ends[0]), parse_expr(ends[1]), dom[0] == '(', dom[-1] == ')', False)
        elif '..' in dom:
            a, b = dom.split('..')
            kind = ('in', parse_expr(a), parse_expr(b), False, False, True)
        else:
            raise FlkError('unknown range %r (use [a, b], (a, b) or m..n)' % dom)
        out.append((item, kind, target))
    return out


def statement(q, line):
    def expr(text):
        node = parse_expr(text)
        q.expressions.append(node)
        return node

    m = DEFC_RE.match(line)
    if m:
        line = 'def %s(%s) = %s' % m.groups()
    else:
        m = LETC_RE.match(line)
        if m:
            line = 'let %s = %s' % m.groups()
    m = DEF_RE.match(line)
    if m:
        params = [p.strip() for p in m.group(2).split(',') if p.strip()]
        q.parameters.update(params)
        q.defs[m.group(1)] = (params, expr(m.group(3)))
        return
    m = LET_RE.match(line)
    if m:
        q.lets[m.group(1)] = expr(m.group(2))
        q.derived.pop(m.group(1), None)
        return
    m = DERIVED_RE.match(line)
    if m:
        q.lets[m.group(1)] = expr(m.group(2))
        q.derived[m.group(1)] = expr(m.group(3)) if m.group(3) else None
        return
    if line.startswith('bound '):
        integer_window.declare(q, line)
        return
    if line.startswith('var '):
        # var a, b in R  |  var s in [0, 1], h in R  (each group of names takes the next domain)
        pending = []
        for item in split_top(line[4:], ','):
            mm = re.match(r"^([A-Za-z_]\w*)\s+in\s+(.+)$", item)
            if mm:
                for nme in pending + [mm.group(1)]:
                    q.vars.append((nme, mm.group(2).strip()))
                pending = []
            elif re.match(r"^[A-Za-z_]\w*$", item):
                pending.append(item)
            else:
                raise FlkError('bad var item %r' % item)
        if pending:
            raise FlkError('no domain for %s' % ', '.join(pending))
        return
    if line.startswith('given '):
        q.givens.append(expr(line[6:]))
        return
    m = FIND_RE.match(line)
    if m:
        body = m.group(3).strip()
        q.finds.append((m.group(1), m.group(2), expr(body) if body else None))
        return
    m = ODE_RE.match(line)
    if m:
        name, var, primes, rest = m.groups()
        parts = split_top(rest, ',')
        rhs = expr(parts[0])
        inits, x0, points = [], None, []
        for p in parts[1:]:
            lhs, val = [s.strip() for s in p.split('=', 1)]
            mm = re.match(r"^" + name + r"('*)\s*\((.+)\)$", lhs)
            if not mm:
                raise FlkError('bad initial condition %r' % p)
            x0 = expr(mm.group(2))
            points.append(x0)
            inits.append((len(mm.group(1)), expr(val)))
        inits.sort(key=lambda t: t[0])
        if [k for k, _ in inits] != list(range(len(primes))) or any(p != x0 for p in points):
            raise FlkError('an ode of order %d needs %s, all at one point' % (len(primes), ' and '.join(
                name + "'" * k + '(x0)' for k in range(len(primes)))))
        q.parameters.add(var)
        q.odes[name] = Ode(name, var, len(primes), rhs, x0, [v for _, v in inits])
        return
    if line.startswith('answer '):
        q.answer = expr(line[7:])
        return
    if line.startswith('options '):
        q.options = [expr(x) for x in split_top(line[8:], '|')]
        return
    if line.startswith('pick '):
        q.pick = expr(line[5:])
        return
    if line == 'integer':
        q.integer = True
        return
    if line.startswith('hint '):
        q.hints.append(line[5:])
        return
    if line.startswith('note '):
        q.notes.append(line[5:])
        return
    if line.startswith('expect '):
        q.expects += expect_items(line[7:])
        return
    if line.startswith('check '):
        q.checks.append((line[6:].strip(), expr(line[6:])))
        return
    if line.startswith('defect '):
        q.defects.append(line[7:])
        return
    raise FlkError('unknown statement: %s' % line)


_stdlib_cache = None


def stdlib():
    global _stdlib_cache
    if _stdlib_cache is None:
        shared, qs = parse_program(STDLIB.read_text(encoding='utf-8'), 'stdlib.flk')
        _stdlib_cache = shared
    return _stdlib_cache


def domain_expr(text, defs):
    node = parse_expr(text)
    aliases = {n[4:]: n for n in defs if n.startswith('@fn_')}
    return _calls_in_scope(node, aliases) if aliases else node


def endpoint_value(ast, mk):
    ev = mk('exact')
    try:
        return creal(ev.ev(ast, {}))
    except Inexact:
        # Only closed built-in identities. Numerical closeness is never equality.
        from . import claims
        if claims.names(ast) <= {'e', 'pi'} and not guard.calls(ast, set(ev.defs) | set(ev.odes)):
            # An enclosure proposes an integer. Only an identity can establish it.
            interval = mk('interval')
            try:
                box = creal(interval.ev(ast, {}))
                if isinstance(box, I) and box.width < 1 and math.isfinite(box.lo):
                    n = math.ceil(box.lo)
                    dom = claims.Range(interval, None, claims.N(0), claims.N(1))
                    if n <= box.hi and claims.equal(interval, dom, ast, claims.N(n)):
                        return Fraction(n)
            except (claims.Unknown, claims.Restart, *claims.BAD) as ex:
                claims.quiet(ex)
        from . import quadratic
        if 'sqrt' not in ev.defs:
            try:
                a, b = quadratic.value(ast, {})
                if not b:
                    return a
            except quadratic.Unsupported:
                pass
        raise


def parse_domain(spec, mk, inner=None):
    spec = spec.strip()
    if spec == 'R':
        return ('real', -math.inf, math.inf, False, False)
    if spec == 'Z':
        raise FlkError('integer unknowns need a finite range like 1..100')
    if '..' in spec and spec[0] not in '[(':
        a, b = spec.split('..')
        ev = mk('exact')
        return ('int', ev.as_int(ev.ev(domain_expr(a, ev.defs), {})), ev.as_int(ev.ev(domain_expr(b, ev.defs), {})))
    if spec[0] in '[(' and spec[-1] in '])':
        parts = split_top(spec[1:-1], ',')
        if len(parts) != 2:
            raise FlkError('domain needs two endpoints: %s' % spec)
        ends = []
        for s in parts:
            if s in ('inf', '+inf'):
                ends.append(math.inf)
            elif s == '-inf':
                ends.append(-math.inf)
            else:
                try:
                    ast = domain_expr(s, mk('exact').defs)
                    v = I.of(endpoint_value(ast, mk))
                except (Inexact, TypeError):
                    v = I.of(creal(mk('interval').ev(ast, {})))
                ends.append(v)
        lo = ends[0].lo if isinstance(ends[0], I) else ends[0]
        hi = ends[1].hi if isinstance(ends[1], I) else ends[1]
        if inner is not None:
            # Search uses the outer ends. A witness needs the other direction.
            inner.extend((ends[0].hi if isinstance(ends[0], I) else lo,
                          ends[1].lo if isinstance(ends[1], I) else hi))
        return ('real', lo, hi, spec[0] == '(', spec[-1] == ')')
    raise FlkError('unknown domain %r (use R, [a, b], (a, inf), or m..n)' % spec)


def exact_ends(spec, mk):
    """the exact rational ends of an interval domain such as [-3, 4], None for an end that is infinite or not rational
    (the box search uses ends rounded outwards, which may lie just outside the domain)"""
    spec = spec.strip()
    if not (spec[:1] in '[(' and spec[-1:] in '])'):
        return (None, None)
    out = []
    for s in split_top(spec[1:-1], ','):
        try:
            v = endpoint_value(domain_expr(s, mk('exact').defs), mk)
        except (Inexact, TypeError, ValueError, ZeroDivisionError, FlkError, FlkSyntaxError):
            v = None
        out.append(Fraction(v) if isinstance(v, (int, Fraction)) and not isinstance(v, bool) else None)
    return tuple(out) if len(out) == 2 else (None, None)


def show(v):
    v = creal(v)
    if isinstance(v, bool):
        return str(v).lower()
    if isinstance(v, (int, Fraction)):
        return str(v)
    if isinstance(v, I):
        if v.lo == v.hi:
            return repr(v.lo)
        big = max(-v.lo, v.hi)
        if v.lo <= 0 <= v.hi and big < 1e-300:  # the midpoint would be a machine number that means nothing
            return '0 (+/- %.1e)' % big
        return _bars(v)
    if isinstance(v, QC):
        return '%s + %s i' % (v.re, v.im)
    if isinstance(v, CI):
        return '%s + %s i' % (show(v.re), show(v.im))
    if isinstance(v, list):
        return '[' + ', '.join(show(x) for x in v) + ']'
    return repr(v)


ALTERNATIVE_RE = re.compile(
    r"\b(?:other|another|alternative|second|different) (?:possible )?(?:reading|meaning|interpretation|convention|indexing|numbering)s?\b"
    r"|\balternatively\b|\bambiguous|\bunclear\b|\b(?:could|may|might|can) (?:also )?(?:mean|be read|be indexed|be numbered)\b", re.I)
CONTRAST_RE = re.compile(r"\b(?:rather than|instead of|as opposed to)\b", re.I)
QUOTED_RE = re.compile('["\u201c][^"\u201c\u201d]+["\u201d]')
CITED_RE = re.compile(r"\bC(\d+)\b")
BOTH_ALWAYS = {'42'}  # conventions that ask for both readings, so citing them settles nothing


def warnings_of(q, *, citations_only=False):
    """Notes that settle an unclear phrase in words only, where `reading A:/B:` would test it.
    It sees only what the translator wrote: a reading nobody noticed leaves no trace here."""
    if q.readings:
        return []
    out = []
    seen = set()
    for note in q.notes:
        codes = CITED_RE.findall(note)
        if note.lstrip().startswith('reading:'):
            # C5 concerns endpoints. It affects advice only, never the proof label or K1.
            contested = [c for c in codes if c in CONTESTED or c == '5']
            if contested:
                for c in contested:
                    if c not in seen:
                        out.append('This reading uses a contested convention (C%s). If the question does not '
                                   'settle it, write reading A: and reading B:.' % c)
                        seen.add(c)
                continue  # one specific warning replaces generic advice on this note
        if citations_only:
            continue
        chosen = note.startswith('reading')
        cited = set(codes) - BOTH_ALWAYS
        if ALTERNATIVE_RE.search(note) or chosen and CONTRAST_RE.search(note):
            why = 'this note mentions another reading'
        elif chosen and QUOTED_RE.search(note) and not cited:
            why = 'this note decides what a quoted phrase means, citing no convention'
        else:
            continue
        out.append('%s; if a careful student could read it differently, write reading A: and reading B: (%s)' % (why, note))
    return out


def comprehension_parts(e):
    """Walk the body, filter and iterables. Generator pairs are not expression nodes."""
    names = {n for v, _ in e[3] for n in (v if isinstance(v, list) else [v])}
    return names, [e[2], e[4]] + [it for _, it in e[3]]


def free_names(e, bound, defs, lets, seen, memo=None):
    """Names an expression needs from outside, through definitions. When a name might be bound
    (limit(.., x, ..), sum(.. for k in ..)) it counts as bound: a valid program is never refused."""
    memo = {} if memo is None else memo  # a name that uses another twice must not be walked twice: 2^40 times
    if isinstance(e, list):
        return set().union(*[free_names(x, bound, defs, lets, seen, memo) for x in e])
    if not isinstance(e, tuple) or not e or e[0] in ('num', 'str'):
        return set()
    if e[0] == 'name':
        if e[1] in bound:
            return set()
        if e[1] in lets:
            if e[1] in seen:
                return set()
            key = ('let', e[1], frozenset(bound))
            if key not in memo:
                memo[key] = free_names(lets[e[1]], bound, defs, lets, seen | {e[1]}, memo)
            return memo[key]
        return {e[1]}
    if e[0] == 'comp':
        names, parts = comprehension_parts(e)
        return free_names(parts, bound | names, defs, lets, seen, memo)
    out = set()
    if e[0] == 'call':
        f = e[1].rstrip("'")
        if f in Ev.SPECIAL and f != 'cases' and f not in defs:
            bound = bound | {a[1] for a in e[2] if a[0] == 'name'}
            if f == 'substitution':  # u is written in the letter of one of the two integrals
                inner = [lets.get(a[1], a) if a[0] == 'name' else a for a in e[2][1:]]
                bound = bound | {a[2][1][1] for a in inner if a[0] == 'call' and a[1] == 'integral' and len(a[2]) == 4 and a[2][1][0] == 'name'}
        elif f in defs and f not in seen:
            key = ('def', f, frozenset(bound))
            if key not in memo:
                memo[key] = free_names(defs[f][1], bound | set(defs[f][0]), defs, lets, seen | {f}, memo)
            out = memo[key]
    return out.union(*[free_names(x, bound, defs, lets, seen, memo) for x in e[1:]])


NAMES = {'pi', 'e', 'i', 'inf', 'true', 'false', 'OPT', 'ANS'}


def calls_in(e, defs, lets, odes, seen, out):
    """Every (function, number of arguments) that an expression can call, through definitions."""
    if isinstance(e, list):
        for x in e:
            calls_in(x, defs, lets, odes, seen, out)
    elif isinstance(e, tuple) and e:
        if e[0] in ('name', 'call') and isinstance(e[1], str):
            f = e[1].rstrip("'")
            if e[0] == 'call' and f.partition('#')[0] not in odes:
                out.add((f, len(e[2])))
            body = lets.get(f) if e[0] == 'name' else (defs.get(f) or (None, None))[1]
            if body is not None and (e[0], f) not in seen:
                seen.add((e[0], f))
                calls_in(body, defs, lets, odes, seen, out)
        for x in e[1:]:
            calls_in(x, defs, lets, odes, seen, out)


def wrong_call(f, n, defs):
    """Why a call with n arguments cannot work, or None."""
    if f in defs:
        want = len(defs[f][0])
        return None if n == want else '%s expects %d arguments, got %d' % (f, want, n)
    if f in Ev.SPECIAL:
        return None
    fn = getattr(Ev, 'b_' + f, None)
    if fn is None:
        return 'unknown function %r' % f
    ps = [p for p in inspect.signature(fn).parameters.values()][1:]
    if any(p.kind == p.VAR_POSITIONAL for p in ps):
        return None
    least = sum(p.default is p.empty for p in ps)
    return None if least <= n <= len(ps) else '%s expects %s arguments, got %d' % (f, least if least == len(ps) else '%d to %d' % (least, len(ps)), n)


TRUTH = {'true', 'false'}
CONSTANTS = {'e', 'pi', 'inf'}


def bound_in(e, out, defs=(), lets=None):
    """Every name that an expression binds: comprehension variables and the variables of integral, roots and the like."""
    from . import symdiff
    if isinstance(e, list):
        for x in e:
            bound_in(x, out, defs, lets)
    elif isinstance(e, tuple) and e:
        if e[0] == 'comp' and len(e) == 5 and isinstance(e[3], list):
            names, parts = comprehension_parts(e)
            out.update(dict.fromkeys(names, e[1]))
            return bound_in(parts, out, defs, lets)
        elif e[0] == 'call' and isinstance(e[1], str) and len(e) > 2 and isinstance(e[2], list):
            pos = symdiff._binder_positions(e, defs)
            if e[1] == 'identity' and len(pos) > 1 and len(e[2]) in (3, 5):
                # Match the evaluator's distinction between identity(cond, x, y)
                # and identity(lhs, rhs, x), where rhs may be the value pi.
                from . import claims
                try:
                    if claims.two_sides(e[2], {}, defs, lets or {}):
                        pos = [2]
                except NotDifferentiable:
                    pass
            out.update((e[2][k][1], e[1]) for k in pos if e[2][k][0] == 'name')
        for x in e[1:]:
            bound_in(x, out, defs, lets)
    return out


def domain_expressions(spec, defs=()):
    """Read the endpoints as syntax only. parse_domain reports malformed domains."""
    if spec.startswith(('[', '(')) and spec.endswith((']', ')')):
        ends = split_top(spec[1:-1], ',')
    elif '..' in spec:
        ends = [spec]  # parse the range node, including nested ranges in either endpoint
    else:
        return []
    try:
        return [domain_expr(end.strip(), defs) for end in ends]
    except FlkSyntaxError:
        return []


def reserved_bindings(q, defs, lets, shared=None):
    """Check all declaration sites using the definitions visible in this reading."""
    names = {}
    for part in (shared, q):
        if part is None:
            continue
        names.update(dict.fromkeys(part.parameters | part.lets.keys() | part.defs.keys() | part.odes.keys()))
        names.update(dict.fromkeys(name for name, _, _ in part.finds))
        for name, spec in part.vars:
            names[name] = None
            bound_in(domain_expressions(spec, defs), names, defs, lets)
        bound_in(part.expressions, names, defs, lets)
        for _, kind, target in part.expects:
            if isinstance(kind, tuple):
                bound_in(list(kind[1:3]), names, defs, lets)
            bound_in(target, names, defs, lets)
        for window in part.windows:
            if window:
                bound_in(window[3], names, defs, lets)
    if names.keys() & TRUTH:
        return ['true and false cannot be used as names (%s)' % ', '.join(sorted(names.keys() & TRUTH))]
    return [('%s: ' % names[n] if names[n] else '') + 'e, pi and inf cannot be used as names (%s)' % n
            for n in sorted(names.keys() & CONSTANTS)]


def mistakes(q, defs, lets, shared=None):
    """Unknown names, unknown functions and wrong numbers of arguments anywhere in the question: found before it runs,
    because a condition that is never evaluated, or fails in silence, would hide them."""
    exprs = [e for e in [q.answer, q.pick] + (q.options or []) if e is not None]
    exprs += list(q.givens) + [b for _, _, b in q.finds if b is not None] + [g for _, g in q.checks] + [g for g in q.derived.values() if g is not None]
    known = NAMES | {n for n, _ in q.vars} | {f[0] for f in q.finds} | set(defs)
    reserved = reserved_bindings(q, defs, lets, shared)
    if reserved:
        return reserved
    out = ['unknown name %r' % n for n in sorted(set().union(*[free_names(e, frozenset(), defs, lets, frozenset()) for e in exprs]) - known)]
    calls = set()
    calls_in(exprs, defs, lets, set(q.odes), set(), calls)
    return out + [why for why in (wrong_call(f, n, defs) for f, n in sorted(calls)) if why]


def slips_of(q, shared=None):
    """Faults of writing that make an answer impossible or ambiguous, found without running anything."""
    out = list(q.slips)
    for label in q.readings or [None]:
        v = variant(q, label) if label else q
        where = ' in reading %s' % label if label else ''
        if integer_window.malformed(v):
            out.append(integer_window.SYNTAX + where)
        for name, spec in v.vars:
            spec = spec.strip()
            if '..' in spec and spec[0] not in '[(' and {e.strip().lstrip('+-') for e in spec.split('..')} & {'inf'}:
                out.append("the integer range %s of '%s' has no finite end%s: an integer unknown needs a range such as 1..100, "
                           'and a claim about all integers is not supported' % (spec, name, where))
        if v.answer is None and v.pick is None:
            out.append("no 'answer' or 'pick' line" + where)
        asked = [e for e in [v.answer, v.pick] + (v.options or []) if e is not None]
        defs, lets = dict(stdlib().defs), dict(stdlib().lets)
        for part in (shared, v):
            if part is not None:
                defs.update(part.defs)
                lets.update(part.lets)
        used = set().union(*[free_names(e, frozenset(), defs, lets, frozenset()) for e in asked]) if asked else set()
        for name in sorted(({n for n, _ in v.vars} - {f[0] for f in v.finds}) & used):
            out.append("the answer or an option uses the unknown '%s'%s; name its value with find" % (name, where))
    for label in [None] + q.readings:
        asks = [line for lab, line in q.lines if lab == label and line.startswith(('answer ', 'pick '))]
        if len(asks) > 1:
            out.append('more than one answer or pick line, only one can count: ' + ' / '.join(asks))
        tables = [line for lab, line in q.lines if lab == label and line.startswith('options ')]
        if len(tables) > 1:  # P02: a later table would silently replace the first
            out.append('more than one options line, only one can count: ' + ' / '.join(tables))
    return out


NATURAL_RE = re.compile(r'\b(?:natural numbers?|naturals)\b', re.I)
CONTESTED = ('1', '32', '17', '29', '42')  # naturals, principal argument, bare log, term index, "not A and B"
BOTH_WRITTEN = {'42'}  # asks for both readings: once reading A:/B: are written nothing rests on a choice
INDEX_RE = re.compile(r'\bterms? count(?:s|ed)? from [01]\b|\bindex(?:ing)? origin\b', re.I)


def one_argument_log(line):
    for m in re.finditer(r'\blog\(', line):
        depth = 0
        for ch in line[m.end():]:
            depth += ch in '([' 
            if ch in ')]':
                if not depth:
                    return True
                depth -= 1
            elif ch == ',' and not depth:
                break
    return False


def conventions_of(q):
    """The contested conventions of docs/CONVENTIONS.md that the program rests on: cited in a note, or used by a name
    whose meaning the convention fixes. It sees only what is written: a silent choice of 1..n leaves no trace."""
    used = set()
    for _, line in q.lines:
        if line.startswith('note '):
            used.update(c for c in CITED_RE.findall(line) if c in CONTESTED)
            if NATURAL_RE.search(line):
                used.add('1')
            if INDEX_RE.search(line):
                used.add('29')
        else:
            if re.search(r'\barg\(', line):
                used.add('32')
            if one_argument_log(line):
                used.add('17')
    if q.readings:
        used -= BOTH_WRITTEN
    return ['C' + c for c in sorted(used, key=int)]


def run_question(q, shared=None):
    """Run a question; with QUOD_CPPCHECK=1 the notes of the C++ second check are attached as 'cpp'."""
    from . import cppcheck
    cppcheck.NOTES.clear()
    checkpoint.begin(q.qid)
    res = _run_question(q, shared)
    from .k1runner import attach
    attach(q, shared, res)
    if res.get('k1_mark') and root_scope.NOTE in q.notes:
        res.pop('root_reading', None)  # The mark already displays the note.
    checkpoint.end(res)
    if cppcheck.NOTES and cppcheck.enabled():
        res['cpp'] = sorted(set(cppcheck.NOTES))
    return res


def binding_error(q, shared):
    """A forbidden declaration invalidates the whole question, including all readings."""
    for label in q.readings or [None]:
        v = variant(q, label) if label else q
        defs, lets = dict(stdlib().defs), dict(stdlib().lets)
        for part in (shared, v):
            if part is not None:
                defs.update(part.defs)
                lets.update(part.lets)
        bad = reserved_bindings(v, defs, lets, shared)
        if bad:
            return 'FlkError: ' + '; '.join(bad) + (' in reading ' + label if label else '')


def _run_question(q, shared=None):
    """Run a question. Warnings about its notes are attached; they never change the answer.
    An exception nobody foresaw costs this question only: the rest of the file still runs."""
    t0 = time.time()
    try:
        broken = getattr(q, 'broken', None)
        bad = None if broken else binding_error(q, shared)
        slips = [] if broken or bad else slips_of(q, shared)
        if bad:
            res = finish({'q': q.qid, 'defects': q.defects}, 'ERROR', None, None, set(), t0, bad)
        elif slips:
            res = finish({'q': q.qid, 'defects': q.defects}, 'PROGRAM_ERROR', None, None, set(), t0, 'question %s: %s' % (q.qid, '; '.join(slips)))
        else:
            res = run_readings(q, shared)
            final_check.check(q, shared, res, variant, stdlib())
            # The independent finite replay has no rule for the two omitted tails.
            if q.windows or q.readings and any(line.startswith('bound ') for _, line in q.lines):
                if res.get('confirmed') == 'independent':
                    final_check.engine_only(res, 'integer search window proved by the engine only')
                for r in res.get('readings', []):
                    if r.get('confirmed') == 'independent' and variant(q, r['reading']).windows:
                        final_check.engine_only(r, 'integer search window proved by the engine only')
    except Exception as e:
        res = finish({'q': q.qid, 'defects': q.defects}, 'ERROR', None, None, set(), t0, 'engine fault: %s: %s' % (type(e).__name__, e))
    if res['status'] == 'ANSWERED' and max([time.time() - t0] if not q.readings else [r['time'] for r in res['readings']]) > TIME_LIMIT/2:
        res['near_limit'] = True  # the same run can take twice as long on a warm laptop
    found = warnings_of(q)
    if found:
        res.setdefault('warnings', []).extend(found)
    if res['status'] == 'ANSWERED' and conventions_of(q):
        res['conventions'] = conventions_of(q)
    return res


def run_readings(q, shared=None):
    """Run a question; with alternative readings, run every one and compare."""
    if getattr(q, 'broken', None) or not q.readings:
        return run_single(q, shared)
    t0 = time.time()
    runs, choices = [], []
    for label in q.readings:
        runs.append((label, run_single(variant(q, label), shared, choices)))
    res = {'q': q.qid, 'defects': q.defects,
           'readings': [dict({k: r[k] for k in ('status', 'option', 'answer', 'value', 'options', 'refined_bits', 'level', 'detail', 'check', 'time', 'unproved', 'refuted', 'basis') if k in r},
                             reading=label) for label, r in runs]}
    # the choice between readings rests on every run, so the weakest one decides the level
    flags = {r['level'] for _, r in runs}
    warnings = list(dict.fromkeys(w for _, r in runs for w in r.get('warnings', ())))
    if warnings:
        res['warnings'] = warnings
    if any(r.get('root_reading') for _, r in runs):
        res['root_reading'] = root_scope.NOTE
    answered = [(label, r) for label, r in runs if r['status'] == 'ANSWERED']
    counts = {len(r.get('verdicts') or r.get('options') or []) for _, r in runs}
    if len(counts) == 1 and 0 not in counts:  # M04: the number of options, when every reading agrees on it
        res['option_count'] = counts.pop()
    listing = '; '.join('%s: %s' % (label, r['answer'] if r['status'] == 'ANSWERED' else r['status']) for label, r in runs)
    # M05: readings agree only on the same option AND the same value (each reading may carry its own option list)
    same_choice = not choices or (len(choices) == len(runs)
                                  and all(_rational(x) for v in choices for x in _entries(v))
                                  and all(v == choices[0] for v in choices))
    if same_choice and len(answered) == len(runs) and len({(r['answer'], _chosen(r)) for _, r in runs}) == 1:
        first = runs[0][1]
        res.update({k: first[k] for k in ('value', 'options') if k in first})
        # Agreement depends on every reading, even when the first is exact.
        for _, reading in answered:
            if reading.get('basis'):
                res['basis'] = reading['basis']
                break
        if any(r.get('elimination') for _, r in runs):
            res['elimination'] = True
        res['check'] = weakest_check(runs)
        return finish(res, 'ANSWERED', first['option'], first['answer'], flags, t0, 'every reading gives the same answer')
    # a TESTED result proves nothing (a sampled or merged root may be wrong), so it rules no reading out
    others_refuted = all(r['status'] == 'ANSWERED' or r.get('refuted') and r['level'] != 'TESTED' for _, r in runs)
    if len(answered) == 1 and others_refuted:
        label, r = answered[0]
        res.update({k: r[k] for k in ('value', 'options', 'check', 'elimination', 'basis') if k in r})
        res['reading'] = label
        return finish(res, 'ANSWERED', r['option'], r['answer'], flags, t0, 'only reading %s is possible (%s)' % (label, listing))
    return finish(res, 'INCONCLUSIVE', None, None, flags, t0, 'the readings do not settle it (%s)' % listing)


def weakest_check(runs):
    order = ['failed', 'undecided', 'none', 'passed']
    return min((r['check'] for _, r in runs), key=lambda c: (order.index(c['status']), c['exact']))


def _calls_in_scope(e, aliases):
    # A call is distinct from a value or an aggregate such as sum(... for ...).
    if isinstance(e, list):
        return [_calls_in_scope(x, aliases) for x in e]
    if isinstance(e, tuple):
        if len(e) == 3 and e[0] == 'call' and isinstance(e[2], list):
            name, args = e[1:]
            base = name.rstrip("'")
            if name in ('localmaxima', 'localminima') and name not in aliases and args and args[0][0] == 'name':
                f = args[0][1]
                args = [('name', aliases.get(f, f)), *args[1:]]
            return ('call', aliases.get(base, base) + name[len(base):], _calls_in_scope(args, aliases))
        return tuple(_calls_in_scope(x, aliases) for x in e)
    return e


def _user_functions(q, shared):
    """Hide built-in spellings from symbolic rules on a private copy of this reading.
    Keep the original program intact for the independent checker and K1.
    """
    from copy import copy
    names = q.defs.keys() | (shared.defs.keys() if shared else set())
    aliases = {f: '@fn_' + f for f in names
               if f in RULED_NAMES or f in Ev.SPECIAL or hasattr(Ev, 'b_' + f)}
    if not aliases:
        return q, shared

    def rename(e):
        return _calls_in_scope(e, aliases)

    def scoped(part):
        if part is None:
            return None
        out = copy(part)
        out.defs = {aliases.get(f, f): (args, rename(body)) for f, (args, body) in part.defs.items()}
        out.lets = {n: rename(e) for n, e in part.lets.items()}
        out.derived = {n: rename(e) for n, e in part.derived.items()}
        out.odes = {n: Ode(n, o.var, o.order, rename(o.rhs), rename(o.x0), rename(o.inits))
                    for n, o in part.odes.items()}
        for attr in ('expressions', 'givens', 'finds', 'answer', 'pick', 'options', 'expects', 'checks', 'windows'):
            setattr(out, attr, rename(getattr(part, attr)))
        return out
    return scoped(q), scoped(shared)


def run_single(q, shared=None, choices=None):
    q, shared = _user_functions(q, shared)
    row = root_scope.run(q, _single, shared, choices)
    if row.get('detail'):
        row['detail'] = row['detail'].replace('@fn_', '')
    for warning in integer_window.warnings(q):
        row.setdefault('warnings', []).append(warning)
    return row


def _single(q, shared, choices):
    """Run one reading, then apply the declared bounds and re-check the answer."""
    t0 = time.time()
    ctx = {'solver': None, 'givens': [], 'finds': [], 'env': {}}
    res = compute(q, shared, ctx)
    if res['status'] != 'ANSWERED':
        return res
    if choices is not None and res['option'] is not None:
        choices.append(ctx['ans'])
    mk, env = ctx['mk'], dict(ctx['env'], ANS=ctx['ans'])

    def refuse(status, detail, refuted):
        res.update(status=status, option=None, answer=None, detail=detail, time=round(time.time() - t0, 2))
        if refuted:
            res['refuted'] = True
        return res
    try:
        ctx['deadline'] = guard.deadline()
        for src, kind, target in q.expects:
            v = ctx['ans'] if target is None else ctx['evaluate'](target, env)
            r = guard.expectation(kind, v, ctx['evaluate'])
            if r is None and (target is not None or not q.options):
                exact = guard.exact_endpoint(q.answer if target is None else target, v, mk)
                if exact is not None:
                    r = guard.expectation(kind, exact, ctx['evaluate'])
            if r is False:
                return refuse('OUT_OF_BOUNDS', 'expected %s, got %s' % (src, show(v)), True)
            if r is None:
                return refuse('INCONCLUSIVE', 'cannot decide the bound "%s" for %s' % (src, show(v)), False)
        reasons = {**{n: g for n, g in (shared.derived if shared is not None else {}).items() if n not in q.lets}, **q.derived}
        loose = reasons and hand.unproved(reasons, ctx['defs'], ctx['lets'], q.odes, guard.deadline(), ctx['env'])
        if loose:
            res['level'], res['unproved'] = 'TESTED', ['%s: %s' % x for x in loose]
        ctx['deadline'] = guard.deadline()
        tally, points = guard.recheck(ctx['solver'], ctx['givens'], ctx['finds'], mk, q.odes)
        ctx['deadline'] = guard.deadline()
        mine = guard.declared(q.checks, points, env, mk, q.odes)
    except (Inconclusive, NotDifferentiable) as e:
        return refuse('INCONCLUSIVE', 'bounds or checks: %s' % e, False)
    except (FlkError, EmptyDomain, Inexact, ZeroDivisionError, OverflowError, RecursionError,
            TypeError, ValueError, IndexError, KeyError, AttributeError) as e:
        return refuse('ERROR', 'bounds or checks cannot be evaluated: %s: %s' % (type(e).__name__, e), False)
    own = tally.result(len(points))
    tally.seen += mine.seen
    for k, what in mine.first.items():
        tally.first.setdefault(k, what)
    res['check'] = tally.result(len(points))
    if res['check']['status'] == 'failed':
        # a condition the translator took from the question fails: the reading is wrong. If the
        # engine's own re-check fails the engine is at fault, and nothing is refuted.
        return refuse('ERROR', 'answer check failed: %s' % res['check']['detail'], own['status'] != 'failed')
    res['time'] = round(time.time() - t0, 2)
    return res


def compute(q, shared, ctx):
    t0 = time.time()
    ctx['deadline'] = t0 + TIME_LIMIT
    lib = stdlib()
    defs = dict(lib.defs)
    lets = dict(lib.lets)
    if shared is not None:
        defs.update(shared.defs)
        lets.update(shared.lets)
    defs.update(q.defs)
    lets.update(q.lets)
    # A formal parameter is local even when a later symbolic pass inlines lets.
    from . import symdiff
    outer = NAMES | lets.keys() | {n for n, _ in q.vars}
    for f, (params, body) in defs.items():
        if not outer.isdisjoint(params):
            defs[f] = symdiff.local_params(params, body, outer, defs)
    flags = set()

    letcache = {}

    def mk(mode):
        e = Ev(defs, lets, q.odes, ctx['deadline'], mode)
        e.flags = ctx.get('flags', flags)
        e.letcache = letcache
        return e

    def evaluate(ast, env):
        try:
            return mk('exact').ev(ast, dict(env))
        except Inexact:
            e = mk('interval')
            edge = e.unhandled()
            v = e.ev(ast, dict(env))
            if e.unhandled() > edge:
                raise Inconclusive('an argument may lie outside the domain of a function (such as sqrt or log of a '
                                   'number that may be negative or zero): its value is not decided')
            return v

    ctx['mk'], ctx['evaluate'], ctx['defs'], ctx['lets'] = mk, evaluate, defs, lets

    def answered(value, option, text):
        ctx['ans'], ctx['env'] = value, env
        ctx['flags'] = set()  # what the guards evaluate later is not evidence for the answer
        return finish(res, 'ANSWERED', option, text, flags, t0)

    res = {'q': q.qid, 'defects': q.defects}
    if getattr(q, 'broken', None):
        return finish(res, 'ERROR', None, None, flags, t0, 'syntax: ' + q.broken)
    try:
        integer_window.require(q)
        wrong = mistakes(q, defs, lets, shared)
        if wrong:
            raise FlkError('; '.join(wrong))
        env = {}
        solver = None
        if q.vars:
            vs = []
            extra = []
            from . import conicbox  # a proved box around an ellipse or circle that a given describes (quod/conicbox.py)
            reals = [nme for nme, spec in q.vars if parse_domain(spec, mk)[0] != 'int']
            proved = conicbox.box(q.givens, set(reals)) if len(reals) == len(q.vars) else {}
            whole_line = None
            for nme, spec in q.vars:
                inner = []
                d = parse_domain(spec, mk, inner)
                if len(q.vars) == 1 and d[:3] == ('real', -math.inf, math.inf):
                    whole_line = nme  # declared domain, before any search narrowing
                if d[0] == 'int':
                    vs.append(Var(nme, 'int', d[1], d[2]))
                else:
                    declared = ends = exact_ends(spec, mk)
                    if inner:
                        inner = [q0 if q0 is not None else b for q0, b in zip(declared, inner)]
                    lo, hi, lo_open, hi_open = d[1], d[2], d[3], d[4]
                    if nme in proved:  # ends rounded outwards; a smaller declared range is kept
                        plo, phi = proved[nme]
                        if plo > lo:
                            lo, lo_open, ends = math.nextafter(float(plo), -math.inf), False, (plo, ends[1])
                        if phi < hi:
                            hi, hi_open, ends = math.nextafter(float(phi), math.inf), False, (ends[0], phi)
                        res.setdefault('proved_range', {})[nme] = [str(plo), str(phi)]
                    vs.append(Var(nme, 'real', lo, hi, lo_open, hi_open))
                    vs[-1].exact = ends
                    if inner:
                        vs[-1].membership = (*inner, d[3], d[4])
                        vs[-1].endpoints = domain_expressions(spec, defs)
                    if d[3] and not math.isinf(d[1]):
                        extra.append(('cmp', ['>'], [('name', nme), ('num', declared[0] if declared[0] is not None else Fraction(d[1]))]))
                    if d[4] and not math.isinf(d[2]):
                        extra.append(('cmp', ['<'], [('name', nme), ('num', declared[1] if declared[1] is not None else Fraction(d[2]))]))
            from . import factorsplit, symdiff  # conditions that follow from the givens by factoring (quod/factorsplit.py)
            expanded = q.givens
            try:
                expanded = [symdiff.inline(g, defs, lets) for g in q.givens]
                implied = factorsplit.implied(expanded, [v.name for v in vs])
            except symdiff.NotDifferentiable:
                implied = []

            def new_search():
                # Specialization and objective-specific bounds belong to one find.
                # Deferred comparisons must keep the solver that proved their bound.
                search = Solver(mk, vs, q.givens + extra + implied)
                search.declared_givens = q.givens
                search.base_givens = q.givens + extra  # without implied ones, for find set
                search.hints = certify.parse_hints(q.hints)
                return search

            solver = new_search()
            ctx['solver'], ctx['givens'] = solver, q.givens + extra
            if q.givens:
                # Counts, lists and quantifiers can legitimately describe an empty set.
                # A find never referenced by the question cannot justify a constant.
                asked = [q.pick, *(q.options or [])] if q.pick is not None else q.answer
                used = free_names(asked, frozenset(), defs, lets, frozenset())
                if not any(n in used for n, _, _ in q.finds):
                    _require_feasible(q, solver, evaluate)
                    flags.update(solver.flags)
                    solver.specialize({})
        elif q.givens:  # conditions on the data alone (T1 Q21, 72% + 65% - 30% > 100%): a false one means no answer, never skipped
            for g in q.givens:
                v = evaluate(g, env)
                if v is False:
                    raise Refuted('the conditions have no solution')
                if v is not True:
                    raise Inconclusive('a condition on the given data cannot be decided')
        equals = {}  # extreme value -> a test whether a constant is proved to be equal to it
        reaches = {}  # extreme value -> (1 for max, -1 for min; a test whether an exact point reaches a constant)

        def settled(ast):
            from .bounds import settled
            return evaluate(settled(ast, equals, defs, lets, reaches), env)
        for name, kind, body in q.finds:
            if solver is None:
                raise FlkError("'find' needs at least one 'var'")
            if ctx['finds']:
                solver = new_search()
            if whole_line and q.givens and kind in ('count', 'solutions') and name in used:
                # Ignore literal identities only for the root guard. The solver keeps every given.
                equations = [e for g, e in zip(q.givens, expanded)
                             if not (g[:2] == ('cmp', ['=']) and g[2][0][0] == 'num' and g[2][0] == g[2][1])]
                if len(equations) == 1:
                    root_scope.check_equation(whole_line, equations[0], mk)
            env[name] = run_find(solver, kind, body, mk)
            if kind in ('max', 'min', 'sup', 'inf') and solver.spot:
                own = getattr(solver, 'spot_owner', solver)  # the smaller problem, when an unknown was removed
                equals[name] = lambda c, spot=solver.spot, own=own: own.equals(spot, c)
                reaches[name] = (1 if kind in ('max', 'sup') else -1, lambda c, spot=solver.spot, own=own: own.reaches(spot, c))
            ctx['finds'].append((name, kind, body, env[name], list(solver.witnesses)))
            if kind in ('forall', 'exists'):
                if solver.claim_witness is not None:
                    res['witness'] = {k: show(v) for k, v in sorted(solver.claim_witness.items())}
                from . import k1export
                try:  # a certificate for ChatGPT's independent checker K1, where its format can express the claim
                    if q.windows:
                        raise k1export.Unsupported('integer search window')
                    query, proof = k1export.claim_certificate(kind, body, vs, q.givens, env[name], solver.claim_witness,
                                                              solver.claim_cover, solver.claim_out, solver.claim_nowhere)
                    res['k1'] = {'query': query, 'proof': proof}
                    if solver.claim_witness is not None:
                        res['witness'] = {k: str(k1export.witness_value(v))
                                          for k, v in sorted(solver.claim_witness.items())}
                except k1export.Unsupported as ex:
                    res['k1_unsupported'] = str(ex)
            flags.update(solver.flags)
            if solver.certified_roots:
                res['certified'] = max(res.get('certified', 0), solver.certified_roots)
        if q.pick is not None:
            if not q.options:
                raise FlkError("'pick' needs 'options'")
            verdicts, ovals = [], []
            for k, opt in enumerate(q.options):
                ov = evaluate(opt, env)
                ovals.append(ov)
                verdict = evaluate(q.pick, {**env, 'OPT': ov})
                if verdict is None and _refinable([q.pick, opt], lets, defs, q.odes, env):
                    verdict = _hiprec(q.pick, None, {**lets, 'OPT': opt}, ctx['deadline'], res)
                    if verdict is not None:
                        flags.add('BOUNDED')
                verdicts.append(verdict)
            res['verdicts'] = [show(v) for v in verdicts]
            res['options'] = [show(v) for v in ovals]
            trues = [k for k, v in enumerate(verdicts) if v is True]
            unknown = [k for k, v in enumerate(verdicts) if v is None]
            if len(trues) + len(unknown) == 1:
                k = (trues + unknown)[0]
                if unknown:
                    flags.add('BOUNDED')
                    res['elimination'] = True  # the other options fail; this one is not shown to hold
                return answered(ovals[k], k + 1, str(k + 1))
            if not trues and not unknown:
                return finish(res, 'NO_OPTION', None, None, flags, t0, 'no option satisfies the condition')
            return finish(res, 'INCONCLUSIVE', None, None, flags, t0,
                          'true: %s, undecided: %s' % ([k + 1 for k in trues], [k + 1 for k in unknown]))
        if q.answer is None:
            raise FlkError("question has no 'answer'")
        took = time.time()
        ans = evaluate(q.answer, env)
        took = time.time() - took
        if _undecided(ans) and equals:
            ans = settled(q.answer)
        if _undecided(ans) and _on_integral(q.answer, defs, lets):
            ans = _refine(lambda: evaluate(q.answer, env), letcache, ctx['deadline'], took, res)
            if not _undecided(ans):
                ctx.get('flags', flags).add('BOUNDED')  # decided by enclosures of integrals
        if _undecided(ans) and _refinable(q.answer, lets, defs, q.odes, env):
            ans = _hiprec(q.answer, ans, lets, ctx['deadline'], res)
            if not _undecided(ans):
                ctx.get('flags', flags).add('BOUNDED')  # decided by rigorous enclosures, not by exact algebra
        if _undecided(ans):
            raise Inconclusive('the truth of the answer could not be decided')
        if (_has_interval(ans) and _has_floor(q.answer)
                and _refinable(q.answer, lets, defs, q.odes, env)):
            exact = _exact_floors(q.answer, lets, ctx['deadline'])
            if exact is not q.answer:
                ans = evaluate(exact, env)
                ctx.get('flags', flags).add('BOUNDED')  # floors decided by rigorous enclosures, not by exact algebra
        if _unbounded(ans):
            raise Inconclusive('no finite error bar')
        res['value'] = show(ans)
        if _has_interval(ans):
            flags.add('BOUNDED')  # an enclosure, not an exact value
        if q.options:
            matches, unknown = [], []
            ovals, oraw = [], []
            for k, opt in enumerate(q.options):
                ov = evaluate(opt, env)
                ovals.append(show(ov))
                oraw.append(ov)
                if _rational(ans) and _rational(ov):
                    r = ans == ov  # doubles cannot tell large exact values apart
                else:
                    r = mk('interval').cmp1('=', mk('interval').to_mode(ans), mk('interval').to_mode(ov))
                if r is None and q.answer != opt:
                    # A single overlapping candidate can still be unequal.
                    comparison = ('cmp', ['='], [q.answer, opt])
                    if _refinable(comparison, lets, defs, q.odes, env):
                        r = _hiprec(comparison, None, lets, ctx['deadline'], res)
                        if r is not None:
                            flags.add('BOUNDED')
                if r is True:
                    matches.append(k)
                elif r is None:
                    unknown.append(k)
            res['options'] = ovals
            cands = matches + unknown
            if len(cands) == 1:
                if unknown:
                    res['elimination'] = True  # every other option is proved unequal; this one is not proved equal
                return answered(oraw[cands[0]], cands[0] + 1, str(cands[0] + 1))
            if not cands:
                return finish(res, 'NO_OPTION', None, None, flags, t0, 'value matches no option')
            return finish(res, 'INCONCLUSIVE', None, None, flags, t0,
                          'value compatible with options %s' % [k + 1 for k in cands])
        if q.integer:
            v = creal(ans)
            if isinstance(v, bool):  # E08: a truth value is not the integer 1 or 0
                return finish(res, 'ERROR', None, None, flags, t0, 'integer needs a number, got a truth value')
            if isinstance(v, (int, Fraction)):
                if Fraction(v).denominator != 1:
                    return finish(res, 'NO_OPTION', None, None, flags, t0, 'value %s is not an integer' % v)
                return answered(v, None, str(int(v)))
            if isinstance(v, I):
                lo, hi = math.ceil(v.lo - 0.0), math.floor(v.hi + 0.0)
                if lo == hi and max(abs(v.lo - lo), abs(v.hi - lo)) <= 1e-4:
                    # the question promises a whole number and the value lies within 1e-4 of this one only:
                    # the answer rests on that promise, not on a proof that the value is whole
                    flags.add('BOUNDED')
                    res['basis'] = "whole number by the question's promise: the value lies within 1e-4 of %d" % lo
                    return answered(Fraction(int(lo)), None, str(int(lo)))
                if v.width < 0.5 and lo == hi:
                    return finish(res, 'INCONCLUSIVE', None, None, flags, t0,
                                  'not shown to be a whole number: %s is not within 1e-4 of %d' % (show(v), lo))
                if v.width < 0.5 and lo > hi:
                    return finish(res, 'NO_OPTION', None, None, flags, t0, 'value is not an integer')
                return finish(res, 'INCONCLUSIVE', None, None, flags, t0, 'enclosure too wide: %s' % show(v))
            raise FlkError('integer answer expected, got %s' % show(v))
        return answered(ans, None, show(ans))
    except (Inconclusive, NotDifferentiable) as e:
        return finish(res, 'INCONCLUSIVE', None, None, flags, t0, str(e))
    except Refuted as e:
        res['refuted'] = True
        return finish(res, 'ERROR', None, None, flags, t0, 'FlkError: %s' % e)
    except (FlkError, FlkSyntaxError, EmptyDomain, ZeroDivisionError, OverflowError, RecursionError,
            TypeError, ValueError, IndexError, KeyError, AttributeError, Inexact) as e:
        return finish(res, 'ERROR', None, None, flags, t0, '%s: %s' % (type(e).__name__, e))


def _require_feasible(q, solver, evaluate):
    # The search proposes a witness. It cannot prove inconsistency here.
    # Use a tautology the exact affine fallback can handle, even between adjacent floats.
    ok, candidate = solver.claim('exists', parse_expr('0 = 0'))
    fail = 'cannot establish a feasible assignment for the given conditions'
    if not ok or candidate is None:
        raise Inconclusive(fail)
    # Replay original givens at a single point. The search can return a box,
    # and outward-rounded endpoints are insufficient for membership.
    point = {n: Fraction(x.mid) if isinstance(x, I) else Fraction(x) for n, x in candidate.items()}
    for n, spec in q.vars:
        if spec[0] not in '[(':
            continue  # R or a finite integer range enumerated by the solver
        bounds = split_top(spec[1:-1], ',')
        for text, op in zip(bounds, ('>' if spec[0] == '(' else '>=', '<' if spec[-1] == ')' else '<=')):
            if text.strip() in ('inf', '+inf', '-inf'):
                continue
            if evaluate(('cmp', [op], [('num', point[n]), domain_expr(text, solver.mk('exact').defs)]), {}) is not True:
                raise Inconclusive(fail)
    if not all(evaluate(g, point) is True for g in q.givens):
        raise Inconclusive(fail)


def run_find(solver, kind, body, mk):
    if kind == 'value':
        vals = solver.values(body)
        if not vals:
            if getattr(solver, 'tail_open', False):
                # nothing in the part searched, and a tail beyond it not ruled out: never "no solution" (x^2 = 10^40)
                raise Inconclusive('no solution up to about 2.4e17; one may lie beyond, where the search does not reach')
            raise Refuted('the conditions have no solution')
        # One hull per certified root. Distinct integer assignments and
        # distinct clusters must still agree on the requested value.
        for a, b in reversed(solver.image_groups):
            vals[a:b] = [merge(vals[a:b], mk, one_image=True)]
        return merge(vals, mk, solver.one_image)
    if kind == 'solutions':
        sols = solver.solutions()
        if body is None:
            raise FlkError('solutions needs an expression')
        out = []
        for env in sols:
            e = mk('exact')
            try:
                out.append(e.ev(body, dict(env)))
            except Inexact:
                out.append(mk('interval').ev(body, dict(env)))
        return out
    if kind == 'count':
        return Fraction(len(solver.solutions()))
    if kind == 'set':  # the exact solution set in one real unknown (quod/realset.py)
        from . import realset
        if body is None or body[0] != 'name':
            raise FlkError('set needs the unknown: find s = set x')
        try:
            out = realset.solve(solver, body[1], mk)
        except realset.NotSet as e:
            raise Inconclusive('the solution set is not computed: %s' % e)
        solver.witnesses = []
        return out
    if kind in ('max', 'min', 'sup', 'inf'):
        solver.spot_owner = solver
        from . import eliminate  # an unknown that an equation gives outright is removed first (quod/eliminate.py)
        from . import quadopt  # an exact quadratic over all of R^n (quod/quadopt.py)
        red = eliminate.reduced(solver, body)
        if red is not None:
            vs, gs, tg, bk = red[0].vars, red[2], red[1], red[3]
        else:
            got = eliminate.plain(solver, body) if not solver.has_eq else None
            vs, gs, tg, bk = (solver.vars, got[1], got[0], dict) if got else (None, None, None, None)
        exact = quadopt.optimum(vs, gs, tg, kind) if vs is not None else None
        if exact is not None:
            value, point = exact
            solver.witnesses = [bk({k: I.of(v) for k, v in point.items()})]
            solver.spot = None
            return value
        if red is not None:
            sub, target, _, back = red
            try:
                v = sub.optimum(target, kind)
            except Inconclusive as e:
                if 'time limit' in str(e):
                    raise
            else:
                solver.witnesses = [back(w) for w in sub.witnesses]
                solver.spot, solver.spot_owner = sub.spot, sub
                solver._flags |= sub.flags
                return v
        return solver.optimum(body, kind)
    if kind in ('forall', 'exists'):
        if body is None:
            raise FlkError('%s needs a condition' % kind)
        truth, solver.claim_witness = solver.claim(kind, body, tol=1e-6)
        solver.witnesses = []
        return truth
    raise FlkError('unknown find kind %s' % kind)


def merge(vals, mk, one_image=False):
    """An enclosure is a range, never an equality tolerance."""
    exact = [v for v in vals if isinstance(creal(v), (int, Fraction))]
    if exact and len(exact) == len(vals):
        distinct = set(Fraction(creal(v)) for v in exact)
        if len(distinct) == 1:
            return exact[0]
        raise Refuted('the conditions give several values: %s' % sorted(distinct)[:6])
    shape = _shape(vals[0])
    if any(_shape(v) != shape for v in vals):
        raise Refuted('the conditions give lists of different lengths')
    rows = [[creal(x) for x in _entries(v)] for v in vals]
    if any(isinstance(x, (QC, CI)) for row in rows for x in row):
        raise Inconclusive('cannot merge a nonreal target in a real value search')
    if all(isinstance(x, (int, Fraction)) for row in rows for x in row):
        if all(row == rows[0] for row in rows):
            return vals[0]
        raise Refuted('the conditions give several values: %s' % ', '.join(map(show, vals[:6])))

    out = []
    unresolved = False
    for column in zip(*rows):
        xs = [I.of(x) for x in column]
        if not one_image and len(xs) > 1:
            if max(x.lo for x in xs) > min(x.hi for x in xs):
                raise Refuted('the conditions give several values: %s' % ', '.join(map(show, vals[:6])))
            unresolved |= any(x.lo != x.hi for x in xs)
        out.append(I(min(x.lo for x in xs), max(x.hi for x in xs)))
    if unresolved:
        raise Inconclusive('overlapping enclosures do not establish a unique value')
    return _reshape(shape, iter(out))


def _shape(v):
    return [_shape(x) for x in v] if isinstance(v, list) else None


def _entries(v):
    return [y for x in v for y in _entries(x)] if isinstance(v, list) else [v]


def _reshape(shape, entries):
    return next(entries) if shape is None else [_reshape(s, entries) for s in shape]


def _on_integral(ast, defs, lets, seen=None):
    """Does ast use integral, directly or through the lets and functions it names?"""
    seen = set() if seen is None else seen
    if isinstance(ast, (list, tuple)):
        if len(ast) > 1 and ast[0] == 'call' and ast[1] == 'integral':
            return True
        if len(ast) == 2 and ast[0] == 'name' and ast[1] not in seen:
            seen.add(ast[1])
            return _on_integral(lets.get(ast[1]), defs, lets, seen) or _on_integral(defs.get(ast[1]), defs, lets, seen)
        if len(ast) > 1 and ast[0] == 'call':
            base = ast[1].rstrip("'")
            key = ('call', base)
            if key not in seen:
                seen.add(key)
                if _on_integral(defs.get(base), defs, lets, seen):
                    return True
        return any(_on_integral(a, defs, lets, seen) for a in ast)
    return False


def _refine(again, letcache, deadline, took, res):
    """Evaluate an undecided answer again with the integral tolerance 10x smaller each round, down to 1e-13, while the next
    round (about 2.5x the last one) fits before the deadline. Stops when no integral was refined. Still an enclosure: BOUNDED."""
    from . import evaluate as E
    ans = None
    try:
        for tol in (1e-10, 1e-11, 1e-12, 1e-13):
            if time.time() + 2.5 * took > deadline:
                break
            E.INT_TOL, done = tol, E.INT_DONE[0]
            letcache.clear()
            t = time.time()
            try:
                ans = again()
            except (Inconclusive, Inexact, EmptyDomain, FlkError, ZeroDivisionError, OverflowError):
                ans = None
                break
            took = time.time() - t
            if not _undecided(ans):
                res['refined'] = tol
                break
            if E.INT_DONE[0] == done:
                break  # nothing that a smaller tolerance changes
    finally:
        E.INT_TOL = 1e-9
        letcache.clear()
    return ans


def _hiprec(ast, ans, lets, deadline, res):
    """The undecided comparisons of an answer (alone or in a list) evaluated again by quod/hiprec.py with growing precision.
    The answer is given back unchanged unless every undecided part is decided."""
    from . import hiprec
    if ans is None:
        v, bits = hiprec.decide(ast, lets, deadline)
        if v is not None:
            res['refined_bits'] = max(bits, res.get('refined_bits', 0))
        return v
    if isinstance(ans, list) and isinstance(ast, tuple) and ast[0] == 'list' and len(ast[1]) == len(ans):
        out, top = list(ans), 0
        for k, (a, v) in enumerate(zip(ast[1], ans)):
            if v is None:
                out[k], bits = hiprec.decide(a, lets, deadline)
                if out[k] is None:
                    return ans
                top = max(top, bits)
        res['refined_bits'] = top
        return out
    return ans


def _undecided(v):
    return v is None or isinstance(v, list) and any(map(_undecided, v))


def _unbounded(v):
    if isinstance(v, list):
        return any(_unbounded(x) for x in v)
    return isinstance(v, I) and not v.width < math.inf and v.lo < 1e300 and v.hi > -1e300  # a written inf is a value


def _refinable(ast, lets, defs, odes, env):
    """The scalar refiners know standard functions and lets, never local definitions.
    Check aliases transitively. An unresolved call stays on the ordinary path.
    """
    stack, seen = [ast], set()
    while stack:
        e = stack.pop()
        if isinstance(e, list):
            stack.extend(e)
        elif isinstance(e, tuple) and e:
            if e[0] == 'name':
                n = e[1]
                if n in env:
                    return False
                if n in lets and n not in seen:
                    seen.add(n)
                    stack.append(lets[n])
            elif e[0] == 'call' and (e[1] in defs or e[1] in odes):
                return False
            else:
                stack.extend(e[1:])
    return True


def _has_floor(ast):
    if not isinstance(ast, tuple):
        return isinstance(ast, list) and any(map(_has_floor, ast))
    return ast[0] == 'call' and ast[1] in ('floor', 'ceil') or any(_has_floor(x) for x in ast[1:])


def _exact_floors(ast, lets, deadline):
    """The answer with every floor(...) and ceil(...) of a closed expression replaced by its integer, each proved by
    quod/hiprec.py (k <= value < k + 1 from the rational ends of an enclosure). The same object comes back when none was
    replaced. A floor that stays between two integers raises Inconclusive naming them: never a choice by decimals."""
    from . import hiprec
    if isinstance(ast, list):
        out = [_exact_floors(x, lets, deadline) for x in ast]
        return ast if all(a is b for a, b in zip(out, ast)) else out
    if not isinstance(ast, tuple):
        return ast
    # Rewriting a bound expression with the outer let table captures names.
    # Leave every binding form (including filters and lazy branches) intact.
    if ast[0] == 'comp' or (ast[0] == 'call' and ast[1] in Ev.SPECIAL):
        return ast
    if ast[0] == 'call' and ast[1] in ('floor', 'ceil') and len(ast[2]) == 1:
        up = ast[1] == 'ceil'
        arg = ('neg', ast[2][0]) if up else ast[2][0]
        r = hiprec.floor_of(arg, lets, deadline)
        if r is None:
            return ast
        if r[0] == 'between':
            from . import quadratic
            k = quadratic.floor_of(arg, lets)  # an exact integer value: decided by exact arithmetic with one square root
            if k is not None and r[1] <= k <= r[2]:
                return ('num', Fraction(-k if up else k))
            a, b = (-r[2], -r[1]) if up else (r[1], r[2])
            raise Inconclusive('the %s lies between %d and %d: the enclosures never separate them (the value may be an exact integer)'
                               % (ast[1], a, b) if b - a < 4 else 'the %s could not be decided' % ast[1])
        return ('num', Fraction(-r[1] if up else r[1]))
    out = tuple(_exact_floors(x, lets, deadline) for x in ast)
    return ast if all(a is b for a, b in zip(out, ast)) else out


def _has_interval(v):
    if isinstance(v, (I, CI)):
        return True
    if isinstance(v, list):
        return any(_has_interval(x) for x in v)
    return False


def finish(res, status, option, answer, flags, t0, detail=None):
    if status == 'NO_OPTION':
        res['refuted'] = True
    lvl = 'EXACT'
    for lv in LEVELS:
        if lv in flags:
            lvl = lv
    res.update({'status': status, 'option': option, 'answer': answer, 'level': lvl,
                'time': round(time.time() - t0, 2)})
    if detail:
        res['detail'] = detail
    return res


def _bars(v):
    """E10: the printed centre with a radius measured from that centre and rounded up, so the printed interval always
    contains the computed one"""
    from decimal import Decimal, ROUND_CEILING
    if not (math.isfinite(v.lo) and math.isfinite(v.hi)):
        return '%.12g (+/- %.1e)' % (v.mid, v.width / 2)  # an unbounded end: the printed radius is infinite anyway
    text = '%.12g' % v.mid
    m = Decimal(text)
    rad = max(Decimal(v.hi) - m, m - Decimal(v.lo))
    if rad <= 0:
        return '%s (+/- 0.0e+00)' % text
    q = Decimal(1).scaleb(rad.adjusted() - 1)
    up = (rad / q).to_integral_value(rounding=ROUND_CEILING) * q
    return '%s (+/- %s)' % (text, '{:.1e}'.format(up))


# E03: names that other parts of the engine recognise by their spelling (signs, domains, smoothness, special forms), so a
# user's definition of one of them would inherit rules that do not hold for it
RULED_NAMES = frozenset({'exp', 'cosh', 'sinh', 'tanh', 'sqrt', 'cbrt', 'abs', 'ln', 'log', 'log2', 'log10', 'sin', 'cos',
                         'tan', 'cot', 'sec', 'csc', 'cosec', 'atan', 'asin', 'acos', 'floor', 'ceil', 'frac', 'sgn',
                         'mod', 'min', 'max', 'fact', 'factorial', 'cases', 'integral', 'limit', 'suminf', 'limseq',
                         'identity', 'deriv', 'smooth', 'det', 'linsolve', 'len', 'dot', 'cross', 'im', 're', 'arg',
                         'conj', 'series'})


def _chosen(r):
    """M05: the text of the chosen option, when the reading lists its options"""
    opts, k = r.get('options'), r.get('option')
    if isinstance(opts, list) and isinstance(k, int) and 1 <= k <= len(opts):
        return ' '.join(str(opts[k - 1]).split())
    return None
