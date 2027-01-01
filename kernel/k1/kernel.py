"""K1. Pure replay. The caller selects the approved query independently."""
import json
import re
import sys
from fractions import Fraction as F
from itertools import product
from math import gcd, isqrt
from pathlib import Path


class Bad(Exception):
    pass


class Pending(Exception):
    pass


def check(condition, why="invalid certificate"):
    if not condition:
        raise Bad(why)


def budget(condition, why="K1 size limit"):
    if not condition:
        raise Pending(why)


def seq(x, n=None):
    check(type(x) is list and (n is None or len(x) == n), "array shape")
    return x


def integer(x):
    check(type(x) is int, "integer required")
    return x


def rat(x):
    if type(x) is str:
        check(re.fullmatch(r"-?[0-9]+/[1-9][0-9]*", x), "fraction syntax")
        a, b = x.split("/")
        return F(int(a), int(b))
    return F(integer(x))


def pair(x):
    a, b = map(rat, seq(x, 2))
    check(a <= b, "reversed bounds")
    return a, b


def contains(outer, inner):
    return outer[0] <= inner[0] <= inner[1] <= outer[1]


def sign(x):
    return (x > 0) - (x < 0)


def interval(op, A, B):
    a, b = A
    c, d = B
    if op == "+":
        return a+c, b+d
    if op == "-":
        return a-d, b-c
    if op == "/":
        check(c*d > 0, "interval divisor contains zero")
        c, d = F(1)/d, F(1)/c
    else:
        check(op == "*")
    v = a*c, a*d, b*c, b*d
    return min(v), max(v)


def series(name, x, n):
    check(n >= 1)
    budget(n <= 4096 and max(x.numerator.bit_length(), x.denominator.bit_length())*n <= 150000)
    if name == "pi":
        check(x == 0)
        a, b = series("atan", F(1, 5), n)
        c, d = series("atan", F(1, 239), n)
        return 16*a-4*d, 16*b-4*c
    if name == "exp":
        y = abs(x)
        check(y < n+1, "geometric ratio")
        s, t = F(0), F(1)
        for j in range(n):
            s += t
            t *= y/(j+1)
        h = s+t/(1-y/(n+1))
        return (1/h, 1/s) if x < 0 else (s, h)
    if name == "ln":
        check(x > 0, "log domain")
        y = (x-1)/(x+1)
        s, t = F(0), 2*y
        for j in range(n):
            s += t/(2*j+1)
            t *= y*y
        e = abs(t)/((2*n+1)*(1-y*y))
        return s-e, s+e
    if name not in ("cos", "sin", "atan"):
        raise Pending("unknown series")
    check(abs(x) <= 1, "alternation range")
    s, t = F(0), F(1) if name == "cos" else x
    for j in range(n):
        s += t
        if name == "atan":
            t *= -x*x*(2*j+1)/(2*j+3)
        else:
            k = 2*j + (1 if name == "cos" else 2)
            t *= -x*x/(k*(k+1))
    return min(s, s+t), max(s, s+t)


def field(literal):
    tag, d, a, b = seq(literal, 4)
    check(tag == "Q" and integer(d) > 1 and isqrt(d)**2 != d, "field")
    return d, rat(a), rat(b)


def qsign(d, a, b):
    if a*b >= 0:
        return sign(a) or sign(b)
    return sign(a)*sign(a*a-d*b*b)


def qop(op, X, Y):
    d, a, b = X
    e, c, f = Y
    check(d == e, "mixed fields")
    if op == "+":
        return d, a+c, b+f
    if op == "-":
        return d, a-c, b-f
    if op == "/":
        norm = c*c-d*f*f
        check(norm != 0, "zero norm")
        c, f = c/norm, -f/norm
    else:
        check(op == "*")
    return d, a*c+d*b*f, a*f+b*c


def values(steps, query, evidence, result):
    kind, expr = seq(query, 2)
    nodes = {}
    used = set()
    cost = 0

    def get(i, typ):
        check(integer(i) in nodes, "forward or missing reference")
        used.add(i)
        term, value, size = nodes[i]
        check(len(value) == typ, "reference type")
        return term, value, size

    for idx, (op, args, out) in enumerate(steps, 1):
        size = 1
        if op == "point":
            x, = seq(args, 1)
            val = pair(out)
            check(val == (rat(x), rat(x)))
            term = x
        elif op == "series":
            name, x, n = seq(args, 3)
            val = pair(out)
            check(contains(val, series(name, rat(x), integer(n))), "series enclosure")
            term = [name] if name == "pi" else [name, x]
        elif op == "field":
            term, = seq(args, 1)
            val = field(out)
            check(field(term) == val)
        elif op == "sqrt":
            i, = seq(args, 1)
            E, X, s = get(i, 3)
            val = field(out)
            check(qsign(*val) >= 0 and qop("*", val, val) == X, "principal square root")
            term, size = ["sqrt", E], s+1
        elif op in ("+", "-", "*", "/", "q+", "q-", "q*", "q/"):
            i, j = seq(args, 2)
            typ = 3 if op.startswith("q") else 2
            E, X, s = get(i, typ)
            G, Y, t = get(j, typ)
            term, size = [op[-1], E, G], 1+s+t
            if typ == 3:
                val = field(out)
                check(val == qop(op[-1], X, Y), "field arithmetic")
            else:
                val = pair(out)
                check(contains(val, interval(op, X, Y)), "outward rounding")
        else:
            raise Pending("unknown value rule")
        cost += size
        budget(cost <= 200000)
        nodes[idx] = term, val, size
    last, = seq(evidence, 1)
    check(integer(last) == len(steps) > 0 and used == set(range(1, last)), "unused step")
    term, value, _ = nodes[last]
    check(term == expr, "different expression")
    if len(value) == 2:
        l, h = value
        if kind == "floor":
            check(integer(result) <= l and h < result+1, "strict floor bound")
        elif kind == "exact":
            check(l == rat(result) == h, "non-singleton")
        else:
            check(contains(pair(result), value), "bound")
    else:
        d, a, b = value
        if kind == "exact":
            if type(result) is list:
                check(value == field(result))
            else:
                check(b == 0 and a == rat(result))
        else:
            if kind == "floor":
                l = integer(result)
                h = l+1
            else:
                l, h = pair(result)
            check(qsign(d, a-l, b) >= 0 and qsign(d, a-h, b) <= (-1 if kind == "floor" else 0),
                  "field bound")


# Polynomials in ascending coefficient order. Internal coefficients are fractions.
def trim(p):
    while len(p) > 1 and p[-1] == 0:
        p.pop()
    return p


def poly(p):
    check(seq(p) and (len(p) == 1 or p[-1] != 0), "polynomial form")
    budget(len(p) <= 129)
    return [F(integer(a)) for a in p]


def add(p, q, scale=1):
    r = p[:] + [F(0)]*max(0, len(q)-len(p))
    for i, b in enumerate(q):
        r[i] += scale*b
    return trim(r)


def mul(p, q):
    r = [F(0)]*(len(p)+len(q)-1)
    for i, a in enumerate(p):
        for j, b in enumerate(q):
            r[i+j] += a*b
    return trim(r)


def divide(p, q):
    check(q != [0])
    r = p[:]
    s = [F(0)]*max(1, len(p)-len(q)+1)
    while len(r) >= len(q) and r != [0]:
        i = len(r)-len(q)
        c = F(r[-1])/q[-1]
        s[i] = c
        for j, b in enumerate(q):
            r[i+j] -= c*b
        trim(r)
    return trim(s), r


def pgcd(p, q):
    while q != [0]:
        p, q = q, divide(p, q)[1]
    return [F(c)/p[-1] for c in p]


def at(p, x):
    y = F(0)
    for c in reversed(p):
        y = y*x+c
    return y


def derivative(p):
    return [i*p[i] for i in range(1, len(p))] or [F(0)]


def sturm(p):
    check(p != [0], "zero polynomial")
    q, r = divide(p, pgcd(p, derivative(p)))
    check(r == [0])
    chain = [q]
    s = derivative(q)
    while s != [0]:
        r = divide(chain[-1], s)[1]
        chain.append(s)
        s = [-x for x in r]
    return chain


def variation(chain, x):
    signs = [sign(at(p, x)) for p in chain]
    z = [v for v in signs if v]
    return sum(a != b for a, b in zip(z, z[1:]))


def count(chain, a, b, flags="()"):
    check(a < b and flags in ("[]", "[)", "(]", "()"), "interval")
    v = variation(chain, a)-variation(chain, b)
    return v + (flags[0] == "[" and at(chain[0], a) == 0) - (
        flags[1] == ")" and at(chain[0], b) == 0)


def total(chain):
    p = chain[0]
    c = 1 + max((abs(v/p[-1]) for v in p[:-1]), default=F(0))
    return count(chain, -c, c)


def disjoint(brackets):
    check(all(p[1] < q[0] for p, q in zip(brackets, brackets[1:])), "overlap")


def isolation(chain, brackets, n):
    check(len(brackets) == n, "missing root")
    disjoint(brackets)
    for a, b in brackets:
        check(at(chain[0], a)*at(chain[0], b) != 0 and count(chain, a, b) == 1,
              "isolating interval")


def resultant(p, q):
    m, n = len(p)-1, len(q)-1
    check(m*n > 0)
    rows = []
    for r, t in ((p, n), (q, m)):
        for i in range(t):
            rows.append([F(0)]*i + r[::-1] + [F(0)]*(t-1-i))
    det = F(1)
    for j in range(m+n):
        k = next((i for i in range(j, m+n) if rows[i][j]), None)
        if k is None:
            return 0
        if k != j:
            rows[k], rows[j] = rows[j], rows[k]
            det = -det
        det *= rows[j][j]
        for i in range(j+1, m+n):
            t = rows[i][j]/rows[j][j]
            if t:
                for k in range(j, m+n):
                    rows[i][k] -= t*rows[j][k]
    return det


def root_order(query, result):
    """Count strictly larger distinct roots. Cauchy's bound is strict."""
    _, coeff, mode, xs = seq(query, 4)
    p = poly(coeff)
    chain = sturm(p)
    n = total(chain)
    budget(n > 0, "no real roots")
    bound = 1 + max(abs(t/p[-1]) for t in p[:-1])

    def above(x):
        return count(chain, x, bound) if x < bound else 0

    if mode == "max":
        check(xs == [])
        lo, hi = pair(result)
        check(not above(hi) and (above(lo) or not at(p, lo)), "largest root")
        return
    if mode == "equals":
        values = list(map(rat, seq(xs)))
        ok = len(values) == n and all(a < b for a, b in zip(values, values[1:]))
        ok = ok and all(at(p, x) == 0 for x in values)
    else:
        check(mode in ("any", "list", "largest"))
        x = rat(seq(xs, 1)[0])
        ok = at(p, x) == 0
        if mode == "list":
            pos = n-1-above(x)
            check(result == ["TRUE" if ok and i == pos else "FALSE" for i in range(n)])
            return
        ok = ok and (mode == "any" or not above(x))
    check(result == ("TRUE" if ok else "FALSE"), "root comparison")


def polynomial(query, result):
    op = query[0]
    p = poly(query[1])
    if op in ("sturm", "sturm_mult", "ivt", "monotone"):
        seq(query, 5 if op in ("sturm", "sturm_mult") else 4)
        a, b = pair(query[2:4])
        check(a < b)
        if op in ("sturm", "sturm_mult"):
            n = count(sturm(p), a, b, query[4])
            if op == "sturm_mult":
                # Each gcd retains one fewer copy of each repeated root.
                while len(p) > 1:
                    p = pgcd(p, derivative(p))
                    n += count(sturm(p), a, b, query[4])
            check(n == integer(result), "root count")
        elif op == "ivt":
            check(result == "EXISTS" and at(p, a)*at(p, b) < 0, "bracket")
        else:
            q = derivative(p)
            check(count(sturm(q), a, b) == 0, "derivative zero")
            check(result == ("increasing" if at(q, (a+b)/2) > 0 else "decreasing"))
    elif op == "resultant":
        seq(query, 3)
        check(resultant(p, poly(query[2])) == integer(result), "determinant")
    else:
        seq(query, 2)
        if op == "isolate":
            chain = sturm(p)
            isolation(chain, [pair(x) for x in seq(result)], total(chain))
        else:
            r = [F(1)]
            check(seq(result))
            for f in result:
                q = poly(f)
                check(len(q) > 1 and len(r)+len(q)-1 <= len(p))
                r = mul(r, q)
            check(r == p, "factor product")


def congruences(query, result):
    op = query[0]
    seq(query, 2 if op == "crt" else 4)
    r, m, ok = 0, 1, True
    for condition in seq(query[1]):
        s, n = map(integer, seq(condition, 2))
        check(n > 0, "modulus")
        g = gcd(m, n)
        if (s-r) % g:
            ok = False
        elif ok and n != g:
            step = ((s-r)//g * pow(m//g, -1, n//g)) % (n//g)
            r += m*step
            m *= n//g
    if op == "crt":
        check(result == ([r, m] if ok else "NONE"), "CRT")
    else:
        a, b = map(integer, query[2:])
        check(a <= b)
        check(integer(result) == ((b-r)//m - (a-1-r)//m if ok else 0), "count")


def truth(op, s):
    check(op in ("<", "<=", "=", "!=", ">=", ">"), "comparison")
    return {"<": s < 0, "<=": s <= 0, "=": s == 0,
            "!=": s != 0, ">=": s >= 0, ">": s > 0}[op]


def power(bounds, n):
    a, b = bounds
    if n == 0:
        return F(1), F(1)
    if n % 2:
        return a**n, b**n
    return (0 if a <= 0 <= b else min(a**n, b**n)), max(a**n, b**n)


def polynomial_signs(terms, box):
    n = len(box)
    bounds = F(0), F(0)
    for term in seq(terms):
        c, exps = seq(term, 2)
        v = rat(c), rat(c)
        for axis, k in zip(box, seq(exps, n)):
            check(integer(k) >= 0)
            budget(k <= 512)
            v = interval("*", v, power(axis, k))
        bounds = interval("+", bounds, v)
    a, b = map(sign, bounds)
    return range(a, b+1)


def check_cover(domain, boxes):
    n = len(domain)
    grid, cost = [], len(boxes)
    for j in range(n):
        ends = sorted({x for b in boxes+[domain] for x in b[j]})
        samples = ends + [(a+b)/2 for a, b in zip(ends, ends[1:])]
        cost *= len(samples)
        budget(cost <= 2000000)
        grid.append(samples)
    for z in product(*grid):
        check(any(all(l <= x <= h for x, (l, h) in zip(z, b)) for b in boxes),
              "uncovered cell")


def claim(query, evidence, result):
    _, mode, raw, terms, op = seq(query, 5)
    check(mode in ("all", "some") and result in ("TRUE", "FALSE"))
    domain = [pair(v) for v in seq(raw)]
    n = len(domain)
    check(n > 0)
    budget(n <= 12)
    target = result == "TRUE"
    how, data = seq(evidence, 2)
    witness = (mode == "some") == target
    if witness:
        check(how == "witness")
        boxes = [[(rat(x), rat(x)) for x in seq(data, n)]]
    else:
        check(how == "cover")
        boxes = [[pair(x) for x in seq(b, n)] for b in seq(data)]
    check(boxes, "empty proof")
    for box in boxes:
        check(all(contains(d, b) for d, b in zip(domain, box)), "outside domain")
        check(all(truth(op, s) == target for s in polynomial_signs(terms, box)),
              "predicate uncertain or false")
    if not witness:
        check_cover(domain, boxes)


COMPLEMENT = {"<": ">=", "<=": ">", "=": "!=", "!=": "=", ">=": "<", ">": "<="}


def given_key(query):
    """Validate every atom before using any reason. Sort only inside each sum."""
    tag, mode, raw, givens, terms, op = seq(query, 6)
    check(tag == "claim_given" and mode in ("all", "some"))
    n = len(seq(raw))
    check(n and seq(givens), "missing domain or givens")
    budget(n <= 12)
    for axis in raw:
        pair(axis)

    def atom_key(atom):
        poly_terms, cmp = seq(atom, 2)
        check(type(cmp) is str and cmp in COMPLEMENT, "comparison")
        for term in seq(poly_terms):
            coeff, exps = seq(term, 2)
            rat(coeff)
            for k in seq(exps, n):
                check(integer(k) >= 0, "negative exponent")
                budget(k <= 512)
        # Keep repetitions, zero terms and the original coefficient tokens.
        return sorted(poly_terms, key=lambda t: (t[1], str(t[0]))), cmp

    return mode, raw, [atom_key(g) for g in givens], atom_key([terms, op])


def claim_given(query, evidence, result):
    _, mode, raw, givens, terms, op = query
    check(result in ("TRUE", "FALSE"))
    domain = [pair(axis) for axis in raw]
    n = len(domain)
    # H is the same conjunction for either proof direction within a mode.
    H = givens + [[terms, op if mode == "some" else COMPLEMENT[op]]]
    how, data = seq(evidence, 2)
    if (mode == "some") == (result == "TRUE"):
        check(how == "witness", "witness required")
        point = [rat(x) for x in seq(data, n)]
        check(all(l <= x <= h for (l, h), x in zip(domain, point)), "outside domain")
        box = [(x, x) for x in point]
        for poly_terms, cmp in H:
            check(all(truth(cmp, s) for s in polynomial_signs(poly_terms, box)),
                  "witness fails condition")
        return

    check(how == "cover" and seq(data), "nonempty cover required")
    boxes, work = [], 0
    for entry in data:
        raw_box, reason = seq(entry, 2)
        box = [pair(axis) for axis in seq(raw_box, n)]
        check(all(contains(d, b) for d, b in zip(domain, box)), "outside domain")
        name, i = seq(reason, 2)
        check(type(name) is str, "reason name")
        if name != "impossible":
            raise Pending("unsupported cover reason")
        check(1 <= integer(i) <= len(H), "reason index")
        poly_terms, cmp = H[i-1]
        work += n*(1+len(poly_terms))
        budget(work <= 2000000)
        check(not any(truth(cmp, s) for s in polynomial_signs(poly_terms, box)),
              "condition not excluded throughout box")
        boxes.append(box)
    check_cover(domain, boxes)


def chart(polys, l, h, raw):
    """Signs of a list of polynomials at ordered cuts and across intervening gaps."""
    cuts = [pair(c) if type(c) is list else (rat(c), rat(c)) for c in seq(raw)]
    check(l < h and cuts and cuts[0] == (l, l) and cuts[-1] == (h, h), "coverage")
    disjoint(cuts)
    chains = [sturm(p) if len(p) > 1 else None for p in polys]
    combined = None
    atoms = []
    for i, (a, b) in enumerate(cuts):
        check((a == b) == (type(raw[i]) is not list), "cut representation")
        if i:
            prev = cuts[i-1][1]
            check(all(not s or count(s, prev, a) == 0 for s in chains), "missing breakpoint")
            atoms.append([sign(at(p, (prev+a)/2)) for p in polys])
        if a == b:
            atoms.append([sign(at(p, a)) for p in polys])
            continue
        if combined is None:
            prod = [F(1)]
            for p in polys:
                if len(p) > 1:
                    prod = mul(prod, p)
            budget(len(prod) <= 129)
            combined = sturm(prod)
        isolation(combined, [(a, b)], 1)
        atoms.append([0 if s and count(s, a, b) else sign(at(p, a))
                      for p, s in zip(polys, chains)])
    return atoms


def ftc(query, result):
    """For a fixed lower limit the derivative is f(u(x)) times u'(x)."""
    _, low, upper, point, body = seq(query, 5)
    rat(low)
    p, x = list(map(rat, seq(upper))), rat(point)
    u, scale = at(p, x), at(derivative(p), x)
    op, *args = seq(body)
    check(op in ("poly", "abs", "cut", "exp"))
    if op == "cut":
        cut, left, right = seq(args, 3)
        budget(u != rat(cut), "possible discontinuity")
        a, b = [list(map(rat, seq(cs))) for cs in (left, right)]
        y = at(a if u < rat(cut) else b, u)
    else:
        y = at(list(map(rat, seq(seq(args, 1)[0]))), u)
        if op == "abs":
            y = abs(y)
    bounds = series("exp", y, 64) if op == "exp" else (y, y)
    check(contains(pair(result), interval("*", bounds, (scale, scale))), "integral derivative")


def jet(query, result):
    """Degree-two Taylor coefficients, only in an open smooth neighbourhood."""
    def read(e):
        if type(e) is not list:
            return [rat(e)]
        if e == ["x"]:
            return [point, F(1)]
        op, *args = seq(e)
        if op == "if":
            rel, u, v, yes, no = seq(args, 5)
            s = sign(read(u)[0]-read(v)[0])
            check(s, "branch boundary")
            return read(yes if truth(rel, s) else no)
        a = read(args[0])
        if op in ("abs", "sgn", "floor", "frac"):
            seq(args, 1)
            if op in ("abs", "sgn"):
                check(a[0], "possible corner")
                s = F(sign(a[0]))
                return [s] if op == "sgn" else mul([s], a)
            check(a[0].denominator != 1, "step boundary")
            n = F(a[0]//1)
            return [n] if op == "floor" else add(a, [n], -1)
        seq(args, 2)
        if op == "^":
            budget(1 <= integer(args[1]) <= 16)
            p = a
            for _ in range(args[1]-1):
                p = mul(p, a)[:3]
            return p
        b = read(args[1])
        if op in ("+", "-"):
            return add(a, b, 1 if op == "+" else -1)
        check(op in ("*", "/"))
        if op == "/":
            d, f, g = (b + [F(0)]*2)[:3]
            check(d, "pole")
            b = [1/d, -f/d**2, f*f/d**3-g/d**2]
        return mul(a, b)[:3]

    _, terms = seq(query, 2)
    value = F(0)
    for t in seq(terms):
        if type(t) is not list:
            value += rat(t)
            continue
        n, x, body = seq(t, 3)
        check(integer(n) in (1, 2))
        point = rat(x)
        value += n*(read(body) + [F(0)]*2)[n]
    check(contains(pair(result), (value, value)), "derivative")


def means(query, result):
    """AM–GM, with a diagonal witness strictly inside every coordinate box."""
    _, mode, op, c, box = seq(query, 5)
    n, c = len(seq(box)), rat(c)
    check(2 <= n <= 8 and c > 0)
    if mode == "min":  # xy=c, minimize x+y
        check(n == 2 and op == "=")
        z = F(isqrt(c.numerator*c.denominator), c.denominator)
        budget(z*z == c, "irrational witness")
        value = 2*z
    else:  # sum bounded by c, maximize the product
        check(mode in ("max", "sup") and op in ("=", "<=", "<"))
        check(op != "<" or mode == "sup")
        z = c/n
        value = z**n
    for axis in box:
        lo, hi = seq(axis, 2)
        budget(0 <= rat(lo) < z and (hi == "inf" or z < rat(hi)), "clipped diagonal")
    # For a strict sum bound approach the diagonal from below.
    check(contains(pair(result), (value, value)), "AM-GM")


def abs_ext(query, result):
    """Affine between knots. Beyond both extreme knots the slopes are ±growth."""
    _, mode, box, c, terms = seq(query, 5)
    check(mode in ("min", "max") and 1 <= len(seq(terms)) <= 32)
    ts = [tuple(map(rat, seq(t, 3))) for t in terms]
    check(all(a for _, a, _ in ts))
    points = {-b/a for _, a, b in ts}
    if box == []:
        growth = sum(w*abs(a) for w, a, _ in ts)
        budget(growth >= 0 if mode == "min" else growth <= 0, "unbounded")
    else:
        lo, hi = pair(box)
        points = {lo, hi} | {x for x in points if lo <= x <= hi}
    best = min if mode == "min" else max
    value = rat(c) + best(sum(w*abs(a*x+b) for w, a, b in ts) for x in points)
    check(contains(pair(result), (value, value)), "absolute extremum")


def harmonic(query, result):
    """a sin(t)+b sin(2t). Choose signs of sin and cos independently."""
    _, mode, a, b = seq(query, 4)
    a, b = abs(rat(a)), abs(rat(b))
    check(a and b and mode in ("max", "min"))
    # Maximize (1-x²)(a+2bx)² on [0,1], x=|cos(t)|. The derivative
    # has the sign of 2b-ax-4bx², strictly decreasing with one zero.
    l, h = F(0), F(1)
    for _ in range(96):
        m = (l+h)/2
        if 2*b-a*m-4*b*m*m > 0:
            l = m
        else:
            h = m
    lo, hi = pair(result)
    if mode == "min":
        lo, hi = -hi, -lo
    check(hi >= 0 and max(lo, 0)**2 <= (1-h*h)*(a+2*b*l)**2
          and (1-l*l)*(a+2*b*h)**2 <= hi**2, "harmonic extremum")


def peak(query, result):
    """A unit upper bound and an attained peak, with angles in units of pi."""
    _, name, outer, a, b, flags = seq(query, 6)
    check(name in ("sin", "cos") and outer in ("plain", "abs", "square"))
    check(flags in ("()", "(]", "[)", "[]"))
    lo, hi = pair([a, b])
    offset = F(1, 2) if name == "sin" else F(0)
    period = 2 if outer == "plain" else 1
    first = offset - period*((offset-lo)//period)
    if first == lo and flags[0] == "(":
        first += period
    budget(first < hi or first == hi and flags[1] == "]", "no unit peak")
    check(contains(pair(result), (1, 1)), "trig maximum")


def disk(query, result):
    """Cauchy–Schwarz, tight at ±(a,b)/norm and approached radially for <."""
    _, mode, op, a, b = seq(query, 5)
    check(mode in ("max", "min", "sup", "inf") and op in ("=", "<=", "<"))
    check(op != "<" or mode in ("sup", "inf"), "open disk")
    square = rat(a)**2 + rat(b)**2
    lo, hi = pair(result)
    if mode in ("min", "inf"):
        lo, hi = -hi, -lo
    check(hi >= 0 and max(0, lo)**2 <= square <= hi**2, "disk support")


def linear(query, result):
    """Overdetermined systems are allowed. Require a pivot in every column."""
    _, objective, rows = seq(query, 3)
    n = len(seq(objective))-1
    budget(1 <= n <= 8 and n <= len(seq(rows)) <= 32)
    a = [list(map(rat, seq(row, n+1))) for row in rows]
    for k in range(n):
        j = next((i for i in range(k, len(a)) if a[i][k+1]), None)
        check(j is not None, "missing pivot")
        a[k], a[j] = a[j], a[k]
        a[k] = [v/a[k][k+1] for v in a[k]]
        for i, row in enumerate(a):
            if i != k and row[k+1]:
                a[i] = [v-row[k+1]*u for v, u in zip(row, a[k])]
    check(all(not any(row) for row in a[n:]), "inconsistent equation")
    # Row i is now x_i plus its constant entry, equal to zero.
    value = rat(objective[0])-sum(rat(c)*a[i][0] for i, c in enumerate(objective[1:]))
    check(contains(pair(result), (value, value)), "linear result")


def polyint(query, result):
    """Integral of sum c_j x^j by its rational primitive, including reversed limits."""
    _, offset, blocks = seq(query, 3)
    budget(1 <= len(seq(blocks)) <= 8)
    value = rat(offset)
    for block in blocks:
        lo, hi, cs = seq(block, 3)
        budget(1 <= len(seq(cs)) <= 65)
        primitive = [F(0)] + [rat(c)/i for i, c in enumerate(cs, 1)]
        value += at(primitive, rat(hi)) - at(primitive, rat(lo))
    check(contains(pair(result), (value, value)), "polynomial integral")


def geometric(query, result):
    """Moments M_j = sum(k^j r^k, k>=m), by shifting k in the tail."""
    from math import comb
    _, blocks = seq(query, 2)
    budget(1 <= len(seq(blocks)) <= 16)
    value = F(0)
    for m, scale, terms in blocks:
        budget(0 <= integer(m) <= 1024 and 1 <= len(seq(terms)) <= 64)
        groups = {}
        for base, degree, coefficient in terms:
            r = rat(base)
            check(r != 0)
            budget(0 <= integer(degree) <= 16)
            p = groups.setdefault(r, {})
            p[degree] = p.get(degree, 0) + rat(coefficient)
        for r, p in groups.items():
            if not any(p.values()):
                continue
            check(abs(r) < 1, "missing absolute convergence")
            moments = []
            for j in range(max(p)+1):
                shift = sum(comb(j, i)*v for i, v in enumerate(moments))
                moments.append((r**m * m**j + r*shift)/(1-r))
                value += rat(scale)*p.get(j, 0)*moments[-1]
    check(contains(pair(result), (value, value)), "geometric total")


def extremum(query, evidence, result):
    """Sturm signs on every point, gap and ray. Never trust a list of optimisers."""
    _, mode, numerator, denominator, guards = seq(query, 5)
    check(mode in ("min", "max", "inf", "sup", "value"))
    guess, cuts = seq(evidence, 2)
    v = rat(guess)
    check(contains(pair(result), (v, v)))
    ops, polys = [], []
    for op, cs in [[0, numerator], [0, denominator], *seq(guards)]:
        ops.append(op)
        polys.append(trim(list(map(rat, seq(cs)))))
        check(polys[-1])
    polys[0] = add(polys[0], polys[1], -v)
    budget(sum(map(len, polys)) <= 128 and len(seq(cuts)) <= 256)
    # Outside these artificial endpoints every sign is constant (Cauchy).
    l, h = rat(cuts[0]), rat(cuts[-1])
    for p in polys:
        check(min(-l, h) > 1 + max((abs(c/p[-1]) for c in p[:-1]), default=0))
    atoms = chart(polys, l, h, cuts)
    tight = False
    for i, (delta, den, *gs) in enumerate(atoms):
        if not all(truth(op, s) for op, s in zip(ops[2:], gs)):
            continue
        check(den, "undefined objective")
        check(truth({"max": "<=", "sup": "<=", "min": ">=", "inf": ">=",
                     "value": "="}[mode], delta*den), "counterexample")
        tight |= delta == 0
        if mode in ("inf", "sup"):
            if i % 2:  # approach an excluded endpoint only from a feasible gap
                tight |= any(not atoms[j][0] and bool(atoms[j][1]) for j in (i-1, i+1))
            if i in (0, len(atoms)-1):
                tight |= len(polys[0]) < len(polys[1])
    check(tight, "missing attainment or limit")


def trig(name, k, l, h, raw):
    check(integer(k) > 0)
    # z = k*x/pi for real x. Iterating integer phases includes all full periods.
    lo, hi = (k*l)//1-1, (k*h)//1+1
    budget(hi-lo <= 10000)
    offset = F(1, 2) if name == "cos" else F(0)
    cuts = {l, h}
    for j in range(lo, hi+1):
        for z in ((j+offset)/k, F(2*j, k)):
            if l <= z <= h:
                cuts.add(z)
    cuts = sorted(cuts)
    check([rat(x) for x in seq(raw)] == cuts, "translated zeros or seams")
    signs = []
    for i, x in enumerate(cuts):
        samples = [(cuts[i-1]+x)/2, x] if i else [x]
        for y in samples:
            z = (k*y+offset) % 2
            signs.append(0 if z in (0, 1) else (1 if z < 1 else -1))
    return signs


def sets(query, evidence, result):
    _, pred, a, b, flags, op = seq(query, 6)
    l, h = pair([a, b])
    check(l < h and flags in ("[]", "[)", "(]", "()"))
    truth(op, 0)
    raw, reported = seq(evidence, 2)
    name = seq(pred)[0]
    if name == "ratio":
        _, p, q = seq(pred, 3)
        p, q = poly(p), poly(q)
        check(q != [0], "identically undefined")
        signs = [a*b if b else None for a, b in chart([p, q], l, h, raw)]
    elif name in ("cos", "sin"):
        _, k = seq(pred, 2)
        signs = trig(name, k, l, h, raw)
    else:
        raise Pending("unsupported predicate")
    labels = {None: "X", 0: "0", -1: "-", 1: "+"}
    check(reported == [labels[s] for s in signs], "sign chart")
    answer = [i for i, s in enumerate(signs) if s is not None and truth(op, s)
              and (i != 0 or flags[0] == "[")
              and (i != len(signs)-1 or flags[1] == "]")]
    check(result == answer, "set membership")


def parameters(query, evidence, result):
    _, A, B, C, l, h = seq(query, 6)
    a, b, c = map(poly, (A, B, C))
    disc = add(mul(b, b), mul(a, c), -4)
    raw, = seq(evidence, 1)
    values = []
    for x, y, z, d in chart([a, b, c, disc], rat(l), rat(h), raw):
        if x:
            values.append(d+1)
        elif y:
            values.append(1)
        else:
            values.append(0 if z else "ALL")
    check(result == values, "parameter counts")


def trace(p):
    budget(len(p) >= 3 and len(p) % 2 == 1 and p[-1] == 1 and p == p[::-1],
           "requires monic even degree reciprocal")
    d = (len(p)-1)//2
    t = [p[d]]
    prev, cur = [F(2)], [F(0), F(1)]
    for j in range(1, d+1):
        t = add(t, cur, p[d+j])
        prev, cur = cur, add([F(0)]+cur, prev, -1)
    chain = sturm(t)
    budget(total(chain) == d and at(t, 2)*at(t, -2) != 0, "trace roots outside K1 class")
    return chain, d-count(chain, F(-2), F(2))


def mahler(query, evidence, result):
    op, raw = seq(query, 2)
    p = poly(raw)
    if op == "noCyclotomic":
        check(evidence == [] and result == "TRUE" and len(p) > 1)
        v = [F(1)]
        for m in range(1, 2*(len(p)-1)**2+1):
            v = divide([F(0)]+v, p)[1]
            check(len(pgcd(p, add(v, [F(-1)]))) == 1, "cyclotomic divisor at order dividing "+str(m))
        return
    chain, n = trace(p)
    if op == "outside":
        check(evidence == [] and integer(result) == n, "outside count")
        return
    brackets = []
    lower, upper = F(1), F(1)
    for entry in seq(evidence, n):
        s, L, H = seq(entry, 3)
        l, h = rat(L), rat(H)
        check(integer(s) in (-1, 1) and 1 < l < h, "modulus bracket")
        brackets.append(tuple(sorted((s*(l+1/l), s*(h+1/h)))))
        lower *= l
        upper *= h
    isolation(chain, sorted(brackets), n)
    check(contains(pair(result), (lower, upper)), "measure bounds")


def finite(query, result):
    """Recompute a closed finite term. No engine-supplied cases or counts."""
    from itertools import combinations, permutations
    from math import comb, perm

    class Undefined(Exception):
        pass

    _, expression = seq(query, 2)
    remaining = 2000000
    cases = 100000

    def charge(n=1):
        nonlocal remaining
        remaining -= n
        budget(remaining >= 0, "finite work limit")

    def number(x):
        check(type(x) in (int, F), "expected number")
        budget(max(x.numerator.bit_length(), x.denominator.bit_length()) <= 4096)
        return x

    def whole(x):
        check(number(x).denominator == 1, "expected integer")
        return int(x)

    def boolean(x):
        check(type(x) is bool, "expected truth value")
        return x

    def items(x):
        check(type(x) is tuple, "expected sequence")
        return x

    def arrange(op, args):
        source = items(args[0])
        n = len(source)
        k = whole(args[1]) if len(args) == 2 else n
        budget(0 <= k <= 256 and n <= 100000)
        check(len(args) == 2 or op == "permutations")
        if op == "tuples":
            size, rows = n**k, product(source, repeat=k)
        elif op == "subsets":
            size, rows = comb(n, k), combinations(source, k)
        else:
            size, rows = perm(n, k), permutations(source, k)
        budget(size <= 100000)
        charge(size*(k+1))
        return tuple(rows)

    def fold(args, env):
        kind, domains, condition, body = seq(args, 4)
        check(0 < len(seq(domains)) <= 8 and type(kind) is str)
        search = kind.startswith("find_")
        values, defined, gap = [], False, False

        def visit(i, local):
            nonlocal cases, defined, gap
            if i < len(domains):
                for x in items(read(domains[i], local)):
                    cases -= 1
                    budget(cases >= 0, "finite case limit")
                    visit(i+1, local + (x,))
                return
            try:
                keep = boolean(read(condition, local))
            except Undefined:
                if not search:
                    raise
                return
            defined = True
            if keep:
                try:
                    values.append(read(body, local))
                except Undefined:
                    if kind != "any":
                        raise
                    gap = True

        visit(0, env)
        budget(not search or defined, "condition nowhere defined")
        if kind == "count":
            # Boolean bodies count true cases. Every non-Boolean item counts, including zero.
            return sum(x is not False for x in values)
        if kind == "find_count":
            return len(values)
        if kind in ("all", "any", "find_forall", "find_exists"):
            truths = list(map(boolean, values))
            if gap and not any(truths):
                raise Undefined()  # Only a defined true witness settles a partial any.
            return all(truths) if kind in ("all", "find_forall") else any(truths)
        if kind == "find_solutions":
            return tuple(map(number, values))
        if kind in ("sum", "prod"):
            total = 0 if kind == "sum" else 1
            for v in map(number, values):
                total = number(total+v if kind == "sum" else total*v)
            return total
        check(kind in ("max", "min", "find_max", "find_min", "find_value"))
        if not values:
            raise Undefined()
        low, high = min(map(number, values)), max(map(number, values))
        if kind == "find_value":
            check(low == high, "nonunique value")
        return high if kind.endswith("max") else low

    def read(t, env):
        charge()
        if type(t) is not list:
            return number(rat(t))
        check(t and type(t[0]) is str)
        op, args = t[0], t[1:]
        if op == "fold":
            return fold(args, env)
        if op == "var":
            i, = seq(args, 1)
            check(0 <= integer(i) < len(env), "unknown slot")
            return env[i]
        if op == "logcmp":
            relation, arg, base, cut = seq(args, 4)
            x = number(read(arg, env))
            if x <= 0:
                raise Undefined()
            budget(abs(integer(cut)) <= 8)
            b = rat(base)
            check(b > 0 and b != 1)
            return truth(relation, sign(b-1)*sign(x-b**cut))
        if op == "rootcmp":
            relation, a, b = seq(args, 3)
            x, y = number(read(a, env)), number(read(b, env))
            if x < 0:
                raise Undefined()
            return truth(relation, 1 if y < 0 else sign(x-y*y))
        if op == "cmp":
            ops, terms = seq(args, 2)
            check(seq(ops) and len(seq(terms)) == len(ops)+1)
            xs = [number(read(x, env)) for x in terms]
            return all([truth(o, sign(a-b)) for o, a, b in zip(ops, xs, xs[1:])])
        xs = [read(x, env) for x in args]  # strict, including both Boolean operands
        if op in ("true", "false"):
            check(not xs)
            return op == "true"
        if op == "list":
            return tuple(map(number, xs))
        if op in ("and", "or", "not"):
            vs = list(map(boolean, seq(xs, 1 if op == "not" else 2)))
            return not vs[0] if op == "not" else (all(vs) if op == "and" else any(vs))
        if op in ("permutations", "tuples", "subsets"):
            check(len(xs) in (1, 2))
            return arrange(op, xs)
        if op in ("len", "index", "pos", "adjacent", "together"):
            check(len(xs) == {"len": 1, "index": 2, "pos": 2, "adjacent": 3, "together": 2}[op])
            row = items(xs[0])
            if op == "len":
                return len(row)
            if op == "index":
                j = whole(xs[1])
                check(0 <= j < len(row), "index out of range")
                return row[j]
            group = items(xs[1]) if op == "together" else xs[1:]
            charge(len(row)*(1+len(group)))
            budget(group and len(set(row)) == len(row) and len(set(group)) == len(group))
            places = sorted(row.index(number(x)) for x in group)
            return places[0] if op == "pos" else places[-1]-places[0] == len(places)-1
        if op in ("divisors", "neg", "abs", "floorsqrt", "ceilsqrt"):
            x, = seq(xs, 1)
            if op in ("neg", "abs"):
                return -number(x) if op == "neg" else abs(number(x))
            n = whole(x)
            if op == "divisors":
                n = abs(n)
                budget(n > 0)
                charge(isqrt(n))
                return tuple(sorted({v for j in range(1, isqrt(n)+1) if n % j == 0 for v in (j, n//j)}))
            if n < 0:
                raise Undefined()
            k = isqrt(n)
            return k + int(op == "ceilsqrt" and k*k != n)
        a, b = map(number, seq(xs, 2))
        if op == "range":
            lo, hi = whole(a), whole(b)
            size = max(0, hi-lo+1)
            budget(size <= 100000)
            charge(size)
            return tuple(range(lo, hi+1))
        if op == "C":
            n, k = whole(a), whole(b)
            budget(0 <= n <= 4096)
            charge(n)
            return comb(n, k) if 0 <= k <= n else 0
        if op == "mod":
            check(whole(b) > 0)
            return whole(a) % whole(b)
        if op == "^":
            n = whole(b)
            budget(1 <= n <= 256)
            return number(a**n)
        if op == "/":
            if b == 0:
                raise Undefined()
            return number(F(a, b))
        check(op in ("+", "-", "*"))
        return number(a+b if op == "+" else a-b if op == "-" else a*b)

    try:
        value = read(expression, ())
    except Undefined:
        raise Pending("undefined finite term")
    if type(value) is bool:
        check(result == ("TRUE" if value else "FALSE"))
    elif type(value) is tuple:
        check(tuple(map(number, value)) == tuple(map(rat, seq(result))), "finite list")
    else:
        check(number(value) == rat(result), "finite result")


def unique(pairs):
    obj = {}
    for k, v in pairs:
        check(k not in obj, "duplicate key")
        obj[k] = v
    return obj


def noninteger(_):
    raise Bad("JSON number must be integral")


def decode(line):
    data = json.loads(line, object_pairs_hook=unique, parse_float=noninteger,
                      parse_constant=noninteger)

    def validate(x, depth):
        budget(depth < 100)
        if type(x) in (list, dict):
            for y in (x if type(x) is list else x.values()):
                validate(y, depth+1)
        else:
            check(type(x) in (int, str), "forbidden JSON type")

    validate(data, 0)
    return data


def replay(approved, proof):
    query = seq(decode(approved))
    lines = proof.split("\n")
    if lines[-1] == "":
        lines.pop()
    check(lines, "empty proof")
    budget(len(lines) <= 1000)
    steps = []
    for i, line in enumerate(lines, 1):
        row = decode(line)
        check(type(row) is dict and set(row) == {"rule", "inputs", "result"}, "step schema")
        check(type(row["rule"]) is str, "rule name")
        steps.append((row["rule"], seq(row["inputs"]), row["result"]))
    op, args, result = steps.pop()
    requested, evidence = seq(args, 2)
    if op == "claim_given":
        check(not steps, "unexpected prefix")
        check(given_key(query) == given_key(requested), "approved query mismatch")
        claim_given(query, evidence, result)
        return
    check(requested == query and op == query[0], "approved query mismatch")
    if op in ("floor", "exact", "bound"):
        values(steps, query, evidence, result)
        return
    check(not steps, "unexpected prefix")
    if op == "vector":
        _, items = seq(query, 2)
        n = len(seq(items))
        budget(2 <= n <= 8)
        for sub, subproof, value in zip(items, seq(evidence, n), seq(result, n)):
            check(seq(sub)[0] in ("sturm", "sturm_mult", "geometric", "jet", "polyint", "cube", "exact", "bound", "floor"))
            check(type(subproof) is str)
            replay(json.dumps(sub), subproof)
            check(decode(subproof.split("\n")[-1])["result"] == value, "vector component")
    elif op == "claim":
        claim(query, evidence, result)
    elif op == "cube":
        check(evidence == [])
        _, mode, arg = seq(query, 3)
        x = rat(arg)
        check(mode == "value" or (mode == "deriv" and x != 0))
        target = x if mode == "value" else F(1)/(27*x*x)
        lo, hi = pair(result)
        check(lo**3 <= target <= hi**3, "real cube root or derivative")
    elif op == "root_order":
        check(evidence == [])
        root_order(query, result)
    elif op == "ftc":
        check(evidence == [])
        ftc(query, result)
    elif op == "jet":
        check(evidence == [])
        jet(query, result)
    elif op == "means":
        check(evidence == [])
        means(query, result)
    elif op == "abs_ext":
        check(evidence == [])
        abs_ext(query, result)
    elif op == "unbounded_range":
        check(evidence == [])
        _, fn, mode, slope = seq(query, 4)
        k = rat(slope)
        check(k != 0)
        if (fn, mode) == ("atan", "sup"):  # nonconstant affine argument spans R
            bounds = interval("*", series("pi", F(0), 64), (F(1, 2), F(1, 2)))
        elif (fn, mode) == ("exp", "inf"):
            bounds = (0, 0)  # positive, tending to zero at minus infinity
        else:
            check((fn, mode) == ("xexp", "max") and k < 0)
            # On [0, infinity) the derivative has sign 1+kx, peaking at -1/k.
            bounds = interval("*", series("exp", F(-1), 64), (-1/k, -1/k))
        check(contains(pair(result), bounds), "unbounded range")
    elif op == "harmonic":
        check(evidence == [])
        harmonic(query, result)
    elif op == "peak":
        check(evidence == [])
        peak(query, result)
    elif op == "disk":
        check(evidence == [])
        disk(query, result)
    elif op == "linear":
        check(evidence == [])
        linear(query, result)
    elif op == "polyint":
        check(evidence == [])
        polyint(query, result)
    elif op == "geometric":
        check(evidence == [])
        geometric(query, result)
    elif op == "integer":
        _, sub = seq(query, 2)
        integer(result)
        if seq(sub)[0] == "finite":
            check(evidence == [])
            finite(sub, result)
        else:
            check(sub[0] == "extremum")
            extremum(sub, evidence, [result, result])
    elif op == "split_ext":
        _, mode, parts = seq(query, 3)
        winner, charts = seq(evidence, 2)
        check(mode in ("max", "min") and integer(winner) in (0, 1))
        optima = []
        for i, (part, chart) in enumerate(zip(seq(parts, 2), seq(charts, 2))):
            check(seq(part)[0:2] == ["extremum", mode])
            hint = seq(chart, 2)[0]
            # The winning branch must attain. A limiting tie elsewhere suffices.
            kind = mode if i == winner else {"max": "sup", "min": "inf"}[mode]
            extremum(["extremum", kind, *part[2:]], chart, [hint, hint])
            optima.append(rat(hint))
        v = optima[winner]
        check(v == (max if mode == "max" else min)(optima) and contains(pair(result), (v, v)))
    elif op == "contact":
        _, height, sub = seq(query, 3)
        check(seq(sub)[0] == "extremum" and sub[1] in ("min", "max"))
        extremum(sub, evidence, [0, 0])
        check(contains(pair(result), (rat(height), rat(height))), "contact height")
    elif op == "compare_ext":
        _, base, kind, ops = seq(query, 4)
        check(seq(base)[0] == "extremum" and base[1] in ("min", "max"))
        guess = seq(evidence, 2)[0]
        extremum(base, evidence, [guess, guess])
        check(kind in ("single", "list") and 1 <= len(seq(ops)) <= 16)
        items = seq([result] if kind == "single" else result, len(ops))
        for item, value in zip(ops, items):
            relation, c = seq(item, 2)
            if relation == "literal":
                check(rat(c) == rat(value))
            else:
                ok = truth(relation, sign(rat(guess)-rat(c)))
                check(value == ("TRUE" if ok else "FALSE"), "extremum comparison")
    elif op == "extremum":
        extremum(query, evidence, result)
    elif op == "finite":
        check(evidence == [], "finite replay takes no proposed cases")
        finite(query, result)
    elif op == "set":
        sets(query, evidence, result)
    elif op == "parameters":
        parameters(query, evidence, result)
    elif op in ("outside", "mahler", "noCyclotomic"):
        mahler(query, evidence, result)
    elif op in ("sturm", "sturm_mult", "isolate", "ivt", "monotone", "resultant", "factor"):
        check(evidence == [])
        polynomial(query, result)
    elif op in ("crt", "count"):
        check(evidence == [])
        congruences(query, result)
    else:
        raise Pending("unlisted judgement")


def verify(approved, proof):
    try:
        budget(len(approved)+len(proof) <= 1000000)
        replay(approved, proof)
        return "ACCEPT", "replayed"
    except Pending as exc:
        return "OPEN", str(exc)
    except (RecursionError, MemoryError):
        return "OPEN", "resource limit"
    except (Bad, ValueError, TypeError, IndexError, KeyError, ArithmeticError) as exc:
        return "REJECT", str(exc) or "malformed proof"


def main():
    if len(sys.argv) != 3:
        print("usage: python3 -I kernel.py approved.json proof.jsonl")
        return 2
    try:
        texts = []
        for path in sys.argv[1:]:
            with Path(path).open("rb") as stream:
                texts.append(stream.read(1000001).decode("utf-8"))
        verdict, reason = verify(*texts)
    except (OSError, UnicodeError) as exc:
        verdict, reason = "OPEN", str(exc)
    print(verdict, reason)
    return {"ACCEPT": 0, "REJECT": 1, "OPEN": 2}[verdict]


if __name__ == "__main__":
    sys.exit(main())
