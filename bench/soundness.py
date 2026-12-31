"""python -I -B bench/soundness.py FILE.flk [out.jsonl] [--rescore saved.jsonl]

Run once or re-grade a complete archive without trusting saved truths, verdicts
or levels as evidence of accuracy. Missing replies invalidate the whole run.
"""
import argparse
from collections import Counter
import json
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'bench'))
from strict_score import Key, coverage, evidence, parse, verdict


def keys(path, legacy_booleans=False):
    text = Path(path).read_text(encoding='utf-8')
    blocks = re.findall(r'(?ms)^# TRUE: ([^|\n]+)\|[^\n]*\nquestion +(\S+)[^\n]*\n(.*?)^end[ \t]*$', text)
    ids = re.findall(r'(?m)^[ \t]*question[ \t]+(\S+)', text)
    if (not ids or len(set(ids)) != len(ids) or ids != [q for _, q, _ in blocks]
            or len(re.findall(r'(?m)^# TRUE:', text)) != len(ids)):
        raise ValueError('expected one key per unique question in a nonempty corpus')
    raw = {}
    for value, q, body in blocks:
        options = re.search(r'(?m)^options (.+)$', body)
        raw[q] = Key(parse(value.strip()), count=len(options[1].split('|')) if options else 0,
                     integer=bool(re.search(r'(?m)^integer[ \t]*$', body)))
    if Path(path).resolve() == Path(__file__).resolve().with_suffix('.flk'):
        from soundness_keys import supplement
        return supplement(raw, legacy_booleans)
    return raw


def lint_exit(path, rows, stderr):
    """run.py exits 2 for lint errors, even after producing all replies.
    Only allow known malformed inputs in the shipped file, with matching
    diagnostics. p20 has a numeric key but uses an undeclared x.
    """
    if Path(path).resolve() != Path(__file__).resolve().with_suffix('.flk'):
        return False
    known = set('p20 er1 er3 er4 er5 er18 er22 er26 sw1 sw2 sw3 sw4 sw5 sw6 sw8 sw9 sw10 sw14 sw15 sw16 sw17'.split())
    errors = {}
    for line in stderr.splitlines():
        m = re.fullmatch(r'PROGRAM ERROR question (\S+): (.+)', line)
        if not m or m[1] not in known or m[1] in errors:
            return False
        errors[m[1]] = 'FlkError: ' + m[2].split(';')[0]
    return bool(errors) and errors == {
        r['q']: r.get('detail') for r in rows if isinstance(r, dict)
        and r.get('q') in known and r.get('status') == 'ERROR' and r.get('answer') is None}


def main(path, out=None, rescore=None, legacy_booleans=False):
    expected = keys(path, legacy_booleans)
    shipped = Path(path).resolve() == Path(__file__).resolve().with_suffix('.flk')
    if shipped:
        from soundness_keys import STRICT_BOOLEAN
        print('Boolean references', 'legacy' if legacy_booleans else 'strict', sorted(STRICT_BOOLEAN))
    if rescore is None:
        p = subprocess.run([sys.executable, '-I', '-B', str(ROOT / 'run.py'), str(path)],
                           capture_output=True, text=True)
        output, code = p.stdout, p.returncode
    else:
        if out and Path(out).resolve() == Path(rescore).resolve():
            raise ValueError('use a separate output file for a re-score')
        output, code = Path(rescore).read_text(encoding='utf-8'), 0
    rows = [json.loads(line) for line in output.splitlines()]
    if rescore is None and code == 2 and lint_exit(path, rows, p.stderr):
        code = 0
    coverage(expected, rows, code)
    source_keys = {q: t.strip() for t, q in re.findall(
        r'(?m)^# TRUE: ([^|\n]+)\|[^\n]*\nquestion +(\S+)', Path(path).read_text(encoding='utf-8'))}
    tally, split, conditional = Counter(), Counter(), Counter()
    for r in rows:
        q = r['q']
        result = verdict(expected[q], r)
        bucket = evidence(r) if result == 'right' else None
        tally[result] += 1
        if bucket:
            split['elimination' if r.get('elimination') else r.get('level')] += 1
            conditional[bucket] += 1
        # Never propagate old scoring fields from the archive.
        r.pop('legacy_true', None)
        r['true'] = source_keys[q]
        if shipped and not legacy_booleans and q in STRICT_BOOLEAN:
            r['legacy_true'] = source_keys[q]
            r['true'] = str(expected[q].truth)
        r.update(verdict=result, evidence=bucket)
        print(q, result, r.get('answer'), bucket or '-', (r.get('detail') or '')[:80])
    print('verdicts', dict(tally), 'of', len(expected))
    print('matched labels (elimination first)', dict(split))
    print('matched evidence (conditional proofs separate)', dict(conditional))
    if out:
        Path(out).write_text(''.join(json.dumps(r) + '\n' for r in rows), encoding='utf-8', newline='\n')
    return int(bool(set(tally) - {'right', 'refused'} or conditional['review']))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('path')
    parser.add_argument('out', nargs='?')
    parser.add_argument('--rescore', metavar='ARCHIVE')
    parser.add_argument('--legacy-booleans', action='store_true', help='use the six pre-decision references')
    sys.exit(main(**vars(parser.parse_args())))
