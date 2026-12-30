"""Score soundness probes: python -I -B bench/soundness.py FILE.flk [out.jsonl]

Each question has a line '# TRUE: value | category | proof' above it. REFUSE means that no value is correct.
right: the value is inside the printed error bar (or equal). WRONG: any other answer. false-none: 'no solution' although one exists.
refused: no answer (correct where TRUE is REFUSE, otherwise only a gap). One process at a time."""
import collections
import json
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def numbers(s):
    """[(value, error bar)] of a printed answer such as '[1 (+/- 2.0e-9), 3/4]'."""
    out = []
    for m in re.finditer(r'(-?\d+(?:\.\d+)?(?:e[+-]?\d+)?)(?:/(\d+))?(?: \(\+/- ([\d.e+-]+)\))?', s):
        den = float(m[2] or 1)
        out.append((float(m[1]) / den if den else float('nan'), float(m[3] or 0)))  # x/0 matches nothing
    return out


def shape(s):
    """the words of a printed answer (true, false, names), numbers and error bars left out; a one-element list
    and its element are scored alike, as the fixtures write them"""
    s = re.sub(r'(-?\d+(?:\.\d+)?(?:e[+-]?\d+)?)(?:/(\d+))?(?: \(\+/- ([\d.e+-]+)\))?', ' ', s)
    return re.findall(r'[A-Za-z_]+', s)


def exact_numbers(s):
    """[Fraction] when every number printed in s is an exact integer or fraction (no decimal point, exponent or error
    bar), else None"""
    from fractions import Fraction
    if '+/-' in s or re.search(r'\d\.\d|\de[+-]?\d', s):
        return None
    found = re.findall(r'-?\d+(?:/\d+)?', s)
    if any(x.endswith('/0') for x in found):
        return None
    return [Fraction(x) for x in found] if found else None


def verdict(true, r):
    if r['status'] != 'ANSWERED':
        gone = 'no solution' in (r.get('detail') or '')
        return 'false-none' if gone and true != 'REFUSE' else 'refused'
    if true == 'REFUSE':
        return 'WRONG'
    printed = str(r['value']) if r.get('value') is not None else str(r['answer'])
    want, got = [v for v, _ in numbers(true)], numbers(printed)
    # the true value is written with about 9 digits, the answer is printed with about 12
    ok = shape(true) == shape(printed) and len(want) == len(got) and all(abs(g - w) <= e * 1.06 + 2e-8 * max(1, abs(w)) for w, (g, e) in zip(want, got))
    ew, eg = exact_numbers(true), exact_numbers(printed)  # B07: two exact rationals must be equal, not merely close
    if ok and ew is not None and eg is not None:
        ok = ew == eg
    return 'right' if ok else 'WRONG'


def main(path, out=None):
    text = open(path, encoding='utf-8').read()
    true = {q: (t.strip(), c.strip()) for t, c, q in re.findall(r'(?m)^# TRUE: ([^|\n]*)\|([^|\n]*)\|[^\n]*\nquestion (\S+)', text)}
    p = subprocess.run([sys.executable, '-I', '-B', os.path.join(ROOT, 'run.py'), path], capture_output=True, text=True)
    rows = [json.loads(l) for l in p.stdout.splitlines()]
    tally = collections.Counter()
    for r in rows:
        t, c = true[r['q']]
        r['verdict'], r['true'] = verdict(t, r), t
        tally[r['verdict']] += 1
        print('%-22s %s %-11s true %-14s got %-32s %-10s %5.1fs %s' % (
            r['q'], c, r['verdict'], t[:14], str(r['answer'])[:32], r['level'], r['time'], (r.get('detail') or '')[:50]))
    print(dict(tally), 'of', len(true))
    if out:
        open(out, 'w', encoding='utf-8', newline='\n').write(''.join(json.dumps(r) + '\n' for r in rows))


if __name__ == '__main__':
    main(*sys.argv[1:3])
