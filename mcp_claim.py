"""Is a claimed answer proved right, proved wrong, or neither? Judged on a row of run.py, never more strongly than it.

PROVED WRONG needs a result at a proof level that certainly differs; whatever cannot be compared exactly is CANNOT PROVE.
"""
import re
from fractions import Fraction

from quod.k1status import marked

PROVED = ('EXACT', 'EXHAUSTIVE', 'BOUNDED')
CORRECT, WRONG, UNKNOWN = 'PROVED CORRECT', 'PROVED WRONG', 'CANNOT PROVE'
NUMBER = re.compile(r'-?\d{1,200}(\.\d{1,200})?(/\d{1,200})?\Z')
ENCLOSURE = re.compile(r'(-?\d+(?:\.\d+)?(?:e[+-]?\d{1,3})?) \(\+/- (\d+(?:\.\d+)?(?:e[+-]?\d{1,3})?)\)\Z')
TYPED_IN = 'ANSWER TYPED IN, NOT COMPUTED'
INTEGER_PROMISE = 'CONDITIONAL on the question promising an integer answer'


def number(text):
    """(value, half a unit of the last decimal written) or None."""
    text = text.strip()
    if not NUMBER.match(text):
        return None
    try:
        value = Fraction(text)
    except (ValueError, ZeroDivisionError):
        return None
    decimals = len(text.partition('.')[2]) if '/' not in text else 0
    return value, Fraction(1, 2 * 10 ** decimals) if decimals else Fraction(0)


def span(text):
    """(low, high) as exact fractions, sure to contain the value that program.fmt printed as 'm (+/- r)' with
    '%.12g (+/- %.1e)': the middle is rounded to 12 significant digits and the radius to two, either way, so the
    radius may be up to 5 % too small; both come from floats. None for anything that is not such an enclosure."""
    m = ENCLOSURE.match(str(text))
    if not m:
        return None
    middle, radius = Fraction(m.group(1)), Fraction(m.group(2))
    slack = abs(middle) / 10 ** 11 + radius / 10 + Fraction(1, 10 ** 300)  # half a unit of the 12th digit is |m|/(2 10^11)
    return middle - radius - slack, middle + radius + slack


def compare(value, claimed):
    """(verdict, reason) for a claimed value against the value as run.py prints it."""
    if isinstance(claimed, float) and len(re.sub(r'e.*|\D', '', repr(claimed)).strip('0')) >= 15:
        return UNKNOWN, 'a number this long loses digits in JSON; send it as a string'
    if isinstance(claimed, bool):
        claimed = 'true' if claimed else 'false'
    elif isinstance(claimed, float) and claimed.is_integer() and abs(claimed) < 2 ** 53:
        claimed = int(claimed)
    claimed = str(claimed).strip()
    if value in ('true', 'false') and claimed.lower() in ('true', 'false'):
        return (CORRECT if claimed.lower() == value else WRONG), 'Quod finds %s' % value
    if value.startswith('[') and claimed.startswith('[') and value.endswith(']') and claimed.endswith(']'):
        a, b = ([number(x) for x in t[1:-1].split(',')] for t in (value, claimed))
        if None not in a and None not in b and not any(half for _, half in b):
            return (CORRECT if [x for x, _ in a] == [x for x, _ in b] else WRONG), 'Quod finds %s' % value
    c, enclosed, v = number(claimed), ENCLOSURE.match(value), number(value)
    if c and v:
        if c[0] == v[0]:
            return CORRECT, 'Quod finds exactly %s' % value
        if abs(c[0] - v[0]) <= c[1]:
            return UNKNOWN, 'the claim looks like a rounding of %s; send the exact value' % value
        return WRONG, 'Quod finds %s' % value
    if c and enclosed:
        low, high = span(value)
        if c[0] + c[1] < low or c[0] - c[1] > high:
            return WRONG, 'the value lies in %s' % value
        return UNKNOWN, 'the claim agrees with %s, but an enclosure cannot prove equality' % value
    if claimed == value and not enclosed and '+/-' not in value:  # M03: an enclosure anywhere inside proves no equality
        return CORRECT, 'Quod finds %s' % value
    return UNKNOWN, 'cannot compare the claim exactly with %s' % value


def option_number(claimed, count):
    """The position (1 = first) named by 2, '2', '(2)' or 'B'; None if it names none."""
    text = str(claimed).strip().strip('()').strip().upper()
    if len(text) == 1 and 'A' <= text <= 'Z':
        k = ord(text) - ord('A') + 1
    else:
        k = int(text) if re.match(r'\d{1,3}\Z', text) else 0
    return k if 1 <= k <= count else None


def judge(r, claimed):
    """(verdict, reason) for one row of run.py."""
    status, level = r.get('status'), r.get('level')
    matched = status == 'ANSWERED'
    none = status == 'NO_OPTION' and r.get('confirmed') == 'independent'
    if not matched and not none:
        return UNKNOWN, str(r.get('detail') or status)
    # An enclosure can identify a unique integer without proving integrality.
    # In particular, a merged reading's printed value may look exact.
    condition = ' (' + INTEGER_PROMISE + ')' if r.get('basis') else ''
    if level not in PROVED:
        return UNKNOWN, 'Quod only tested its answer; that proves nothing either way' + condition
    if r.get('typed'):
        return UNKNOWN, TYPED_IN + ': the program states the answer instead of computing it' + condition
    if r.get('basis'):
        return UNKNOWN, INTEGER_PROMISE
    listed = r.get('verdicts') or r.get('options') or []  # `pick` rows carry verdicts, not options
    count = len(listed) or r.get('option_count') or 0  # M04: never guess the number of options
    if r.get('option') and not count:
        return UNKNOWN, 'the number of options is not known, so an option claim cannot be checked'
    if count:
        k = option_number(claimed, count)
        if k is None:
            return UNKNOWN, 'for multiple choice, claim an option number from 1 to %d or its letter' % count
        if none:
            verdict, why = WRONG, 'Quod\'s result matches no option (check the translation too)'
        else:
            verdict = CORRECT if k == r['option'] else WRONG
            why = 'Quod finds option %s' % r['option']
            if r.get('elimination') and k == r['option']:
                return UNKNOWN, ('every other option is proved wrong, but option %s itself is not proved; it is right only '
                                 'if exactly one option is right' % k)
    else:
        verdict, why = compare(str(r.get('value', r.get('answer'))), claimed)
    if verdict != UNKNOWN and r.get('confirmed') != 'independent' and not marked(r):
        why += ' (engine proof, not independently confirmed)'
    return verdict, why
