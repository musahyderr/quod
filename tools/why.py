"""Debug helper: run one question with a short time limit and report solver statistics."""
import sys, os, collections
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from quod import program, solve

def main(path, qid, limit=10):
    program.TIME_LIMIT = float(limit)
    sh, qs = program.parse_program(open(path, encoding='utf-8').read())
    q = [q for q in qs if q.qid == qid][0]
    stats = collections.Counter()
    orig = solve.Solver.check
    def chk(self, env, ev):
        st = orig(self, env, ev)
        stats[st] += 1
        if st != 'out':
            key = tuple(round(env[v.name].lo, 2) for v in self.reals)
            stats[('live',) + key] += 1
        return st
    solve.Solver.check = chk
    origs = solve.Solver.specialize
    def spec(self, asg):
        origs(self, asg)
        stats['newton_' + str(bool(self.newton))] += 1
        if self.newton:
            stats['used_' + ','.join(self.reals[j].name for j in self.newton[2])] += 1
            stats['residuals_%d' % len(self.newton[0])] += 1
    solve.Solver.specialize = spec
    r = program.run_question(q)
    print(r.get('status'), r.get('detail'), r.get('value'))
    for k, v in stats.most_common(14):
        print(k, v)

if __name__ == '__main__':
    main(*sys.argv[1:])
