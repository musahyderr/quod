"""Every worked example in docs/EXAMPLES.md runs and prints the answer and level written below it."""
import os, re, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from quod import program

ROOT = os.path.join(os.path.dirname(__file__), '..')
text = open(os.path.join(ROOT, 'docs', 'EXAMPLES.md'), encoding='utf-8').read()
blocks = re.findall(r'```\n(question [^`]*?\nend)\n```\nResult: ([^\n]*)', text)
fails = 0


def report(ok, name, got):
    global fails
    print(('ok   ' if ok else 'FAIL ') + name + ('' if ok else ' -> %r' % (got,)))
    fails += not ok


report(len(blocks) == text.count('question E'), 'every example has a result line', len(blocks))
for src, want in blocks:
    shared, qs = program.parse_program(src + '\n', 'examples')
    r = program.run_question(qs[0], shared)
    if want.strip() == 'no solution':
        ok = r['status'] != 'ANSWERED' and 'no solution' in str(r.get('detail') or '')
    else:
        m = re.fullmatch(r'`(.*)` (\w+)', want.strip())
        ok = bool(m) and r['status'] == 'ANSWERED' and r['answer'] == m.group(1) and r['level'] == m.group(2)
    report(ok, src.split('\n')[0], (r['status'], r['answer'], r['level'], r.get('detail')))

print('%d failed' % fails)
sys.exit(1 if fails else 0)
