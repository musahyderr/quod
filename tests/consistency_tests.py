"""A `given` is a condition the question states, also when it has no unknown: data that must be consistent (72% +
65% - 30% at most 100%). A false one means the question has no answer, never that it is skipped. (Translator test T1,
Q21: the survey figures imply 107%; a program with `given sport + music - both_ <= 100` and no `var` answered -7,
"Proved exactly".)"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from quod import program, reader

failed = 0


def run(body):
    sh, (q,) = program.parse_program('question t\n%s\nend\n' % body, 't')
    return program.run_question(q, sh)


def report(ok, what, extra=''):
    global failed
    failed += not ok
    print('ok  ' if ok else 'FAIL', what, '' if ok else extra)


SURVEY = 'sport := %d\nmusic := 65\nboth_ := 30\ngiven sport + music - both_ <= 100\nanswer 100 - (sport + music - both_)'
r = run(SURVEY % 72)
report(r['status'] != 'ANSWERED' and r.get('refuted') and any('No solution' in x for x in reader.lines(r)),
       'false condition without unknowns: no solution', (r['status'], r['answer'], r.get('detail')))
r = run(SURVEY % 52)
report(r['status'] == 'ANSWERED' and r['answer'] == '13', 'true condition without unknowns: answered', (r['status'], r['answer']))
r = run('p := 3/5\nq := 3/5\ngiven p + q <= 1\nanswer 1 - p - q')
report(r['status'] != 'ANSWERED' and r.get('refuted'), 'probabilities of exclusive events over 1: no solution', (r['status'], r['answer']))
r = run('var x in R\ngiven 1 > 2\ngiven x = 1\nfind s = solutions x\nanswer s')
report(r['status'] != 'ANSWERED' or r['answer'] == '[]', 'false constant condition beside an unknown', (r['status'], r['answer']))
r = run('a := 3\nb := 4\nc := 8\ngiven a + b > c\nanswer a + b + c')
report(r['status'] != 'ANSWERED' and r.get('refuted'), 'triangle inequality fails: no triangle', (r['status'], r['answer']))
r = run('answer 2 + 2')
report(r['status'] == 'ANSWERED' and r['answer'] == '4', 'no condition: unchanged', (r['status'], r['answer']))
print('%d failed' % failed)
sys.exit(1 if failed else 0)
