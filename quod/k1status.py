"""Frozen K1 identity and reporting. Counting a saved mark is not fresh replay."""
import hashlib
import json
from pathlib import Path

KERNEL = Path(__file__).resolve().parents[1] / 'kernel' / 'k1' / 'kernel.py'
SHA256 = '8fabd542f8d77b07096ccf9c57a416d91d15f38c27079d145cc446c6685ab723'
LEGACY_MARK = 'checked by K1'
MARK = 'checked by K1 — only the maths of the code as written'
RECEIPT_SEPARATOR = ' | sha256 '


def mark_for(q):
    """Copy only explicit reading notes, verbatim and in source order."""
    readings = [note.lstrip() for note in q.notes if note.lstrip().startswith('reading:')]
    return ' | '.join([MARK, *readings])


def display_mark(row):
    """Old rows have no copy of the note. Replay with the source to recover it."""
    return MARK if row['k1_mark'] == LEGACY_MARK else row['k1_mark']


def frozen(path=KERNEL):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest() == SHA256


def eligible(row):
    """Direct proof-level answers, including those outside K1's current scope."""
    return (row.get('status') == 'ANSWERED' and row.get('level') in ('EXACT', 'BOUNDED', 'EXHAUSTIVE')
            and row.get('answer') is not None and not any(row.get(k) for k in
                ('basis', 'elimination', 'defects', 'unproved', 'typed')))


def marked(row):
    """Presentation only. The runner issues the mark after bound replay."""
    mark, saved = row.get('k1_mark'), row.get('k1_receipt')
    if not isinstance(mark, str) or not isinstance(saved, str):
        return False
    if mark == LEGACY_MARK:
        digest = saved
    else:
        text, _, digest = saved.rpartition(RECEIPT_SEPARATOR)
        if text != mark or not (mark == MARK or mark.startswith(MARK + ' | reading:')):
            return False
    return (eligible(row) and row.get('k1_status') == 'ACCEPT' and bool(row.get('k1'))
            and len(digest) == 64 and all(c in '0123456789abcdef' for c in digest)
            and ('witness' in row) == ('k1_witness' in row)
            and row.get('witness') == row.get('k1_witness'))


def receipt(q, shared, row):
    """Invalidate stale reports after editing the input, answer or certificate.
    This is a consistency check, not authentication of an untrusted archive.
    """
    fields = ('q', 'status', 'answer', 'value', 'option', 'level', 'basis', 'conventions', 'k1')
    if 'witness' in row:
        fields += ('witness',)
    data = [SHA256, q.qid, getattr(shared, 'raw', []), q.lines, [row.get(k) for k in fields]]
    # Old receipts hash exactly the original fields. For a new receipt derive
    # the wording from the question, never from a saved reading.
    prefix = ''
    if row.get('k1_mark') != LEGACY_MARK:
        text = mark_for(q)
        data.append(text)
        prefix = text + RECEIPT_SEPARATOR
    return prefix + hashlib.sha256(json.dumps(data, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def source_ok(q, shared):
    # Invalid statements can be absent from q.lines, which feeds the receipt.
    from .program import conventions_of, slips_of
    return not (getattr(q, 'broken', None) or q.windows or any(s.startswith('bound ') for _, s in q.lines)
                or slips_of(q, shared) or conventions_of(q))


def coverage(shared, questions, rows):
    ids = [q.qid for q in questions]
    if not ids or len(set(ids)) != len(ids) or ids != [r['q'] for r in rows]:
        raise ValueError('need one ordered row per distinct question and a nonempty corpus')
    counts = dict(rows=len(rows), eligible=0, independent=0, exported=0, checked=0, open=0, rejected=0)
    for q, row in zip(questions, rows):
        if row.get('k1_mark') or row.get('k1_status') == 'ACCEPT':
            if not (source_ok(q, shared) and marked(row) and row['k1_receipt'] == receipt(q, shared, row)):
                raise ValueError('inconsistent K1 mark for ' + q.qid)
        if eligible(row):
            counts['eligible'] += 1
            counts['independent'] += row.get('confirmed') == 'independent'
            counts['exported'] += bool(row.get('k1'))
            counts['checked'] += marked(row)
            counts['open'] += row.get('k1_status') == 'OPEN'
            counts['rejected'] += row.get('k1_status') == 'REJECT'
    return counts
