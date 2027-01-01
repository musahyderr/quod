"""Run a Quod program and print one JSON result per question.

Existing .flk programs use the same commands.
Usage: quod FILE.quod [QUESTION_ID ...]   (or: python -I -B run.py FILE.quod ...)
       add --read for a reader's view (answer, whether it is proved, or what happened) instead of JSON lines
       python -I -B run.py --text QUESTIONS.md FILE.quod
                                                    also compare the numbers with the question: an answer that rests on a
                                                    number from neither the question nor a `derived` line is TESTED
       python -I -B run.py --plan [--trace-plan] FILE.quod
                                                    first try exact reductions of heavy finite sums and permutation
                                                    counts; each is replayed exactly before it is used (quod/plan.py)
       python -I -B run.py --strategies FILE.quod    transform sums and integrals by proved steps first (PHASE4.md)
       python -I -B run.py --restate FILE.quod       first say on the error stream what each question asks, as the
                                                    program reads it (always in the output as `restated`)
       python -I -B run.py --lint FILE.quod          check writing and root-count scope without printing answers
       python -I -B run.py --checkpoint FILE.quod    save long searches to FILE.quod.*.ckpt while they run
       python -I -B run.py --resume FILE.quod        continue from those files (and keep saving); a question that
                                                    ran out of time goes on where it stopped, with the full time again
A question that cannot give an answer as written (no answer line, a broken line ...) is named on the
error stream first, and the exit code is 2. The other questions still run.
The questions run in a worker process (quod/pool.py), one after the other, each with a fresh copy of the
engine, so a crash, a hang or a memory blow-up costs that question only. Everything runs at IDLE priority on Windows (laptop rule).
"""
import json
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.setrecursionlimit(5000)


def idle():
    try:
        import ctypes
        k = ctypes.windll.kernel32
        k.SetPriorityClass(k.GetCurrentProcess(), 0x40)
    except Exception:
        pass


SAME_AS = {'maximum': 'max', 'minimum': 'min', 'binomial': 'C(n, k) or nCr(n, k)', 'choose': 'C(n, k) or nCr(n, k)',
           'comb': 'C(n, k) or nCr(n, k)', 'factorial': 'fact', 'ncr': 'nCr', 'npr': 'nPr', 'arctan': 'atan', 'arcsin': 'asin',
           'arccos': 'acos', 'power': '^', 'pow': '^', 'remainder': 'mod(a, b)', 'rem': 'mod(a, b)', 'length': 'len',
           'size': 'len', 'cuberoot': 'cbrt', 'logb': 'log(x, b)', 'sign': 'sgn', 'is_prime': 'isprime', 'prime': 'isprime'}


def lint_hint(message):
    """How to fix a fault of writing, or '' (only shown by --lint)."""
    import difflib
    import re
    m = re.match(r"unknown function '(\w+)'", message)
    if m:
        from quod.evaluate import Ev
        from quod.parse import AGGS
        f = m.group(1)
        if f.lower() in SAME_AS:
            return 'write %s' % SAME_AS[f.lower()]
        names = [n[2:] for n in dir(Ev) if n.startswith('b_')] + sorted(Ev.SPECIAL) + sorted(AGGS)
        near = difflib.get_close_matches(f, names, 3, 0.6)
        return ('did you mean %s? ' % ' or '.join(near) if near else '') + 'every function is listed in docs/VOCABULARY.md'
    m = re.match(r"unknown name '(\w+)'", message)
    if m:
        return "name it first: 'var %s in R' for an unknown, or '%s := value' for a number" % (m.group(1), m.group(1))
    if 'unknown statement: find' in message:
        return 'write find NAME = KIND ..., where KIND is one of value, solutions, count, set, max, min, sup, inf, forall, exists'
    if "unexpected character '%'" in message:
        return 'write the remainder as mod(a, b)'
    m = re.search(r"unexpected 'where'.*where (\w+) = (.*)$", message)
    if m:
        return 'name the value on a line of its own before it is used: %s := %s' % (m.group(1), m.group(2).strip())
    m = re.search(r"expected 'in', found '='.*for (\w+) <<HERE>>= ?([^ )]+)", message)
    if m:
        return 'write for %s in %s' % (m.group(1), m.group(2))
    return ''


def lint_file(path, ids=None, scope=False):
    """Print every fault of writing on the error stream; return how many questions have one. Unknown names and
    functions and wrong numbers of arguments are found here too, so a program that fails at once never runs."""
    from quod.program import mistakes, parse_program, slips_of, stdlib, variant, warnings_of
    shared, qs = parse_program(open(path, encoding='utf-8').read(), os.path.basename(path))
    n = 0
    counts = set()
    for q in qs:
        if getattr(q, 'broken', None):
            found = [q.broken]
        else:
            found = slips_of(q, shared)
            for label in q.readings or [None]:
                v = variant(q, label) if label else q
                defs, lets = dict(stdlib().defs), dict(stdlib().lets)
                for part in (shared, v):
                    if part is not None:
                        defs.update(part.defs)
                        lets.update(part.lets)
                found += [w + (' in reading %s' % label if label else '') for w in mistakes(v, defs, lets) if w not in found]
        if scope and not found and (not ids or q.qid in ids):
            from quod.root_scope import NOTE
            for warning in warnings_of(q, citations_only=True):
                print('WARNING question %s: %s' % (q.qid, warning), file=sys.stderr)
            from quod import integer_window
            for label in q.readings or [None]:
                for warning in integer_window.warnings(variant(q, label) if label else q):
                    print('WARNING question %s%s: %s' % (q.qid, ' reading ' + label if label else '', warning),
                          file=sys.stderr)
            for label, line in q.lines:
                if line == 'note ' + NOTE:
                    print('question %s%s: %s' % (q.qid, ' reading ' + label if label else '', NOTE), file=sys.stderr)
            if any('countroots' in line for _, line in q.lines + getattr(shared, 'raw', [])):
                counts.add(q.qid)
        if found and (not ids or q.qid in ids):
            n += 1
            found = [f + ('; ' + lint_hint(f) if lint_hint(f) else '') for f in found]
            print(('PROGRAM ERROR question %s: %s' % (q.qid, ' | '.join(found))).encode('ascii', 'replace').decode(), file=sys.stderr, flush=True)
    if counts:
        # A polynomial can depend on a loop or helper. Check actual calls in the
        # usual isolated worker, never evaluate expressions in the lint process.
        from quod.isolate import run_file
        from quod.root_scope import WARNING, UNKNOWN
        for row in run_file(path, counts):
            for message in row.get('warnings', ()):
                if message in (WARNING, UNKNOWN):
                    print('WARNING question %s: %s' % (row['q'], message), file=sys.stderr)
    return n


def numbers_by_hand(path, text_path, ids, lint):
    """{question id: numbers that neither the question nor a `derived` line gives}; ranges are only mentioned."""
    from quod.derived import hand_numbers, question_texts
    from quod.program import parse_program
    texts = question_texts(open(text_path, encoding='utf-8').read())
    out = {}
    shared, qs = parse_program(open(path, encoding='utf-8').read(), os.path.basename(path))
    for q in qs:
        if ids and q.qid not in ids:
            continue
        numbers, ranges = hand_numbers(q, texts.get(q.qid, ''), shared)
        out[q.qid] = numbers
        if lint and numbers:
            print('NOT IN THE QUESTION question %s: %s (declare them: derived NAME := value because ...)' % (q.qid, ', '.join(numbers)), file=sys.stderr)
        if lint and ranges:
            print('search range by hand question %s: %s' % (q.qid, ', '.join(ranges)), file=sys.stderr)
    return out


WIDE = 50  # a search range with an end this large looks like a stand-in for "all" or "unbounded"


def wide_ranges(path, ids, text_path=None):
    """Mention every finite range of an unknown that is wide and that the question's text does not give."""
    from quod.derived import NUMBER, question_texts
    from quod.program import parse_program
    texts = question_texts(open(text_path, encoding='utf-8').read()) if text_path else {}
    for q in parse_program(open(path, encoding='utf-8').read(), os.path.basename(path))[1]:
        if ids and q.qid not in ids:
            continue
        for name, spec in q.vars:
            if any(w and w[0] == name for w in q.windows):
                continue
            spec = spec.strip()
            ends = NUMBER.findall(spec) if '..' in spec or spec[:1] in '[(' else []
            given = set(NUMBER.findall(texts.get(q.qid, '')))
            if any(float(n) >= WIDE and n not in given for n in ends):
                print('FINITE RANGE question %s: %s in %s. The answer covers this range only. If the question means all integers or '
                      'sets no bound, this program does not say so. For all integers, use bound %s in L..U because not (G).'
                      % (q.qid, name, spec, name), file=sys.stderr)


def restatements(path, ids=None):
    """{question id: what the parsed program asks, in plain words} (tools/explain.py)."""
    from quod.program import parse_program
    from quod.explain import restate
    shared, qs = parse_program(open(path, encoding='utf-8').read(), os.path.basename(path))
    return {q.qid: restate(q, shared) for q in qs if not ids or q.qid in ids}


def main(argv):
    if any(a in ('--help', '-h') for a in argv):
        print(__doc__)
        return 0
    idle()
    from quod.final_check import label, trust
    from quod.isolate import run_file
    trace = '--trace-plan' in argv
    if '--plan' in argv:  # opt-in exact reductions of heavy finite sums, each replayed before use (quod/plan.py)
        if any(f in argv for f in ('--strategies', '--checkpoint', '--resume', '--text')):
            print('--plan requires a standalone run without strategies, text or checkpoints', file=sys.stderr)
            return 2
        from quod.plan import run_file
    elif trace:
        print('--trace-plan requires --plan', file=sys.stderr)
        return 2
    argv = [a for a in argv if a not in ('--plan', '--trace-plan')]
    if '--strategies' in argv:  # try proved transformations first (quod/strategy.py)
        from quod.strategy import run_file
        argv = [a for a in argv if a != '--strategies']
    show = '--restate' in argv
    argv = [a for a in argv if a != '--restate']
    lint = '--lint' in argv
    argv = [a for a in argv if a != '--lint']
    read = '--read' in argv  # a reader's view (quod/reader.py) instead of the JSON lines
    argv = [a for a in argv if a != '--read']
    if read:
        sys.stdout.reconfigure(encoding='utf-8')  # the view prints the approximately-equal sign; a Windows console's code page has no such sign
    resume = '--resume' in argv
    keep = resume or '--checkpoint' in argv
    argv = [a for a in argv if a not in ('--resume', '--checkpoint')]
    for name in ('QUOD_CHECKPOINT', 'QUOD_RESUME', 'FLK_CHECKPOINT', 'FLK_RESUME'):
        os.environ.pop(name, None)  # only the flags turn this on
    text = None
    if '--text' in argv:
        i = argv.index('--text')
        text, argv = argv[i + 1], argv[:i] + argv[i + 2:]
    if not argv:
        print(__doc__, file=sys.stderr)
        return 2
    bad = [a for a in argv if a.startswith('-')]
    if bad:
        print('quod: unknown option %s (see quod --help)' % ' '.join(bad), file=sys.stderr)
        return 2
    if not os.path.isfile(argv[0]):
        print('quod: no such file: %s' % argv[0], file=sys.stderr)
        return 2
    faults = lint_file(argv[0], set(argv[1:]), scope=lint)
    if lint:
        wide_ranges(argv[0], set(argv[1:]), text)
    restated = restatements(argv[0], set(argv[1:]))
    if show:
        for qid, lines in restated.items():
            print('\n'.join(['Question %s asks:' % qid] + ['  ' + x for x in lines]).encode('ascii', 'replace').decode(), file=sys.stderr, flush=True)
    if keep:  # read by the question process (quod/checkpoint.py)
        for prefix in ('QUOD_', 'FLK_'):
            os.environ[prefix + 'CHECKPOINT'] = os.path.abspath(argv[0])
            os.environ[prefix + 'RESUME'] = '1' if resume else ''
    by_hand = numbers_by_hand(argv[0], text, set(argv[1:]), lint) if text else {}
    if not lint:
        for r in run_file(argv[0], set(argv[1:])):
            if by_hand.get(r['q']):
                from quod.k1runner import clear
                clear(r)
                r['hand_numbers'] = by_hand[r['q']]
                r['level'] = 'TESTED' if r['status'] == 'ANSWERED' else r['level']
            r['restated'] = restated.get(r['q'], [])
            if label(r):
                r['label'] = label(r)
            r['trust'] = trust(r)
            if trace:
                from quod.plan_trace import describe
                print(json.dumps(describe(r), separators=(',', ':')), file=sys.stderr, flush=True)
            if read:
                from quod.reader import lines
                view = lines(r)
                print('\n'.join(['%s  %s' % (r['q'], view[0])] + ['    ' + x for x in view[1:]]) + '\n', flush=True)
            else:
                print(json.dumps(r, ensure_ascii=True), flush=True)
    return 2 if faults else 0


def console():
    """The `quod` command (pyproject.toml)."""
    sys.exit(main(sys.argv[1:]))


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
