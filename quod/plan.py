"""Opt-in, one-pass cost planner for restricted exact reductions and positive inequalities. Proposals have no authority."""
import copy
import math
import os
import sys
import time
from fractions import Fraction as F

if __package__:
    from . import program, sum_replay as replay
    from .solve import _affine

MIN_TERMS = 128
METHOD_LIMIT = 16


def select(q, shared):
    """Estimate work in term evaluations; never evaluate an unbounded expression."""
    e = q.answer
    if e and e[:2] == ('call','deriv'):
        from . import jets
        digest = replay.shape(q,shared)
        args = jets.parameters(e)
        return digest, [], [('jet',args)], [0,(1+args[-1])**2]
    if not e or e[0] not in ('bin', 'comp'):
        return None
    digest = replay.shape(q, shared)
    items, cost, budget = [], [0, 0], [METHOD_LIMIT]

    def choose(t, k, a, b):
        budget[0] -= 1
        replay.need(budget[0] >= 0)
        if t[:2] == ('call', 'mod') and len(t[2]) == 2:
            m = int(replay.literal(t[2][1]))
            replay.need(1 <= m <= 256)
            replay.integer_poly(t[2][0], k)
            return ('residues', m), 2*m
        try:
            u, v = replay.degrees(t, k, a, b)
        except replay.Unsupported:
            u = v = 100
        if v == 0 and u <= 12:
            return ('newton',u), (u+2)**2
        # Look for two proportional slopes with small positive index shift.
        additive = t[0] == 'bin' and t[1] in ('+', '-')
        both_quotients = additive and all(z[:2] == ('bin','/') for z in t[2:])
        if v <= 30 and u <= 30 and (not additive or both_quotients):
            den, stack = [], [t]
            while stack and len(den) <= 2:
                x = stack.pop()
                if x[:2] == ('bin','/'):
                    factors = [x[3]]
                    while factors:
                        y = factors.pop()
                        if y[:2] == ('bin','*'):
                            factors.extend(y[2:])
                        else:
                            f = _affine(y,k)
                            if f and f[0]:
                                den.append(f[1]/f[0])
                    stack.append(x[2])
                elif x[0] == 'bin':
                    stack.extend(x[2:])
                elif x[0] == 'neg':
                    stack.append(x[1])
            if len(den) == 2:
                l, r = sorted(den)
                h = r-l
                if h.denominator == 1 and 1 <= h <= 32:
                    return ('shift',l,int(h)), 2*int(h)+max(u+2,v)+4
        if t[0] == 'bin' and t[1] in ('+', '-'):
            x, cx = choose(t[2], k, a, b)
            y, cy = choose(t[3], k, a, b)
            return ('split',x,y), cx+cy
        raise replay.Unsupported('outside planner grammar')

    def collect(e):
        if e[0] == 'comp' and e[1] in ('sum','count'):
            replay.need(len(items) < 8)
            k, a, b = replay.finite_range(e)
            cost[0] += b-a+1
            items.append((e[2], k, a, b, e[1]))
        elif e[0] == 'bin' and e[1] in ('+', '-', '*', '/'):
            collect(e[2])
            collect(e[3])
        else:
            replay.literal(e)
    collect(e)
    if cost[0] < MIN_TERMS:
        return None
    methods = []
    for t, k, a, b, agg in items:
        grid = None
        if agg == 'count' or t[:2] in (('call','floor'),('call','mod')):
            from . import lattice
            try:
                grid = lattice.decode(t,k,a,b,agg,proposing=True)
            except replay.Unsupported:
                if agg == 'count':
                    raise
        if (agg == 'sum' and t[:2] == ('call','mod') and len(t[2]) == 2
                and t[2][0][:2] == ('bin','^') and t[2][0][3] == ('name',k)):
            m = int(replay.literal(t[2][1]))
            replay.need(1 <= m <= 256)
            method,work = ('orbit',), 2*m + a.bit_length()
        elif grid:
            method, work = ('grid',grid), 4*grid[1].bit_length()
        else:
            method, work = choose(t,k,a,b)
        cost[1] += work
        methods.append(method)
    # Charge extra for certificate arithmetic. Enumeration stays available.
    if cost[0] <= 4*cost[1]:
        return None
    return digest, items, methods, cost


def propose(q, selection):
    digest, items, methods, _ = selection
    steps = []
    values = []
    if methods[0][0] == 'jet':
        from . import jets
        args = methods[0][1]
        return dict(format='flk-finite/2',target=digest,steps=[['jet',str(args[-1])]],
                    value=str(jets.solve(args)))
    if q.answer[0] == 'comp' and methods[0][0] == 'grid':
        # A single integer result needs no rational expression combiner.
        from . import lattice
        args = methods[0][1]
        return dict(format='flk-finite/2', target=digest, steps=[['grid', *map(str,args)]],
                    value=str(replay.checked(lattice.solve(args))))
    for (body, k, a, b, agg), method in zip(items, methods, strict=True):
        def part(t, plan):
            mode = plan[0]
            if mode == 'orbit':
                from . import lattice
                return lattice.orbit(t,k,a,b)
            if mode == 'grid':
                from . import lattice
                return ['grid', *map(str,plan[1])], F(lattice.solve(plan[1]))
            if mode == 'newton':
                v = [replay.evaluate(t,k,i) for i in range(a,a+plan[1]+1)]
                c = []
                while v:
                    c.append(v[0])
                    v = [y-x for x,y in zip(v,v[1:])]
                value = sum(z*math.comb(b-a+1,j+1) for j,z in enumerate(c))
                return ['newton',list(map(str,c))], F(value)
            if mode == 'shift':
                _, l, h = plan
                offset = l.numerator if l.denominator == 1 else l
                s = F(replay.evaluate(t,k,a)*(a+offset)*(a+offset+h),h)
                value = sum(F(s,i+offset)-F(s,b+1+j+offset) for j,i in enumerate(range(a,a+h)))
                return ['shift','1',str(l),str(s),h], value
            if mode == 'residues':
                m = plan[1]
                turns, left = divmod(b-a+1,m)
                table = [int(replay.evaluate(t[2][0],k,a+i)) % m for i in range(m)]
                return ['residues',m], F(sum(table)*turns+sum(table[:left]))
            x, v = part(t[2],plan[1])
            y, w = part(t[3],plan[2])
            return ['split',x,y], replay.checked(v+w if t[1] == '+' else v-w)
        proof, value = part(body,method)
        steps.append(proof)
        values.append(replay.checked(value))

    results = iter(values)
    def combine(e):
        if e[0] == 'comp':
            return next(results)
        if e[0] != 'bin':
            return replay.literal(e)
        x,y = combine(e[2]), combine(e[3])
        return replay.checked({'+':F.__add__, '-':F.__sub__, '*':F.__mul__, '/':F.__truediv__}[e[1]](x,y))
    version = 'flk-finite/2' if any(t[0] in ('grid','orbit') for t in steps) else 'flk-finite/1'
    return dict(format=version, target=digest, steps=steps, value=str(combine(q.answer)))


def attempt(q, shared):
    if q.windows:
        return None  # prove the full domain before considering a finite calculation
    if q.finds and q.answer and q.answer[0] == 'name':
        return None  # the positive-inequality planner is not ported to main (it needs its own review)
    if q.answer and q.answer[:2] == ('comp','count') and q.answer[4] is not None:
        from . import blocks
        return blocks.reduce(q, shared)
    plan = select(q, shared)
    if plan is None:
        return None
    proof = propose(q,plan)
    if not replay.verify(q,shared,proof,proof['value']):
        return None
    new = copy.copy(q)
    new.answer = ('num', F(proof['value']))
    row = program.run_question(new, shared)
    if row.get('status') != 'ANSWERED' or row.get('answer') != proof['value']:
        return None
    row.update(finite_receipt=proof, confirmed='engine-only', confirmation_scope='finite sum replay',
               final='not re-checked: internal exact replay only, external review pending',
               plan={'terms':plan[3][0], 'work_units':plan[3][1],
                     'rules':[x[0] for x in proof['steps']]})
    if proof['format']=='flk-finite/2':
        row['confirmation_scope'] = 'internal exact reduction'
    return row


def run_question(q, shared=None):
    start = time.monotonic()
    try:
        row = attempt(q, shared)
    except Exception:  # any failure of a plan falls back to the ordinary run; a plan has no authority
        row = None
    if row is None:
        # No rewrite loop and no accepting part of a failed plan.
        row = program.run_question(q, shared)
    row['time'] = round(time.monotonic()-start, 2)
    return row


def run_file(path, ids=None):
    from . import isolate, pool
    with open(path, encoding='utf8') as stream:
        _, qs = program.parse_program(stream.read(), os.path.basename(path))
    tasks = [(path, k, q, isolate.hard_limit(q)) for k,q in enumerate(qs)
             if not ids or q.qid in ids]
    for done in pool.run(tasks, script=os.path.abspath(__file__), memory_mb=isolate.MEMORY_MB):
        yield done.row


if __name__ == '__main__':
    engine = sys.argv[1]
    sys.path.insert(0, engine)
    from quod import pool

    def planned(q, shared):
        # Engine.fresh has just replaced every quod module for this question.
        from quod import plan
        return plan.run_question(q, shared)

    pool.serve(engine, runner=planned, lazy=True)
