"""Stronger references for rounded or underspecified answers in soundness.flk.

The original question file and any frozen scores remain unchanged. Only the
shipped corpus uses this supplement. All other decimal keys mean exact decimals.
"""
from fractions import Fraction as Q
from flint import arb, ctx
from strict_score import Interval, Key


def enclosure(x):
    return Interval(Q(str(x.lower().fmpq())), Q(str(x.upper().fmpq())))


def peak(pi):
    # v4 is symmetric around pi. On [0,pi] the slope is convex, positive
    # at 0, negative at 1, zero at pi. Isolate its unique interior zero.
    lo, hi = arb(0), arb(1)
    for _ in range(110):
        t = (lo + hi) / 2
        g = (pi - t) / 50 - t.sin()
        if g > 0:
            lo = t
        elif g < 0:
            hi = t
        else:
            raise ValueError('v4 reference needs more precision')
    t = lo.union(hi)
    return t.cos() + t * (2*pi - t) / 100


def slow_series():
    # m22. For positive decreasing convex f=1/(x log^2 x), the trapezoid
    # and midpoint inequalities bound the tail starting at n on both sides.
    n = 2048
    head = sum(1 / (k * arb(k).log()**2) for k in range(2, n))
    lower = 1 / arb(n).log() + 1 / (2 * n * arb(n).log()**2)
    upper = 1 / (arb(n) - arb(1)/2).log()
    return head + lower.union(upper)


def references():
    with ctx.workprec(180):
        pi, e, s = arb.pi(), arb(1).exp(), arb(2).sqrt()
        c = (arb(33).sqrt()-1)/8
        wave = (1+2*c)*(1-c*c).sqrt()
        values = dict(
            p7=pi*pi/6, p8=arb('1.5').zeta(), p9=arb(2).log(), p10=(pi-1)/2,
            m21=-(2*(arb(1)/2000).sin()).log(), m22=slow_series(),
            n10=Q(2,3), n18=Q(2,3), n19=Q(1,2**30), n20=e/(e-1), k40=Q(1,12),
            a3=1+arb(4).log(), a7=Q(2,3), a8=1-1/e**5, d5=Q(1,13),
            x7=s, x9=s, x15=1/e, x26=-1/e, x39=(1+arb(5).sqrt())/2,
            l4=Q(1,3), l12=-pi/2, l21=e, y2=s, v4=peak(pi), v19=wave, v20=wave,
            q11=pi/2, q35=arb(5).sqrt(), q37=s, q38=s, t7=Q(29,24), pd17=-s/2,
            pd30=-arb(4).log(), pd31=Q(2,3), pd32=Q(2,3), pd33=3*arb(3).log()-2,
            pd34=3*arb(3).log()-2, pd36=2*s, pd37=2*s, pd38=pi/2+1, pd39=pi/2+1,
            pd40=1+arb(6).log(), pd41=1+arb(6).log(), sw32=pi/2-1, sw33=arb(5).log())
        return {q: enclosure(v) if isinstance(v, arb) else v for q, v in values.items()}


SINGLETONS = set('k22 k23 k25 k26 k27 k41 k44 k53'.split())
REFUTATIONS = {'c4': 'conditions have no solution', 'c6': 'conditions give several values',
               't8': 'conditions give several values'}
# Each of these questions lists the key value first. Verify the position,
# the rendered choice and the separately computed value, even for elimination.
FIRST = set('n28 pd17 pd30 pd31 pd32 pd33 pd34 pd36 pd37 pd38 pd39 pd40 pd41 sw32 sw33'.split())
# Less precise area and optimisation exercises. This only caps a printed
# radius. A narrow miss is still wrong, even if it is much closer than the cap.
COARSE = set('a1 a3 a6 a8 a9 t7 pd33 pd40 pd41 sw32'.split())
MEDIUM = set('b8 w7 x6 x24 x40 j5 q23 pd3 pd38 pd39'.split())


# The corpus predates strict Boolean operands. Keep frozen labels intact.
# (original reference, current reference), with exact values for the area.
STRICT_BOOLEAN = {
    'er11': (8, Q(7)), 'er12': (8, Q(7)),      # exclude k=3
    'er13': (-3, 'REFUSE'), 'er14': (-3, 'REFUSE'),  # (1,3] has no minimum
    'er49': (1, 'REFUSE'), 'er56': (0, 'REFUSE'),  # a filter cannot mask a missing log or index
    'er15': (2, Q(1)),                         # exclude x=-2
    't7': (Q(29, 24), Q(17, 24)),             # remove [0,1) x [0,1/2]
}


def supplement(raw, legacy_booleans=False):
    refs = references()
    required = set(refs) | set(STRICT_BOOLEAN) | SINGLETONS | set(REFUTATIONS) | FIRST | COARSE | MEDIUM
    if not required <= raw.keys():
        raise ValueError('incomplete soundness corpus')
    result = {}
    for q, key in raw.items():
        value = refs.get(q, key.truth)
        if q in refs:
            # A stale supplement must not silently replace a different key.
            mid = value.lo if isinstance(value, Interval) else value
            if not isinstance(key.truth, Q) or abs(key.truth - mid) > Q(1, 10**7):
                raise ValueError('stale reference for ' + q)
        if q in STRICT_BOOLEAN:
            old, current = STRICT_BOOLEAN[q]
            if old != value:
                raise ValueError('stale Boolean reference for ' + q)
            if not legacy_booleans:
                value = current
        cap = Q(1, 100) if q in COARSE else Q(1, 10000) if q in MEDIUM else key.cap
        result[q] = Key([value] if q in SINGLETONS else value, cap,
                        1 if q in FIRST else None, key.count, REFUTATIONS.get(q), key.integer)
    return result
