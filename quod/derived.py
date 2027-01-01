"""Constants that a translator worked out by hand: `derived NAME := value because CONDITION`.

Such a constant counts as proved only if the condition is proved for it and refuted for its neighbours; a condition that
other values pass as well does not decide the constant. Otherwise the answer that rests on it is TESTED.
`run.py --text QUESTIONS.md` looks for numbers that neither the question nor a `derived` line gives."""
import re
import unicodedata
from fractions import Fraction
from .evaluate import Ev, FlkError, Inconclusive, Inexact, _names
from .interval import EmptyDomain

ONE = ('num', Fraction(1))


def neighbours(e):
    """The same constant, a little or clearly wrong; a list: one entry wrong at a time."""
    if e[0] == 'list':
        return [('list', e[1][:i] + [w] + e[1][i + 1:]) for i, x in enumerate(e[1]) for w in neighbours(x)]
    return [('bin', '+', e, ONE), ('bin', '-', e, ONE), ('bin', '+', e, ('num', Fraction(1, 1000))),
            ('neg', e), ('bin', '*', ('num', Fraction(2)), e), ('bin', '/', e, ('num', Fraction(2)))]


def parts(c):
    return parts(c[1]) + parts(c[2]) if c[0] == 'and' else [c]


def names_in(e):
    used = set()
    _names(e, used)
    return {n for n in used if not n.startswith('()')}


def circular(c, name):
    """`c = 2^3`: the constant alone on one side, and nothing from the question on the other."""
    if c[0] != 'cmp' or ('name', name) not in c[2]:
        return False
    return not names_in([x for x in c[2] if x != ('name', name)]) - {'pi', 'e', 'i'}


def truth(cond, defs, lets, odes, deadline, env):
    """True or False only if proved; a value that rests on samples decides nothing."""
    for mode in ('exact', 'interval'):
        ev = Ev(defs, lets, odes, deadline, mode)
        try:
            v = ev.ev(cond, dict(env))
        except Inexact:
            continue
        except Inconclusive:
            return None
        except (FlkError, EmptyDomain, ZeroDivisionError, OverflowError, TypeError, ValueError, IndexError):
            return 'no value'
        if v in (True, False) and 'TESTED' not in ev.flags:
            return v
        if mode == 'interval' or v is not None:
            return None
    return None


def unproved(derived, defs, lets, odes, deadline, env):
    """[(name, why)] for every derived constant without a proof. A false condition is an error."""
    out = []
    for name, cond in derived.items():
        if cond is None:
            out.append((name, 'no reason is given'))
            continue
        verdict = truth(cond, defs, lets, odes, deadline, env)
        if verdict is False:
            raise FlkError('the reason given for %s is false' % name)
        if verdict is not True:
            why = 'its reason could not be proved'
        elif all(circular(c, name) for c in parts(cond) if name in names_in(c)):
            why = 'its reason says nothing about the question'
        elif lets[name][0] in ('comp', 'cmp', 'range', 'str'):
            why = 'only a number or a written list can be proved'
        else:
            value = lets[name]
            same = lambda w: truth(('cmp', ['='], [w, value]), defs, lets, odes, deadline, env) is True
            wrong = [w for w in neighbours(value) if not same(w)]
            passed = [w for w in wrong if truth(cond, defs, {**lets, name: w}, odes, deadline, env) not in (False, 'no value')]
            why = 'its reason also allows other values' if passed or not wrong else None
        if why:
            out.append((name, why))
    return out


# --- numbers that stand in the program but not in the question
WORDS = {w: str(n) for n, w in enumerate('zero one two three four five six seven eight nine ten eleven twelve'.split())}
NUMBER = re.compile(r'(?<!\w)(?<!\d\.)\d+(?:\.\d+)?')
SILENT = ('note ', 'options ', 'expect ', 'check ', 'derived ', 'defect ', 'hint ')


LABEL = re.compile(r'(?m)^(?:#+\s*(?:Question|Q)\s*|\*\*\s*(?:(?:Question|Q)\s*)?(?=[A-Za-z]{0,3}\d+[A-Za-z]?[.):]?\s*\*\*))([A-Za-z]{0,3}\d+[A-Za-z]?)\b')
RAISED = re.compile('[\u2070\u00b9\u00b2\u00b3\u2074-\u2079]+|[\u2080-\u2089]+')


def question_texts(text):
    """{question label: its text} of a file of questions with headings `## Question 5` or labels `**5.**`, `**H1.**`, `**10d.**`
    at the start of a line. Raised and lowered digits (10\u00b9\u2070) become numbers of their own."""
    text = RAISED.sub(lambda m: ' %s ' % unicodedata.normalize('NFKC', m[0]), text)
    p = LABEL.split(text)
    return {p[i]: p[i + 1] for i in range(1, len(p) - 1, 2)}


DECLARED = re.compile(r'(?:let\s+|def\s+|derived\s+)?([A-Za-z_]\w*)\s*(?:\([^)]*\))?\s*(?::=|=)')
IDENT = re.compile(r'[A-Za-z_]\w*')


def shared_lines_used(q, shared):
    """M02: the file-level declarations q uses, transitively, unless q declares the same name itself"""
    if shared is None:
        return []
    decl = {}
    for item in getattr(shared, 'raw', []):
        m = DECLARED.match(item[1])
        if m:
            decl.setdefault(m.group(1), []).append(item)
    own = {m.group(1) for _, line in q.lines for m in [DECLARED.match(line)] if m}
    todo = [n for _, line in q.lines for n in IDENT.findall(line)]
    seen, out = set(), []
    while todo:
        n = todo.pop()
        if n in seen or n in own or n not in decl:
            continue
        seen.add(n)
        for item in decl[n]:
            out.append(item)
            todo.extend(IDENT.findall(item[1].split('=', 1)[-1]))
    return out


def hand_numbers(q, text, shared=None):
    """(numbers of the program, numbers of its search ranges) that the question does not contain. 0, 1, 2 and
    tolerances such as 1/10^6 are left out. File-level declarations count when the question uses them (M02)."""
    known = {'0', '1', '2'} | set(re.findall(r'\d+(?:\.\d+)?', text)) | {WORDS[w] for w in re.findall('[a-z]+', text.lower()) if w in WORDS}
    out, ranges = [], []
    for _, line in list(q.lines) + shared_lines_used(q, shared):
        if line.startswith(SILENT) or line.startswith('bound '):
            # Window endpoints are proved separately. The actual condition
            # must also occur as a given and remains subject to this scan.
            continue
        found = [n for n in NUMBER.findall(re.sub(r'\b1/10\^\d+', '', line)) if n not in known]
        (ranges if line.startswith('var ') else out).extend(found)
    return list(dict.fromkeys(out)), list(dict.fromkeys(ranges))
