"""Regressions of real translation failures: the guards that once caught a failure still catch a small program of the
same shape. (The record of the failures, bench/translation/failures.jsonl, stays with the development exams.)

  python -I -B tests/translation_tests.py

The pairs use their own numbers, never a paper's. A failure that no guard caught has no pair: Quod answers
the program it is given, so there is nothing to assert."""
import glob
import json
import os
import re
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.setrecursionlimit(5000)
import mcp_server
from quod.final_check import label
from quod.program import parse_program, run_question, warnings_of
from tools.explain import explain_text, restate

DATA = os.path.join(ROOT, 'bench', 'translation', 'failures.jsonl')
REQUIRED = ('id', 'source', 'question_ref', 'wrong_reading', 'right_reading', 'category', 'caught_by', 'real')
CATEGORIES = {'domain', 'open_closed_end', 'degrees_radians', 'integer_vs_real', 'missing_condition',
              'phrase_reading', 'option_mapping', 'units_or_constants', 'other'}
SPAN = 40  # no field may share more than this many characters with a question

bad = []


def check(name, ok, detail=''):
    if not ok:
        bad.append('%s %s' % (name, detail))


def plain(s):
    return ' '.join(s.lower().split())


def question_text():
    out = []
    for f in glob.glob(os.path.join(ROOT, 'questions', '*.md')):
        out.append(plain(open(f, encoding='utf-8').read()))
    for f in glob.glob(os.path.join(ROOT, 'data', 'clean', '*.jsonl')):
        for line in open(f, encoding='utf-8'):
            out.extend(plain(v) for v in json.loads(line).values() if isinstance(v, str))
    return '\n'.join(out)


def records():
    rows = [json.loads(line) for line in open(DATA, encoding='utf-8') if line.strip()]
    text = question_text()
    check('question files found', len(text) > 10000)
    seen = set()
    for r in rows:
        i = r.get('id')
        check('fields', all(k in r and r[k] not in ('', None) for k in REQUIRED), str(i))
        check('category', r.get('category') in CATEGORIES, str(i))
        check('real is a boolean', isinstance(r.get('real'), bool), str(i))
        check('unique id', i not in seen, str(i))
        seen.add(i)
        for k, v in r.items():
            if isinstance(v, str) and k != 'source':
                s = plain(v)
                hit = any(s[n:n + SPAN + 1] in text for n in range(len(s) - SPAN))
                check('no question text', not hit, '%s %s' % (i, k))
        for path in re.findall(r'(?:^|; )([\w./-]+\.(?:md|py|flk))', r.get('source', '')):
            check('source exists', os.path.exists(os.path.join(ROOT, path)), '%s %s' % (i, path))
    return seen


def q(*lines):
    return 'question 1\n%s\nend\n' % '\n'.join(lines)


def run(program):
    return run_question(parse_program(program)[1][0])


def cross(a, b):
    return json.loads(mcp_server.cross_check_translations(a, b))['result']


def pairs(ids):
    def pair(i):
        check('pair has a record', ids is None or i in ids, i)  # the record of the development exams is not published

    # real-01: "not divisible by both" read as "divisible by neither"
    pair('real-01')
    both = 'answer count(n for n in 1..60 if not (mod(n, 4) = 0 and mod(n, 6) = 0))'
    neither = 'answer count(n for n in 1..60 if mod(n, 4) != 0 and mod(n, 6) != 0)'
    check('real-01 two translations', cross(q(neither), q(both)) == 'DISAGREE')
    r = run(q('reading A: ' + both, 'reading B: ' + neither, 'options 40 | 55 | 1 | 2'))
    check('real-01 two readings', r['answer'] is None, str(r.get('answer')))
    note = 'note reading: "not divisible by 4 and 6" means by neither of them'
    check('real-01 warning', warnings_of(parse_program(q(note, neither))[1][0]))

    # real-02: the arguments of proj swapped, against the translator's own check
    pair('real-02')
    head = ('a := [3, 4]', 'b := [1, 0]', 'par := [3, 0]', 'answer dot(a - par, a - par)')
    check('real-02 right', run(q(*head, 'check proj(a, b) = par'))['answer'] == '16')
    r = run(q(*head, 'check proj(b, a) = par'))
    check('real-02 wrong is refused', r['answer'] is None, str(r.get('answer')))

    # real-03: a sample that does not satisfy the stated condition, guarded by require
    pair('real-03')
    head = ('A := [[2, 0], [0, 3]]', 'B := [[2, 1], [1, 3]]')
    r = run(q(*head, 'answer require(det(A) = 6 and det(B) = 6, det(2A))'))
    check('real-03 wrong sample is refused', r['answer'] is None, str(r.get('answer')))

    # real-04: a degenerate case left in
    pair('real-04')
    head = ('var x in 0..10', 'given x*(x - 4) = 0')
    check('real-04 two translations', cross(q(*head, 'find n = count x', 'answer n'),
                                            q(*head, 'given x != 0', 'find n = count x', 'answer n')) == 'DISAGREE')

    # real-11 to real-19: a value is found and no answer line says which is asked
    pair('real-11')
    r = run(q('var x in [0, 10]', 'given 2x = 6', 'find v = value x', 'options 1 | 2 | 3 | 4'))
    check('real-11 no answer line', r['answer'] is None, str(r.get('answer')))


def conventions():
    """A result that rests on a contested convention (C1, C17, C32) says so in its label."""
    def labelled(name, lines, want):
        r = run(q(*lines))
        said = label(r) or ''
        check(name, r['status'] == 'ANSWERED' and r.get('conventions') == want, '%s %s' % (r['status'], r.get('conventions')))
        for c in want or []:
            check(name + ' label', 'depends on convention ' + c in said, said)
        check(name + ' plain', bool(want) or 'convention' not in said, said)
    labelled('naturals cited', ['note reading: C1, natural numbers start at 1', 'answer count(n for n in 1..30 if n^2 < 30)'], ['C1'])
    labelled('naturals in words', ['note natural numbers from 1', 'answer count(n for n in 1..30 if n^2 < 30)'], ['C1'])
    labelled('principal argument', ['answer arg(-1 - i)'], ['C32'])
    labelled('log base', ['answer log(e^2)'], ['C17'])
    labelled('log base written', ['answer log(8, 2)'], None)
    labelled('ln is not in doubt', ['answer ln(e^2)'], None)
    labelled('nothing contested', ['note reading: C7, larger means larger area', 'answer 2'], None)
    labelled('index origin cited', ['note reading: C29, terms count from 1, so a_1 = 16', 'answer ap(16, 9, 6)'], ['C29'])
    labelled('index origin in words', ['note the terms count from 1 here', 'answer ap(16, 9, 6)'], ['C29'])
    labelled('between is not labelled', ['note reading: C5, the ends are counted', 'answer count(n for n in 8..14)'], None)
    labelled('not A and B, one reading', ['note reading: C42, neither of them', 'answer count(n for n in 1..9 if mod(n, 2) != 0)'], ['C42'])
    labelled('not A and B, both readings agree', ['reading A: note C42, neither', 'reading A: n := count(k for k in 3..5)',
                                                  'reading B: note C42, not both', 'reading B: n := count(k for k in 2..4)', 'answer n'], None)
    said = mcp_server.check_flk(q('answer arg(-1 - i)'))
    check('mcp verdict names the convention', 'depends on convention C32' in json.loads(said)['questions'][0]['verdict'], said)


def warned():
    """A note that names another reading or another indexing gives a warning; ordinary words do not."""
    def warnings(note):
        return warnings_of(parse_program(q(note, 'answer 1'))[1][0])
    for note in ('note reading: C29, terms count from 1; counting from a_0 = 16 is the other possible indexing',
                 'note reading: C1, so k is 1 to 14; starting at 0 is the other convention',
                 'note another numbering is possible', 'note the list could also be indexed from 0'):
        check('warning for', warnings(note), note)
    for note in ('note the other root is negative', 'note the second derivative is positive', 'note reading: C2, real roots',
                 'note by the other method the same value follows', 'note the index of the matrix is 2'):
        check('no warning for', not warnings(note), note)


def lint(program, question=None):
    with tempfile.TemporaryDirectory() as d:
        path = os.path.join(d, 'p.flk')
        open(path, 'w', encoding='utf-8').write(program)
        args = [sys.executable, '-I', '-B', os.path.join(ROOT, 'run.py'), '--lint', path]
        if question is not None:
            text = os.path.join(d, 'q.md')
            open(text, 'w', encoding='utf-8').write('## Question 1\n' + question + '\n')
            args[-1:-1] = ['--text', text]
        p = subprocess.run(args, capture_output=True, text=True)
        return p.returncode, p.stderr


def finite_stand_ins():
    """--lint names a wide finite range that the question may not give."""
    wide = q('var n in -1000..1000', 'find m = min 4n^2 - 20n + 27', 'answer m')
    positive = q('var x in 1..100', 'given x^2 - 2x - 3 = 0', 'find S = solutions x', 'answer S')
    for name, program in (('all integers', wide), ('positive integers', positive)):
        code, err = lint(program)
        check('lint ' + name, code == 0 and 'FINITE RANGE question 1' in err, '%d %r' % (code, err))
    code, err = lint(q('var x in 1..6', 'find n = count x', 'answer n'))
    check('lint small range', code == 0 and 'FINITE RANGE' not in err, repr(err))
    code, err = lint(wide, 'Find the least value of 4n^2 - 20n + 27 over the integers.')
    check('lint with text', 'FINITE RANGE question 1' in err, repr(err))
    code, err = lint(positive, 'Solve x^2 - 2x - 3 = 0 for integers x from 1 to 100.')
    check('lint range the question gives', 'FINITE RANGE' not in err, repr(err))


def read_back():
    for kind, word in (('forall', 'holds for every'), ('exists', 'there is')):
        program = q('var x in R', 'given x > 0', 'find t = %s x^2 > 1' % kind, 'answer t')
        said = explain_text(program)
        check('read back ' + kind, 'CANNOT BE READ' not in said and word in said and 'x is greater than 0' in said, said)
        lines = ' '.join(run(program).get('restated', [])) or ' '.join(restate(parse_program(program)[1][0], parse_program('')[0]))
        check('restate ' + kind, 'cannot be read' not in lines and word in lines, lines)


def infinite_ranges():
    for spec in ('0..inf', '-inf..inf', '-inf..5'):
        r = run(q('var n in ' + spec, 'find t = forall n^2 >= 0', 'answer t'))
        check('unbounded unknown ' + spec, r['status'] == 'PROGRAM_ERROR' and 'no finite end' in r.get('detail', ''),
              '%s %s' % (r['status'], r.get('detail')))
    r = run(q('answer count(1 for n in 1..inf if n < 3)'))
    check('unbounded comprehension', r['answer'] is None and 'no finite end' in r.get('detail', ''), str(r.get('detail')))


pairs(records() if os.path.exists(DATA) else None)
conventions()
warned()
finite_stand_ins()
read_back()
infinite_ranges()
print('\n'.join(bad) if bad else 'translation: all passed')
sys.exit(1 if bad else 0)
