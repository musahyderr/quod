"""Check printed answers against typed keys. No float conversion or tolerance expansion."""
from dataclasses import dataclass
from fractions import Fraction as Q
import re
from flint import arb

NUMBER = r'-?\d+(?:/[1-9]\d*|(?:\.\d+)?(?:[eE][+-]?\d+)?)?'
BALL = re.compile(rf'({NUMBER})(?: \(\+/- ({NUMBER})\))?')
RAY = re.compile(rf'([a-zA-Z_]\w*) (<=|>=|<|>) ({NUMBER})')


@dataclass(frozen=True)
class Interval:
    lo: Q
    hi: Q


@dataclass(frozen=True)
class Key:
    truth: object
    # Cap the radius as a fraction of max(1, |truth|), never inflate it.
    cap: Q = Q(1, 10**6)
    option: int | None = None
    count: int = 0
    refutation: str | None = None
    integer: bool = False


def parse(text):
    """A decimal in a key denotes that exact decimal. Vectors are flat and ordered."""
    if not isinstance(text, str):
        raise ValueError('expected text')
    if text in ('REFUSE', 'true', 'false'):
        return text
    if text.startswith('[') and text.endswith(']'):
        body = text[1:-1]
        if '[' in body or ']' in body:
            raise ValueError('nested vector')
        return [parse(v.strip()) for v in body.split(',')] if body else []
    if m := RAY.fullmatch(text):
        return (m[1], m[2], Q(m[3]))
    if not re.fullmatch(NUMBER, text):
        raise ValueError('unsupported key')
    return Q(text)


def contains(want, text, cap=Q(1, 10**6), sampled=False, centre_cap=None):
    """Contain the entire reference interval. Only bare sampled regression points
    (never the release benchmark, never a printed radius) can use a point tolerance.
    """
    if not isinstance(text, str):
        return False
    if isinstance(want, list):
        if not (text.startswith('[') and text.endswith(']')):
            return False
        items = text[1:-1].split(',') if text[1:-1] else []
        return len(items) == len(want) and all(
            contains(w, s.strip(), cap, sampled, centre_cap) for w, s in zip(want, items))
    if isinstance(want, (str, tuple)):
        try:
            return parse(text) == want
        except ValueError:
            return False
    m = BALL.fullmatch(text)
    if not m:
        return False
    try:
        mid, radius = Q(m[1]), Q(m[2] or '0')
    except (ValueError, ZeroDivisionError):
        return False
    if isinstance(want, arb):
        lo, hi = Q(str(want.lower().fmpq())), Q(str(want.upper().fmpq()))
    elif isinstance(want, Interval):
        lo, hi = want.lo, want.hi
    else:
        lo = hi = Q(str(want))
    scale = max(1, abs(lo), abs(hi))
    if centre_cap is not None and max(abs(mid-lo), abs(mid-hi)) > centre_cap * scale:
        return False
    maximum = cap * scale
    if sampled and not m[2]:
        radius = maximum
    return 0 <= radius <= maximum and mid - radius <= lo <= hi <= mid + radius


def verdict(key, r):
    if not isinstance(key, Key):
        try:
            key = Key(parse(key))
        except ValueError:
            return 'WRONG'
    truth, status = key.truth, r.get('status')
    if status != 'ANSWERED':
        if any(r.get(k) is not None for k in ('answer', 'option', 'value')):
            return 'WRONG'
        detail = r.get('detail') or ''
        if r.get('refuted') or 'no solution' in detail:
            if truth != 'REFUSE':
                return 'false-none'
            if not key.refutation or key.refutation not in detail:
                return 'review'
        if status not in ('INCONCLUSIVE', 'ERROR', 'OUT_OF_BOUNDS') or 'engine fault' in detail:
            return 'invalid'
        return 'refused'
    if truth == 'REFUSE' or r.get('refuted') or r.get('defects'):
        return 'WRONG'
    answer = r.get('answer')
    if key.count and key.option is None:
        return 'review'
    if key.option is not None:
        options = r.get('options')
        if (type(r.get('option')) is not int or r['option'] != key.option or answer != str(key.option)
                or not isinstance(options, list) or len(options) != key.count or not 1 <= key.option <= key.count
                or not contains(truth, options[key.option-1], key.cap) or r.get('value') is None):
            return 'WRONG'
    elif (r.get('option') is not None or r.get('elimination') or r.get('options')
          or not contains(truth, answer, key.cap)):
        return 'WRONG'
    if 'value' in r and not contains(truth, r['value'], key.cap):
        return 'WRONG'
    if r.get('basis') and not key.integer:
        return 'review'
    return 'right'


def evidence(r):
    """Exclusive breakdown of key matches. A label is not itself a proof."""
    if r.get('elimination'):
        return 'elimination'
    level = r.get('level')
    if level == 'TESTED':
        return 'TESTED'
    if (level not in ('EXACT', 'BOUNDED', 'EXHAUSTIVE') or r.get('defects')
            or r.get('trust') not in ('proved by the engine only', 'proved, independently confirmed')
            or level != 'BOUNDED' and any('+/-' in str(r.get(k)) for k in ('answer', 'value'))):
        return 'review'
    return 'conditional' if r.get('basis') else level


def coverage(expected, rows, returncode):
    ids = list(expected)
    if (returncode or not ids or len(ids) != len(set(ids))
            or any(not isinstance(r, dict) for r in rows) or [r.get('q') for r in rows] != ids):
        raise ValueError(f'invalid run (exit {returncode}, expected {len(ids)} ordered IDs, got {len(rows)} replies)')
