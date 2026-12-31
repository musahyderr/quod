"""High findings M01 (duplicate question ids) of the audit at 81321db."""
import sys
sys.path.insert(0, '.')
from quod import program

FAILED = []


def expect(name, ok, got):
    print('%s %s' % ('PASS' if ok else 'FAIL', name), '' if ok else got)
    if not ok:
        FAILED.append(name)


# M01: two questions with one id: neither may be answered, since results and restatements are matched by id
sh, qs = program.parse_program('question 7\nanswer 1\nend\nquestion 7\nanswer 2\nend\nquestion 8\nanswer 3\nend\n', 't')
rs = [program.run_question(q, sh) for q in qs]
expect('M01 both questions with id 7 refused', all(r['status'] != 'ANSWERED' for r in rs[:2]), [(r['status'], r.get('answer')) for r in rs])
expect('M01 the question with id 8 still answers 3', rs[2]['status'] == 'ANSWERED' and rs[2]['answer'] == '3', rs[2])
# M05: agreement means the same option AND the same value, never only the same position
sys.path.insert(0, '.')
import json
import mcp_server
X = lambda *a: (lambda v: json.loads(v) if isinstance(v, str) else v)(mcp_server.cross_check_translations(*a))
A = 'question 1\nvar x in [0, 10]\ngiven 2x = 8\nfind v = value x\nanswer v\noptions 4 | 5 | 6\nend\n'
B = 'question 1\nvar x in [0, 10]\ngiven 2x = 10\nfind v = value x\nanswer v\noptions 5 | 4 | 6\nend\n'  # options reordered: option 1 is 5 here
r = X(A, B, '1')
expect('M05 same option position, different values: not AGREE', r.get('result') != 'AGREE', r)
r = X(A, 'question 1\nvar y in [0, 10]\ngiven y + 1 = 5\nfind w = value y\nanswer w\noptions 4 | 5 | 6\nend\n', '1')
expect('M05 control: same option and same value agree', r.get('result') == 'AGREE', r)
sh, qs = program.parse_program('question 2\nreading A: answer 4\nreading A: options 4 | 5\nreading B: answer 5\n'
                               'reading B: options 5 | 4\nend\n', 't')
r = program.run_question(qs[0], sh)
expect('M05 readings choosing different values are not one answer', not (r['status'] == 'ANSWERED' and r.get('detail') == 'every reading gives the same answer'), r)
# M03: echoing a list or complex answer that holds an enclosure never proves it
import mcp_claim
for v in ('[1.41421356237 (+/- 2.3e-12), 3]', '[[1.41421356237 (+/- 2.3e-12)], 3]', '1.41421356237 (+/- 2.3e-12) + 1 i'):
    verdict = mcp_claim.compare(v, v)[0]
    expect('M03 echo of %s is not proved' % v, verdict != mcp_claim.CORRECT, verdict)
expect('M03 control: an exact list echoed is proved', mcp_claim.compare('[6, 3]', '[6, 3]')[0] == mcp_claim.CORRECT, None)
# M02: a file-level constant the question uses counts as a number by hand; unused or shadowed ones do not
from quod import derived
sh, qs = program.parse_program('let a = 414\nb := a + 3\nc := 999\nquestion 1\nanswer b + 1\nend\nquestion 2\na := 5\nanswer a\nend\n', 't')
expect('M02 shared 414 used through b is flagged', '414' in derived.hand_numbers(qs[0], 'How many?', sh)[0], derived.hand_numbers(qs[0], 'How many?', sh))
expect('M02 unused shared 999 is not flagged', '999' not in derived.hand_numbers(qs[0], 'How many?', sh)[0], None)
expect('M02 a local a shadows the shared one', derived.hand_numbers(qs[1], 'How many?', sh)[0] == ['5'], derived.hand_numbers(qs[1], 'How many?', sh))
# B07: the benchmark scorer compares two exact rationals exactly, not with the tolerance meant for decimals
sys.path.insert(0, 'bench')
import soundness
row = lambda a: {'status': 'ANSWERED', 'answer': a}
expect('B07 1/3 against 33333334/100000001 is WRONG', soundness.verdict('1/3', row('33333334/100000001')) == 'WRONG', None)
expect('B07 1/3 against 2/6 is right', soundness.verdict('1/3', row('2/6')) == 'right', None)
expect('B07 exact decimal outside the bar is wrong',
       soundness.verdict('0.333333333', row('0.333333333333 (+/- 1.0e-12)')) == 'WRONG', None)
expect('B07 rational inside the bar is right',
       soundness.verdict('1/3', row('0.333333333333 (+/- 1.0e-12)')) == 'right', None)
# B01 (the key loader of the exam benchmark) is not part of this repository
# review: options written on reading lines are found; when no table can be read, the pair is not called a disagreement
r = {'option': 2}
expect('review chosen reads a reading-level table', mcp_server.chosen(r, 'question m\nreading A: pick OPT = 45\nreading A: options 40 | 45\nend\n', 'm') == '45',
       mcp_server.chosen(r, 'question m\nreading A: options 40 | 45\nend\n', 'm'))
print('%d failed: %s' % (len(FAILED), ', '.join(FAILED)))
sys.exit(1 if FAILED else 0)
