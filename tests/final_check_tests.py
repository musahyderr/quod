"""The final checker (quod/final_check.py). Planted bugs in engine files must not pass at their level.

Each mutant is a copy of quod/ with one edit. The engine alone (program.run_readings) must then ship a wrong answer
above TESTED, or the mutant proves nothing; the shipped result (program.run_question) must be refused or downgraded.
The unmutated engine must keep every level."""
import json
import os
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

INV_OLD = "                return x\n        d = self.b_det(a)\n"
INV_NEW = "                return [[v + 1 for v in r] for r in x]\n        d = self.b_det(a)\n"
SOLVE_OLD = "return [r[0] for r in x]\n        d = self.b_det(a)"
SOLVE_NEW = "return [r[0] + 1 for r in x]\n        d = self.b_det(a)"

Q = {
    'match': 'question match\nanswer 3/4 + 1/4\noptions 1 | 2\nend\n',
    'comb': 'question comb\nanswer C(10, 3)\noptions 120 | 121\nend\n',
    'dot': 'question dot\nanswer dot([1, 2, 3], [4, 5, 6])\noptions 14 | 32\nend\n',
    'gcd': 'question gcd\nanswer gcd(84, 126)\ninteger\nend\n',
    'int': 'question int\nanswer floor(100/7)\ninteger\nend\n',
    'count': 'question count\nvar n in 1..50\ngiven mod(n, 7) = 3\nfind c = count\nanswer c\ninteger\nend\n',
    'subsets': 'question subsets\nanswer count(s for s in subsets(1..10, 3) if s[1] = 5)\noptions 20 | 19\nend\n',
    'sqrt': 'question sqrt\nanswer exp(2) > 7.4\nend\n',
    'sum': 'question sum\nanswer sum(k^2 for k in 1..20)\ninteger\nend\n',
    # two readings: A gives option 1, B option 2; the bug refutes A, which alone would select B
    'refuted': 'question refuted\nreading A: answer 2 + 3\nreading B: answer 2*3\noptions 5 | 6\nend\n',
    'several': 'question several\nvar n in 1..9\nreading A: given 2n = 10\nreading B: given 3n = 9\nfind v = value n\nanswer v\ninteger\nend\n',
    'nosol': 'question nosol\nvar n in 1..9\nreading A: given 2n = 10\nreading B: given 3n = 9\nfind v = value n\nanswer v\ninteger\nend\n',
    'expect': 'question expect\nreading A: answer 1/2\nreading B: answer 1/3\nexpect probability\nend\n',
    'linear': 'question linear\nvar x, y in R\ngiven x + y = 10\ngiven x - y = 4\nfind v = value x*y\nanswer v\noptions 21 | 24\nend\n',
    # true refutations: the one surviving reading must stay confirmed
    'alone_option': 'question alone_option\nreading A: answer 2 + 3\nreading B: answer 2 + 5\noptions 5 | 6\nend\n',
    'alone_solve': 'question alone_solve\nvar n in 1..9\nreading A: given 2n = 10\nreading B: given 2n = 11\nfind v = value n\nanswer v\ninteger\nend\n',
    'alone_bound': 'question alone_bound\nreading A: answer 1/2\nreading B: answer 3/2\nexpect probability\nend\n',
    'unchecked': 'question unchecked\nanswer limit(sin(x)/x, x, 0) > 1/2\nend\n',
    'alone_check': 'question alone_check\nreading A: n := 5\nreading B: n := 7\ncheck mod(ANS, 7) = 0\nanswer n\ninteger\nend\n',
    # the refutation of reading A needs completeness of x^2 = 16, which is not re-checked
    'lone': 'question lone\nvar x in [0, 10]\ngiven x^2 = 16\nreading A: given x > 5\nreading B: given x > 3\nfind v = value x\nanswer v\ninteger\nend\n',
    'integ': 'question integ\nanswer integral(3*x^2, x, 0, 2)\noptions 8 | 9\nend\n',
    'kink': 'question kink\nanswer integral(abs(x - 1) + sqrt(x), x, 0, 4)\noptions 31/3 | 34/3\nend\n',
    'inverse': 'question inverse\nanswer trace(inv([[2, 1], [1, 1]]))\noptions 3 | 4\nend\n',
    'system': 'question system\nanswer sum(linsolve([[2, 1], [1, 3]], [3, 5]))\noptions 11/5 | 12/5\nend\n',
    'slope': 'question slope\nanswer deriv(x^3, x, 2)\noptions 12 | 13\nend\n',
    'zeros': 'question zeros\nanswer sum(roots(x^2 - 5x + 6, x))\noptions 5 | 6\nend\n',
    'selection': 'question selection\nreading A: answer 1 + 1\nreading B: answer 1 + 2\nend\n',
}

HYPER = "ode y(x): y' = -y/x, y(2) = 3\n"
# differential equations: the engine's own level is TESTED, so a planted bug only has to change the answer
ODE_Q = {
    'ode_first': 'question ode_first\n' + HYPER + 'answer y(4)\nend\n',
    'ode_second': "question ode_second\node y(x): y'' = -y, y(0) = 0, y'(0) = 1\nanswer y(pi/2)\noptions 1 | 2\nend\n",
    'ode_truth': "question ode_truth\node y(x): y' = y, y(0) = 1\nanswer y(1) > 2.718\nend\n",
}
Q.update(ODE_Q)
ODE_MUTANTS = {
    'ode initial value shifted': ('ode_first', 'solve.py', 'for v in self.inits]', 'for v in self.inits][:0] + [I.of(ev.ev(v, {})).mid * 1.001 for v in self.inits]'),
    'ode right side scaled': ('ode_first', 'solve.py', 'r = I.of(creal(ev.ev(self.rhs, env))).mid\n', 'r = I.of(creal(ev.ev(self.rhs, env))).mid * 1.001\n'),
    'ode slope scaled': ('ode_second', 'solve.py', 'return [ys[1], r] if', 'return [ys[1] * 1.001, r] if'),
    'ode enclosure moved': ('ode_truth', 'solve.py', 'res.append(I(a - err, a + err))', 'res.append(I(a - 0.01 - err, a - 0.01 + err))'),
}

# name: (question, file, old, new)
MUTANTS = {
    'option comparison flipped': ('match', 'program.py', 'r = ans == ov', 'r = ans != ov'),
    'comb off by one': ('comb', 'evaluate.py', 'math.comb(n, k) if', 'math.comb(n, k) + 1 if'),
    'dot drops a term': ('dot', 'evaluate.py', 'for a, b in zip(u, v)])', 'for a, b in zip(u[:2], v)])'),
    'gcd perturbed': ('gcd', 'evaluate.py', 'math.gcd(*[self.as_int(x) for x in xs])', 'math.gcd(*[self.as_int(x) for x in xs]) // 2'),
    'integer answer shifted': ('int', 'program.py', 'return answered(v, None, str(int(v)))', 'return answered(v, None, str(int(v) + 1))'),
    'count over by one': ('count', 'program.py', 'return Fraction(len(solver.solutions()))', 'return Fraction(len(solver.solutions()) + 1)'),
    'a subset skipped': ('subsets', 'evaluate.py', 'return [list(c) for c in itertools.combinations(s, self.as_int(k))]',
                         'return [list(c) for c in itertools.combinations(s, self.as_int(k))][::2]'),
    'interval exp wrong': ('sqrt', 'interval.py', 'return I(max(0.0, _dn(_safe(math.exp, x.lo), U)), _up(_safe(math.exp, x.hi), U))',
                           'return I(max(0.0, _dn(_safe(math.exp, x.lo), U)) + 0.02, _up(_safe(math.exp, x.hi), U) + 0.02)'),
    'sum ends early': ('sum', 'program.py', "        ans = evaluate(q.answer, env)\n        took",
                       "        ans = evaluate(q.answer, env) - 400\n        took"),
    'refutation always true for one option': ('refuted', 'program.py', '            if len(cands) == 1:\n',
                                              '            if cands == [0]:\n                cands = []\n            if len(cands) == 1:\n'),
    'several values invented': ('several', 'program.py', 'if len(distinct) == 1:\n', 'if len(distinct) == 1 and distinct != {5}:\n'),
    'solutions lost': ('nosol', 'program.py', "vals = solver.values(body)\n", "vals = solver.values(body)\n        vals = [v for v in vals if v != 5]\n"),
    'bound always fails': ('expect', 'guard.py', 'def expectation(kind, v, evaluate):\n',
                           'def expectation(kind, v, evaluate):\n    if v == Fraction(1, 2):\n        return False\n'),
    'linear answer shifted': ('linear', 'program.py', "        ans = evaluate(q.answer, env)\n        took",
                              "        ans = evaluate(q.answer, env) + 3\n        took"),
    'integral shifted': ('integ', 'evaluate.py', 'return res if sign == 1 else -res\n\n    def blows_up',
                         'return (res if sign == 1 else -res) + I(1.0)\n\n    def blows_up'),
    'piecewise integral shifted': ('kink', 'evaluate.py', 'return res if sign == 1 else -res\n\n    def blows_up',
                                   'return (res if sign == 1 else -res) + I(1.0)\n\n    def blows_up'),
    'inverse perturbed': ('inverse', 'evaluate.py', INV_OLD, INV_NEW),
    'linsolve perturbed': ('system', 'evaluate.py', SOLVE_OLD, SOLVE_NEW),
    'derivative perturbed': ('slope', 'evaluate.py', 'e = _cached_d(self.defs, self.lets, body, xname[1], n, guard)\n',
                             "e = _cached_d(self.defs, self.lets, body, xname[1], n, guard)\n        e = ('bin', '+', e, ('num', Fraction(1)))\n"),
    'a root lost': ('zeros', 'evaluate.py', 'def sp_roots(self, args, env):', 'def sp_roots(self, args, env):\n        return [Fraction(3), Fraction(3)]\n\n    def old_roots(self, args, env):'),
    'disagreeing readings merged': ('selection', 'program.py', "len({(r['answer'], _chosen(r)) for _, r in runs}) == 1:", "len({(r['answer'], _chosen(r)) for _, r in runs}) >= 1:"),
}

CHILD = '''
import json, sys
sys.path.insert(0, sys.argv[1])
from quod import program
shared, qs = program.parse_program(open(sys.argv[2], encoding='utf-8').read())
assert program.__file__.startswith(sys.argv[1]), program.__file__
print(json.dumps({'raw': program.run_readings(qs[0], shared), 'out': program.run_question(qs[0], shared)}))
'''

BAD = []
sys.path.insert(0, ROOT)


def run(tmp, name, edit=None):
    d = tempfile.mkdtemp(dir=tmp)
    shutil.copytree(os.path.join(ROOT, 'quod'), os.path.join(d, 'quod'), ignore=shutil.ignore_patterns('__pycache__', 'checker_cpp'))
    if edit:
        file, old, new = edit
        path = os.path.join(d, 'quod', file)
        text = open(path, encoding='utf-8').read()
        assert text.count(old) == 1, '%s: %r occurs %d times' % (file, old, text.count(old))
        open(path, 'w', encoding='utf-8', newline='\n').write(text.replace(old, new))
    qf = os.path.join(d, 'q.flk')
    open(qf, 'w', encoding='utf-8').write(Q[name])
    p = subprocess.run([sys.executable, '-I', '-B', '-c', CHILD, d, qf], capture_output=True, text=True, timeout=300)
    assert p.returncode == 0, p.stderr[-2000:]
    return json.loads(p.stdout.splitlines()[-1])


def short(r):
    return (r['status'], r['answer'], r['level'])


def report(name, ok, detail=''):
    print('%s %s %s' % ('ok ' if ok else 'BAD', name, '' if ok else detail[:600]))
    if not ok:
        BAD.append(name)


def passes(r):
    return r['status'] == 'ANSWERED' and r['level'] != 'TESTED'


# the checker alone: (question, engine record, verdict)
DIRECT = [
    ('answer integral(floor(x), x, 0, 3)', '3', 'confirmed'),
    ('answer integral(max(x, 1 - x), x, 0, 1)', '3/4', 'confirmed'),
    ('answer integral(cases(x < 1, x, 2), x, 0, 2)', '5/2', 'confirmed'),
    ('f(t) := t^2\nanswer integral(f(x), x, 0, 1) + integral(1, x, 2, 0)', '-5/3', 'confirmed'),
    ('answer integral(x^2, x, 0, 1)', '1/2', 'contradicted'),
    ('answer integral(1/x, x, -1, 1)', '0', 'unchecked'),
    ('answer integral(1/x^2, x, -1, 1)', '-2', 'unchecked'),
    ('answer integral(sqrt(x)*sqrt(x), x, -1, 1)', '0', 'unchecked'),
    ('answer integral(ln(x), x, -2, -1)', '0', 'unchecked'),
    ('answer integral(sin(x)/x, x, -1, 1)', '2', 'unchecked'),
    ('answer integral(exp(-x), x, 0, inf)', '1', 'unchecked'),
    ('answer det(inv([[2, 0], [0, 4]]))', '1/8', 'confirmed'),
    ('answer inv([[1, 1], [1, 1]])[0][0]', '1', 'unchecked'),
    ('answer linsolve([[1, 1], [1, -1]], [3, 1])', '[2, 1]', 'confirmed'),
    ('answer linsolve([[1, 1], [1, -1]], [3, 1])', '[1, 2]', 'contradicted'),
    ('answer deriv(sin(x)*exp(x), x, 0)', '1', 'confirmed'),
    ('answer deriv(x^4, x, 1, 3)', '24', 'confirmed'),
    ('answer deriv(abs(x), x, 0)', '0', 'unchecked'),
    ('answer deriv(sqrt(x), x, 0)', '0', 'unchecked'),
    ('answer deriv(floor(x), x, 1)', '0', 'unchecked'),
    ('answer deriv(floor(x), x, 1/2)', '0', 'confirmed'),
    ('answer roots(x^2 - 5x + 6, x)', '[2, 3]', 'confirmed'),
    ('answer roots(x^2 - 5x + 6, x)', '[2]', 'contradicted'),
    ('answer roots((x^2 - 2)*(x - 1)^2, x, 0, 3)[1]^2', '2', 'confirmed'),
    ('answer len(roots(x^2 + 1, x))', '0', 'confirmed'),
    ('answer roots(sin(x), x, 1, 4)[0] > 3', 'true', 'unchecked'),
    ('answer ln(e^2) + log(8, 2)', '5', 'confirmed'),
    ('answer cot(pi/4) + sec(0) + csc(pi/2)', '3', 'confirmed'),
    ('answer len(concat([1], [2, 3])) + num(6/8) + den(6/8)', '10', 'confirmed'),
    ('answer vp(48, 2) + len(pairs([1, 2], [3, 4, 5]))', '10', 'confirmed'),
    ('answer count(n for n in 1..30 if isprime(n))', '10', 'confirmed'),
    ('answer rank([[1, 2], [2, 4]]) + mean([1, 2, 6]) + variance([1, 3])', '5', 'confirmed'),
    ('answer pos([3, 1, 2], 2) + require(1 < 2, 5)', '7', 'confirmed'),
    ('answer require(2 < 1, 5)', '5', 'unchecked'),
    ('answer linsolve([[sqrt(2), 0], [0, 1]], [2, 3])[0]^2', '2', 'confirmed'),
    ('answer linsolve([[sqrt(2), 2], [1, sqrt(2)]], [1, 1])[0]', '0', 'unchecked'),
    (HYPER + 'answer y(4)', '3/2', 'confirmed'),
    (HYPER + 'answer y(4)', '1.5001', 'contradicted'),
    (HYPER + 'answer y(1)', '6', 'confirmed'),  # backwards
    (HYPER + 'answer y(2)', '3', 'confirmed'),  # the initial point itself
    (HYPER + 'answer y(-1)', '-6', 'unchecked'),  # across the singular point
    ("ode y(x): y' = y^2, y(0) = 1\nanswer y(2)", '-1', 'unchecked'),  # the solution blows up at 1
    ("ode y(x): y' = y, y(0) = 1\nanswer y(10) > 22026", 'true', 'confirmed'),
    ("ode y(x): y' = -y, y(0) = 1\nanswer y(3) < 0.0498", 'true', 'confirmed'),
    ("ode y(x): y'' = -y, y(0) = 1, y'(0) = 0\nanswer y(pi/3)", '1/2', 'confirmed'),
    ("ode y(t): y' = (t^2 - y)*t, y(pi/2) = (pi^2 - 8)/4\nanswer y(0) > -2.5", 'true', 'confirmed'),
    ("ode x(y): x' = (x - y/sin(x/y))/y, x(1) = pi/2\nanswer cos(x(2)/2)", '0.693147180560 (+/- 1.0e-12)', 'confirmed'),
    ("ode y(x): y' = abs(y - 1), y(0) = 0\nanswer y(1) < 1", 'true', 'confirmed'),
    ("ode y(x): y' = sqrt(y), y(0) = 0\nanswer y(1)", '0', 'unchecked'),  # not unique
]


def direct():
    from quod import final_check, program
    for text, answer, want in DIRECT:
        shared, qs = program.parse_program('question d\n%s\nend\n' % text)
        res = {'status': 'ANSWERED', 'answer': answer, 'level': 'BOUNDED', 'option': None}
        final_check.check(qs[0], shared, res, program.variant, program.stdlib())
        got = {'confirmed': 'confirmed', 'refused': 'contradicted'}.get(res['final'], 'unchecked')
        report('direct %s = %s: %s' % (text.split('answer ')[1], answer, want), got == want, res['final'])


def ode_parse():
    from quod import program
    for text in ("ode y(x): y'' = -y, y(0) = 0, y'(1) = 1", "ode y(x): y'' = -y, y(0) = 0",
                 "ode y(x): y' = y, y'(0) = 1", "ode y(x): y'' = -y, y(0) = 0, y(1) = 1"):
        shared, qs = program.parse_program('question d\n%s\nanswer y(2)\nend\n' % text)
        r = program.run_question(qs[0], shared)
        report('initial conditions refused: %s' % text, r['status'] != 'ANSWERED' and r.get('answer') is None, str(r))


def main():
    from quod.final_check import label
    with tempfile.TemporaryDirectory() as tmp:
        clean = {}
        for name in Q:
            clean[name] = run(tmp, name)
            raw, out = clean[name]['raw'], clean[name]['out']
            if name == 'lone':
                report('an unconfirmed refutation selects nothing', (out['status'], out['answer'], out['level']) == ('INCONCLUSIVE', None, 'TESTED')
                       and out.get('engine', {}).get('answer') == '4', json.dumps(out))
                continue
            report('control %s keeps its result' % name, short(raw)[:2] == short(out)[:2] and raw['level'] == out['level'] and out.get('confirmed') == (None if out['status'] == 'INCONCLUSIVE' else 'engine-only' if name == 'unchecked' else 'independent'), '%s -> %s %s' % (short(raw), short(out), out.get('final')))
        r = run(tmp, 'unchecked')['out']
        r = run(tmp, 'unchecked')['out']
        report('what cannot be re-checked keeps the engine level and says engine-only, with the reason',
               (r['level'], r.get('confirmed')) == ('TESTED', 'engine-only') and r.get('final', '').startswith('not re-checked: limit'), json.dumps(r))
        report('label of an engine-only result', label(r) == 'TESTED (not proved; not independently confirmed: limit)', str(label(r)))
        report('labels of the other kinds', (label(clean['gcd']['out']), label(clean['lone']['out']), label({'status': 'ANSWERED', 'level': 'TESTED', 'confirmed': 'engine-only', 'final': 'not re-checked: x'}))
               == ('EXACT (independently confirmed)', None, 'TESTED (not proved; not independently confirmed: x)'),
               str((label(clean['gcd']['out']), label(clean['lone']['out']))))
        direct()
        ode_parse()
        for label_, (name, *edit) in ODE_MUTANTS.items():
            r = run(tmp, name, edit)
            raw, out, truth = r['raw'], r['out'], clean[name]['raw']
            planted = raw['status'] in ('ANSWERED', 'NO_OPTION') and short(raw)[:2] != short(truth)[:2]
            report('mutant %s' % label_, planted and out['status'] == 'INCONCLUSIVE' and out.get('final') == 'refused',
                   ('NOT PLANTED ' if not planted else '') + 'true %s raw %s out %s %s' % (short(truth), short(raw), short(out), out.get('final')))
        caught = 0
        for label, (name, *edit) in MUTANTS.items():
            r = run(tmp, name, edit)
            raw, out, truth = r['raw'], r['out'], clean[name]['raw']
            planted = (passes(raw) or raw['status'] == 'NO_OPTION' and raw['level'] != 'TESTED') and short(raw)[:2] != short(truth)[:2]
            ok = planted and (not (passes(out) or out['status'] == 'NO_OPTION' and out['level'] != 'TESTED') or short(out)[:2] == short(truth)[:2])
            caught += ok
            report('mutant %s' % label, ok, ('NOT PLANTED ' if not planted else '') + 'true %s raw %s out %s' % (short(truth), short(raw), short(out)))
    print('caught %d/%d' % (caught, len(MUTANTS)))
    print('FAILED %d' % len(BAD) if BAD else 'ALL PASSED')
    return 1 if BAD else 0


if __name__ == '__main__':
    sys.exit(main())
