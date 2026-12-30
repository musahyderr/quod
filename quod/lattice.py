"""Signed affine lattice sums on finite integer intervals. No floating point."""
from math import gcd
from .finite_math import need, literal, degrees, evaluate, checked

def decode(t, k, lo, hi, agg, *, proposing=False):
    """Recognize only whole integer-affine numerators and a positive modulus."""
    op, threshold = '', 0
    if agg == 'count':
        need(t[0] == 'cmp' and len(t[1]) == 1)
        op = t[1][0]
        need(op in ('=', '!=', '<', '<=', '>', '>='))
        t, rhs = t[2]
        threshold = int(literal(rhs))
    if t[:2] == ('call', 'floor'):
        need(not op and len(t[2]) == 1 and t[2][0][:2] == ('bin', '/'))
        arg, m = t[2][0][2:]
        op = 'floor'
    else:
        need(t[:2] == ('call', 'mod') and len(t[2]) == 2)
        arg, m = t[2]
        op = op or 'mod'
    m = int(literal(m))
    need(m > 0)
    # For literal a*k+b, the syntax itself proves degree and totality.
    # No cancellation or folding across potentially undefined children.
    if (proposing and arg[:2] == ('bin','+') and arg[3][0] == 'num'
            and arg[2][:2] == ('bin','*') and arg[2][2][0] == 'num'
            and arg[2][3] == ('name', k)):
        slope, offset = literal(arg[2][2]), literal(arg[3])
        need(slope.denominator == offset.denominator == 1)
        a = slope.numerator
        b = checked(checked(a*lo) + offset.numerator)
        checked(checked(a*(lo+1)) + offset.numerator)
        return hi-lo+1, m, a, b, op, threshold
    u,v = degrees(arg, k, lo, hi)
    need(u <= 1 and v == 0)
    b = evaluate(arg, k, lo)
    a = evaluate(arg, k, lo+1)-b
    need(a.denominator == b.denominator == 1)
    return hi-lo+1, m, int(a), int(b), op, threshold


def floors(n, m, a, b):
    """Sum floor((a*j+b)/m), j=0..n-1, by Euclidean reciprocity."""
    # Skip divisions when already normalized. Reciprocity swaps the modulus,
    # so both slope and offset must be normalized again after a swap.
    total = 0
    while n:
        if a >= m or a < 0:
            q,a = divmod(a,m)
            total += q*n*(n-1)//2
        if b >= m or b < 0:
            r,b = divmod(b,m)
            total += r*n
        n,b = divmod(a*n+b,m)
        a,m = m,a
    return total


def below(n, m, a, b, cut):
    """Count residues below cut in one Euclidean descent, 0 < cut < m."""
    a, b = a % m, b % m
    total = 0
    while n and cut:
        if not a:
            return total + (n if b < cut else 0)
        # Group the progression [b, b+a*n) by multiples of m.
        # Add the initial band and trim the final band's overshoot.
        h, end = divmod(b + a*n, m)
        if b < cut:
            total += (cut-b+a-1)//a
        if end < cut:
            total -= (cut-end+a-1)//a
        # Each band j=1..h contributes cut//a plus a hit when
        # (b-j*m) mod a < cut mod a. Reverse j so the next slope is m.
        q, cut = divmod(cut, a)
        total += h*q
        n, m, a, b = h, a, m % a, end % a
    return total


def solve(args, *, replay=False):
    n,m,a,b,op,t = args
    if op == 'floor':
        return floors(n,m,a,b)
    # Each period visits offset + g*j exactly once, 0 <= j < period.
    # Shift and scale only the comparison. Keep original units for sums.
    if n < m:
        # Keep the same residue space when the full modulus is not covered.
        g, period, turns, tail, offset = 1, m, 0, n, 0
    else:
        g = gcd(a,m)
        period = m//g
        turns, tail = divmod(n,period)
        offset = b % g
    if op == 'mod':
        cycle = period*offset + g*period*(period-1)//2
        a,b = a%m,b%m
        return turns*cycle + tail*b + a*tail*(tail-1)//2 - m*floors(tail,m,a,b)

    if turns:
        a,b = (a%m)//g, (b%m)//g
    if op in ('=', '!='):
        j,rem = divmod(t-offset,g)
        count = 0
        if not rem and 0 <= j < period:
            # The two floor sums differ exactly on residue j.
            count = turns + floors(tail,period,a,b-j) - floors(tail,period,a,b-j-1)
        return count if op == '=' else n-count

    need(op in ('<','<=','>','>='))
    upper = t + int(op in ('<=','>'))
    cut = (upper-offset+g-1)//g
    if cut <= 0 or cut >= period:
        count = 0 if cut <= 0 else n
    elif replay:
        # Keep the original two-floor identity for the receipt checker.
        count = turns*cut + floors(tail,period,a,b) - floors(tail,period,a,b-cut)
    else:
        count = turns*cut + below(tail,period,a,b,cut)
    return count if op in ('<','<=') else n-count


def orbit(t, k, lo, hi):
    """A finite-state sequence of powers. Positive exponents exclude 0^0."""
    need(lo >= 1 and t[:2] == ('call','mod') and len(t[2]) == 2)
    power, modulus = t[2]
    need(power[:2] == ('bin','^') and power[3] == ('name', k))
    m, r = int(literal(modulus)), int(literal(power[2]))
    need(1 <= m <= 256)
    v = pow(r, lo, m)
    pos, sums = {}, [0]
    while v not in pos:
        pos[v] = len(pos)
        sums.append(sums[-1]+v)
        v = (r*v) % m
    start = pos[v]
    period = len(pos)-start
    length = hi-lo+1
    proof = ['orbit',start,period]
    if length <= start:
        return proof,sums[length]
    turns, left = divmod(length-start,period)
    return proof, sums[start+left]+turns*(sums[-1]-sums[start])
