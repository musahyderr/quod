"""The probability vocabulary of stdlib.flk: hand-computed answers, and misuse that must give no answer."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from quod import program

DICE = 'S := tuples(1..6, 2)\n'
# name: (program lines, answer worked out by hand)
GOOD = {
    'dice sum': (DICE + 'answer prob_of(list(w for w in S if w[0] + w[1] = 7), S)', '1/6'),
    'two aces': ('S := subsets(1..52, 2)\nanswer prob_of(list(h for h in S if h[0] <= 4 and h[1] <= 4), S)', '1/221'),
    'given first even': (DICE + 'A := list(w for w in S if w[0] + w[1] = 8)\nB := list(w for w in S if mod(w[0], 2) = 0)\nanswer prob_given(A, B, S)', '1/6'),
    'independent': (DICE + 'A := list(w for w in S if mod(w[0], 2) = 0)\nB := list(w for w in S if w[0] + w[1] = 7)\nanswer indep_events(A, B, S)', 'true'),
    'five coins': ('answer binom_pmf(5, 1/2, 2)', '5/16'),
    'die moments': ('X := list(k for k in 1..6)\np := list(1/6 for k in 1..6)\nanswer [expectation(X, p), variance_of(X, p)]', '[7/2, 35/12]'),
    'two boxes': ('answer bayes([1/2, 1/2], [3/5, 1/5], 0)', '3/4'),
    'no neighbours': ('S := subsets(1..10, 3)\nanswer prob_of(list(s for s in S if s[1] > s[0] + 1 and s[2] > s[1] + 1), S)', '7/15'),
    'binomial moments': ('answer [binom_mean(10, 1/3), binom_var(10, 1/3), total_prob([1/4, 3/4], [1, 1/3])]', '[10/3, 20/9, 1/2]'),
    'choose arrange': ('answer [nCr(5, 2), nPr(5, 2)]', '[10, 20]'),
}
BAD = {
    'sums are not equally likely': DICE + 'T := list(w[0] + w[1] for w in S)\nanswer prob_of(list(t for t in T if t = 7), T)',
    'event outside the space': 'answer prob_of([1, 7], list(k for k in 1..6))',
    'event listed twice': 'answer prob_of([1, 1], list(k for k in 1..6))',
    'weights not summing to 1': 'answer expectation([1, 2], [1/2, 1/3])',
    'negative weight': 'answer variance_of([1, 2], [3/2, -1/2])',
    'p above 1': 'answer binom_pmf(5, 3/2, 2)',
    'more favourable than total': 'answer prob(7, 6)',
    'impossible condition': 'answer prob_given([1], [], list(k for k in 1..6))',
    'prior not a partition': 'answer bayes([1/2, 1/4], [1, 1], 0)',
    'likelihood above 1': 'answer bayes([1/2, 1/2], [2, 1], 0)',
}


def run(body):
    shared, qs = program.parse_program('question p\n%s\nend\n' % body)
    return program.run_question(qs[0], shared)


def main():
    bad = []
    for name, (body, want) in GOOD.items():
        r = run(body)
        if (r['status'], r['answer'], r.get('confirmed')) != ('ANSWERED', want, 'independent') or r['level'] not in ('EXACT', 'EXHAUSTIVE'):
            bad.append('%s: %s' % (name, r))
    for name, body in BAD.items():
        r = run(body)
        if r['status'] == 'ANSWERED' or r.get('answer') is not None:
            bad.append('%s must give no answer: %s' % (name, r))
    for line in bad:
        print('BAD', line)
    print('FAILED %d' % len(bad) if bad else 'ALL PASSED')
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
