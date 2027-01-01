"""Translation agreement check (ensemble of independent translations).

Usage: python -I -B tools/agree.py PAPER.a.quod PAPER.b.quod [PAPER.c.quod ...] [ids]

Each file is an independent translation of the same paper (different translator, model, or
paraphrase of the question). A question is ACCEPTED only when every translation that produced
an answer gives the SAME answer and at least two did. Otherwise it is DISPUTED (no answer is
submitted). This catches translation errors: Quod checks the computation, not the reading.
"""
import sys, os, json, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
try:
    import psutil
    psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS)
except Exception:
    pass
from quod.isolate import run_file
from quod.program import parse_program, warnings_of


def main(argv):
    files = [a for a in argv if a.endswith(('.quod', '.flk'))]
    ids = [a for a in argv if not a.endswith(('.quod', '.flk'))]
    progs = []
    for f in files:
        shared, qs = parse_program(open(f, encoding='utf-8').read())
        progs.append((os.path.basename(f), f, {q.qid: q for q in qs}))
    allids = ids or sorted(set().union(*[set(p[2]) for p in progs]), key=lambda s: (len(s), s))
    summary = {}
    for qid in allids:
        answers = []
        for name, path, qs in progs:
            q = qs.get(qid)
            if q is None:
                answers.append((name, 'MISSING', None))
                continue
            r = list(run_file(path, {qid}))[-1]
            answers.append((name, r.get('status'), r.get('answer') if r.get('status') == 'ANSWERED' else None))
        got = [a for _, _, a in answers if a is not None]
        if len(got) >= 2 and len(set(got)) == 1:
            verdict, final = 'ACCEPTED', got[0]
        elif len(set(got)) > 1:
            verdict, final = 'DISPUTED', None
        else:
            verdict, final = 'TOO_FEW', None
        summary[qid] = {'verdict': verdict, 'answer': final, 'runs': answers}
        print('Q%-3s %-9s %-8s %s' % (qid, verdict, final, '  '.join('%s:%s' % (n, a if a is not None else s) for n, s, a in answers)), flush=True)
        for name, _, qs in progs:
            for w in warnings_of(qs[qid]) if qid in qs else []:
                print('     WARNING %s: %s' % (name, w.encode('ascii', 'replace').decode()), flush=True)
    acc = sum(1 for v in summary.values() if v['verdict'] == 'ACCEPTED')
    print('accepted %d / %d' % (acc, len(summary)))
    return summary


if __name__ == '__main__':
    main(sys.argv[1:])
