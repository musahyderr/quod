"""Frozen K1 identity and reporting. Counting a saved mark is not fresh replay."""
import hashlib
import json
from pathlib import Path

KERNEL = Path(__file__).resolve().parents[1] / 'kernel' / 'k1' / 'kernel.py'
SHA256 = 'cad378e7889ddee7182af328500162f0dfe29841273c91f9dbab5cadfb0c8545'
MARK = 'checked by K1'


def frozen(path=KERNEL):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest() == SHA256


def eligible(row):
    """Direct proof-level answers, including those outside K1's current scope."""
    return (row.get('status') == 'ANSWERED' and row.get('level') in ('EXACT', 'BOUNDED', 'EXHAUSTIVE')
            and row.get('answer') is not None and not any(row.get(k) for k in
                ('basis', 'elimination', 'defects', 'unproved', 'typed')))


def marked(row):
    """Presentation only. The runner issues the mark after bound replay."""
    return (eligible(row) and row.get('k1_status') == 'ACCEPT' and row.get('k1_mark') == MARK
            and bool(row.get('k1') and row.get('k1_receipt')))


def receipt(q, shared, row):
    """Invalidate stale reports after editing the input, answer or certificate.
    This is a consistency check, not authentication of an untrusted archive.
    """
    fields = ('q', 'status', 'answer', 'value', 'option', 'level', 'basis', 'conventions', 'k1')
    data = [SHA256, q.qid, getattr(shared, 'raw', []), q.lines, [row.get(k) for k in fields]]
    return hashlib.sha256(json.dumps(data, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def coverage(shared, questions, rows):
    ids = [q.qid for q in questions]
    if not ids or len(set(ids)) != len(ids) or ids != [r['q'] for r in rows]:
        raise ValueError('need one ordered row per distinct question and a nonempty corpus')
    counts = dict(rows=len(rows), eligible=0, independent=0, exported=0, checked=0, open=0, rejected=0)
    for q, row in zip(questions, rows):
        if row.get('k1_mark') or row.get('k1_status') == 'ACCEPT':
            if not (eligible(row) and row.get('k1') and row.get('k1_status') == 'ACCEPT'
                    and row.get('k1_mark') == MARK and row.get('k1_receipt') == receipt(q, shared, row)):
                raise ValueError('inconsistent K1 mark for ' + q.qid)
        if eligible(row):
            counts['eligible'] += 1
            counts['independent'] += row.get('confirmed') == 'independent'
            counts['exported'] += bool(row.get('k1'))
            counts['checked'] += row.get('k1_mark') == MARK
            counts['open'] += row.get('k1_status') == 'OPEN'
            counts['rejected'] += row.get('k1_status') == 'REJECT'
    return counts
