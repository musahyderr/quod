"""Is a question's answer typed in rather than computed? Read from the parsed program, computing nothing.

Typed in: a number, or one dressed up (`42+0`, `x := 42` then `answer x`, `f(42)` with f(x) := x), or arithmetic on bare
numbers (`6*7`), or an option picked by comparing typed options with a typed value. Computed: anything that uses an
unknown, an operator or function, or arithmetic on a named value (`let n = 10`, `answer n*(n+1)/2`).
It cannot catch every disguise (`sqrt(1764)`, `let x = 41` then `x+1`): compare `restated` with the question.
"""
from quod.program import parse_program, variant

NAMES = ('pi', 'e', 'i', 'inf', 'true', 'false')
MAX_STEPS = 20000


class Computed(Exception):
    pass


def typed(e, q, env, seen, steps):
    """(named, value) of a typed-in expression; value is its number if it is a bare one. Computed otherwise."""
    steps[0] += 1
    if steps[0] > MAX_STEPS:
        raise Computed
    kind = e[0]
    if kind == 'num':
        return False, e[1]
    if kind == 'list':
        return any([typed(x, q, env, seen, steps)[0] for x in e[1]]), None
    if kind == 'neg':
        return typed(e[1], q, env, seen, steps)[0], None
    if kind == 'name':
        name = e[1]
        if name in env:
            return env[name]
        if name in q.lets and name not in seen:
            body = q.derived.get(name) or q.lets[name]  # a proved constant is as computed as its reason
            return True, typed(body, q, {}, seen | {name}, steps)[1]
        if name in NAMES:
            return False, None
        raise Computed
    if kind == 'call' and e[1] in q.defs and e[1] not in seen:
        params, body = q.defs[e[1]]
        if len(params) != len(e[2]):
            raise Computed
        inner = {p: typed(a, q, env, seen, steps) for p, a in zip(params, e[2])}
        return typed(body, q, inner, seen | {e[1]}, steps)
    if kind == 'bin':
        op, a, b = e[1:]
        if op in '-/' and a == b:
            return False, None
        left, right = [attempt(x, q, env, seen, steps) for x in (a, b)]
        if op == '*' and any(x and x[1] == 0 for x in (left, right)):
            return False, 0
        if left is None or right is None:
            raise Computed
        neutral = 0 if op in '+-' else 1
        if right[1] == neutral:
            return left
        if left[1] == neutral and op in '+*':
            return right
        if left[0] or right[0]:  # arithmetic on a named value is a computation from it
            raise Computed
        return False, None
    raise Computed


def attempt(e, q, env, seen, steps):
    try:
        return typed(e, q, env, seen, steps)
    except Computed:
        return None


def bare(e, q):
    return attempt(e, q, {}, frozenset(), [0]) is not None


def question_typed(q):
    if q.answer is not None:
        return bare(q.answer, q)
    p = q.pick
    if p is None or p[0] != 'cmp' or ('name', 'OPT') not in p[2] or not q.options:
        return False
    return all(bare(x, q) for x in p[2] if x != ('name', 'OPT')) and all(bare(x, q) for x in q.options)


def typed_questions(program):
    """Names of the questions whose answer is typed in, under any of their readings."""
    shared, qs = parse_program(program)
    out = set()
    for q in qs:
        for label in q.readings or [None]:
            try:
                v = variant(q, label) if label else q
                for field in ('defs', 'lets', 'derived'):
                    setattr(v, field, {**getattr(shared, field), **getattr(v, field)})
                if question_typed(v):
                    out.add(q.qid)
            except Exception:  # a broken question gets no answer from run.py either
                continue
    return out
