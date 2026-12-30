"""Warn where a question and Quod's plain-words restatement may disagree.

Rule-based, standard library only. A flag asks a person to compare the two; it never changes a
verdict, and no flag does not mean the translation is right. Each flag starts with its kind:
number, strict, quantifier, domain, option."""
import re
from fractions import Fraction

WORDS = {w: i for i, w in enumerate('zero one two three four five six seven eight nine ten eleven twelve'.split())}
NUM = re.compile(r'(?<![\w.])\d+(?:\.\d+)?(?:/\d+)?')
LABEL = re.compile(r'\(\s*(?:\d{1,2}|[A-Da-d])\s*\)|^\s*(?:[A-Da-d]|\d{1,2})[.)]\s', re.M)

NONSTRICT_Q = r'at least|at most|no (?:more|less|fewer|greater|smaller) than|not (?:more|less|greater|smaller) than|or equal|≥|≤|>=|<=|inclusive|non-?negative|non-?positive'
STRICT_Q = r'(?:greater|more|less|smaller|fewer) than|exceeds?|strictly|\bpositive\b|\bnegative\b|(?<![<>=])[<>](?!=)'
NONSTRICT_R = r'at least|at most|<=|>=|from \S+ to'
STRICT_R = r'greater than|less than|(?<![<>=])[<>](?!=)'

UNIV_Q = r'\bfor (?:all|every|each|any)\b|\bevery\b|\balways\b|identically'
EXIST_Q = r'there (?:exists?|is|are)\b|\bsome\b|at least one\b'
COUNT_Q = r'how many|number of|\bexactly\b'
UNIV_R = r'for every|holds for every|\bevery real\b'
EXIST_R = r'at least once|there is|exists'
COUNT_R = r'how many|number of|the number'

INT_Q = r'\bintegers?\b|whole numbers?|natural numbers?|\bdigits?\b'
INT_R = r'whole number|integer'


def _plain(text):
    """Undo the LaTeX of printed papers: fractions, roots, braces, dollar signs."""
    t = text.replace('$', ' ')
    for _ in range(3):
        t = re.sub(r'\\[dt]?frac\s*\{([^{}]*)\}\s*\{([^{}]*)\}', r'(\1)/(\2)', t)
    t = re.sub(r'\\(?:left|right|mathrm|mathbf|mathbb|operatorname|hat|vec|text)\b', ' ', t)
    t = re.sub(r'\\(?:leq|le|geq|ge)\b', lambda m: '<=' if 'l' in m.group()[1] else '>=', t)
    t = t.replace('\\infty', 'inf').replace('\\lt', '<').replace('\\gt', '>')
    t = re.sub(r'\^\s*\{?\s*-\s*1\s*\}?', ' inverse ', t)  # tan^{-1}: not the number 1
    t = re.sub(r'\\[a-zA-Z]+', ' ', t)
    t = re.sub(r'\((\d+)\)/\((\d+)\)', r'\1/\2', t)
    return re.sub(r'[{}]', ' ', t)


def _numbers(text):
    text = _plain(text)
    out = set()
    for m in NUM.finditer(text):
        s = m.group()
        out.update(Fraction(x) for x in s.split('/'))  # atoms: pi^2/12 and (pi^2)/(12) compare equal
    for w in re.findall(r'[a-z]+', text.lower()):
        if w in WORDS:
            out.add(Fraction(WORDS[w]))
    return out


def _has(pattern, text):
    return re.search(pattern, text, re.I) is not None


def _strip_nonstrict(text, pattern):
    return re.sub(pattern, ' ', text, flags=re.I)


OPT_LINE = re.compile(r'^\s*\(\s*(\d{1,2}|[A-Da-d])\s*\)\s*', re.M)


def _options_q(text):
    """Options printed one per line as (1) ... or (A) ...; [] if the question has none."""
    marks = list(OPT_LINE.finditer(text))
    if len(marks) < 2:  # all options on one line: (1) a (2) b ...
        k = re.search(r'\(\s*1\s*\)', text)
        return _seq_split(text[k.start():]) if k and re.search(r'\(\s*2\s*\)', text[k.end():]) else []
    return [text[m.end():(marks[i + 1].start() if i + 1 < len(marks) else len(text))].strip() for i, m in enumerate(marks)]


def _seq_split(line):
    """Split '(1) a  (2) b  (3) c' on the labels in order, so f(2) inside an option is kept."""
    out, pos, k = [], 0, 1
    starts = []
    while True:
        m = re.compile(r'\(\s*%d\s*\)' % k).search(line, pos)
        if not m:
            break
        starts.append(m)
        pos, k = m.end(), k + 1
    for i, m in enumerate(starts):
        out.append(line[m.end():(starts[i + 1].start() if i + 1 < len(starts) else len(line))].strip())
    return out


def _options_r(lines):
    for line in lines:
        if line.startswith('Options:'):
            return _seq_split(line[len('Options:'):])
    return []


def flags(question, restated):
    """List of warnings (strings). `restated`: the lines of `--restate` for one question."""
    q = _plain(question or '').strip()
    raw = question or ''
    if not q:
        return []
    said = '\n'.join(restated)
    out = []
    qopts, ropts = _options_q(_plain(raw)), _options_r(restated)
    first = OPT_LINE.search(q) if len(OPT_LINE.findall(q)) > 1 else (re.search(r'\(\s*1\s*\)', q) if qopts else None)
    body_q = q[:first.start()] if first else q
    body_r = '\n'.join(l for l in restated if not l.startswith('Options:'))

    # options: count, then position by position
    if qopts and ropts is not None:
        if len(qopts) != len(ropts):
            out.append('option count: question has %d options, reading has %d' % (len(qopts), len(ropts)))
        else:
            for i, (a, b) in enumerate(zip(qopts, ropts), 1):
                na, nb = _numbers(a), _numbers(b)
                if na and nb and na != nb:
                    out.append('option %d: question says %r, reading says %r' % (i, a, b))
    elif qopts and not ropts:
        out.append('option count: question has %d options, reading has none' % len(qopts))

    # numbers
    nq, nr = _numbers(LABEL.sub(' ', body_q)), _numbers(body_r)
    missing = sorted(x for x in nq - nr if x not in (0, 1))  # 0 and 1 are often implicit
    if missing:
        out.append('number: in the question but not the reading: %s' % ', '.join(map(str, missing)))

    # strict vs non-strict
    qn, rn = _has(NONSTRICT_Q, q), _has(NONSTRICT_R, said)
    qs = _has(STRICT_Q, _strip_nonstrict(q, NONSTRICT_Q))
    rs = _has(STRICT_R, _strip_nonstrict(said, NONSTRICT_R))
    if qn and not qs and rs and not rn:
        out.append('strict: the question allows equality (at least / at most / <=), the reading is strict')
    if qs and not qn and rn and not rs:
        out.append('strict: the question is strict (greater / less than), the reading allows equality')

    # quantifiers
    if _has(UNIV_Q, q) and not _has(UNIV_R, said) and _has(EXIST_R, said):
        out.append('quantifier: the question says for every, the reading says at least once')
    if _has(EXIST_Q, q) and not _has(EXIST_R, said) and _has(UNIV_R, said):
        out.append('quantifier: the question says there is / some, the reading says for every')
    if _has(COUNT_Q, q) and not _has(COUNT_R, said):
        out.append('quantifier: the question asks how many, the reading does not count')

    # integer vs real unknowns
    unknowns = ' '.join(l for l in restated if l.startswith('Unknowns:'))
    if unknowns and _has(INT_Q, q) and not _has(INT_R, unknowns) and 'real' in unknowns:
        out.append('domain: the question is about integers, the reading uses real numbers')
    if unknowns and _has(r'\breal\b', q) and not _has(INT_Q, q) and _has(INT_R, unknowns) and 'real' not in unknowns:
        out.append('domain: the question is about real numbers, the reading uses whole numbers')
    return out
