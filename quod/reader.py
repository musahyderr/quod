"""A reader's view of a result: the answer, whether it is proved, whether an independent program confirmed it, or what
happened instead. It rewords evidence the result already holds and adds none: "Proved" only for a proved claim (an
answer or a proved "no valid answer"), "Independently confirmed" only with that confirmation and never for a sampled
answer, and an enclosure is shown with only the decimal places its proved radius supports."""
import re
from decimal import Decimal, ROUND_HALF_EVEN

from .k1status import display_mark, marked

LETTERS = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ'
BARS = re.compile(r'(-?[\d.e+-]+) \(\+/- ([\d.e+-]+)\)')
MAX_PLACES = 12


def _cap(text):
    text = re.sub(r'^(FlkError|NoValue|Inexact|Inconclusive): ', '', text or '').strip()
    return text[:1].upper() + text[1:]


def rounded(answer):
    """(shown, places) for 'mid (+/- rad)': the most decimal places d <= 12 for which the whole proved interval lies
    within half a unit of the last shown digit; None if even a whole number cannot be guaranteed."""
    m = BARS.fullmatch(answer)
    if not m:
        return None
    mid, rad = Decimal(m.group(1)), Decimal(m.group(2))
    lo, hi = mid - rad, mid + rad
    for d in range(MAX_PLACES, -1, -1):
        unit = Decimal(1).scaleb(-d)
        shown = mid.quantize(unit, rounding=ROUND_HALF_EVEN)
        if shown - unit / 2 <= lo and hi <= shown + unit / 2:
            text = format(shown, 'f')
            if '.' in text:
                text = text.rstrip('0').rstrip('.')
            return ('0' if text in ('-0', '') else text), d
    return None


def _answer_lines(res):
    level, ans = res.get('level'), res.get('answer') or ''
    lettered = res.get('option') is not None and bool(res.get('options'))
    head = 'Option %s' % LETTERS[res['option'] - 1] if lettered else ans
    r = rounded(ans)
    if r and not lettered:
        head = '≈ ' + r[0]
    if res.get('elimination'):
        return [head, 'Chosen because every other option fails; not shown to hold directly']
    if res.get('basis'):
        b = res['basis']
        if ': ' in b:
            b = '%s (%s)' % tuple(b.split(': ', 1))
        return [head, _cap(b)]
    if level == 'TESTED':
        return [head, 'Numerically tested, not proved']
    if r and not lettered:
        return [head, 'Proved to the nearest whole number' if r[1] == 0 else 'Proved to %d decimal places' % r[1]]
    if level == 'EXHAUSTIVE':
        return [head, 'Proved by checking every case']
    if BARS.search(ans):
        return [head, 'Proved within the bounds shown']
    return [head, 'Proved exactly' if level == 'EXACT' else 'Proved']


def _refusal_lines(res):
    status, detail = res.get('status'), res.get('detail') or ''
    plain = _cap(detail)
    if status == 'TIMEOUT':
        m = re.search(r'after (\d+) s', detail)
        return ['Calculation interrupted', 'Stopped after %s s, before an answer was established.' % m.group(1) if m else 'Stopped before an answer was established.']
    if status == 'PROGRAM_ERROR':
        return ['Program error', plain]
    if 'not_expressible' in detail:
        return ['Cannot be expressed', "The question could not be written in Quod's language."]
    if 'the conditions give several values' in detail:
        return ['No unique answer', plain]
    if 'the conditions have no solution' in detail or ('no feasible point' in detail and res.get('refuted')):
        return ['No solution', 'The conditions cannot all hold at once.']
    if status == 'NO_OPTION':
        return ['No option fits', plain]
    if detail.startswith('answer check failed') and res.get('refuted'):
        return ['No valid answer', plain]
    if detail.startswith('the readings do not settle it'):
        return ['Ambiguous question', plain]
    if detail == 'time limit' or detail.startswith('time limit'):
        return ['Calculation interrupted', 'The time limit was reached before an answer was established.']
    if detail.startswith('search budget exhausted'):
        return ['Could not establish an answer', 'The search limit was reached before every case was settled.']
    if detail.startswith('cannot prove that the least value is reached'):
        return ['Could not establish an answer', 'Could not show that a least value is reached.']
    if detail.startswith('cannot prove that the greatest value is reached'):
        return ['Could not establish an answer', 'Could not show that a greatest value is reached.']
    return ['Could not establish an answer', plain or 'No reason was recorded.']


def lines(res):
    if res.get('status') == 'ANSWERED':
        out = _answer_lines(res)
    else:
        out = _refusal_lines(res)
        if res.get('refuted'):
            out.append('Numerically tested, not proved' if res.get('level') == 'TESTED' else 'Proved')
    claims = res.get('status') == 'ANSWERED' or bool(res.get('refuted'))
    if marked(res):
        out.append(display_mark(res))
    elif claims and res.get('confirmed') == 'independent' and res.get('level') != 'TESTED':
        out.append('Independently confirmed')
    if claims and res.get('conventions'):
        out.append('Depends on convention %s' % ', '.join(res['conventions']))
    if res.get('root_reading'):
        out.append(res['root_reading'])
    out.extend('WARNING: ' + w for w in res.get('warnings', ()))
    return out
