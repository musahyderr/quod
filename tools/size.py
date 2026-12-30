"""Program size per question: code lines and tokens (comments, notes and options excluded)."""
import sys, os, re
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from quod.parse import tokenize

def measure(path):
    qs, cur = {}, None
    for line in open(path, encoding='utf-8'):
        s = line.strip()
        if s.startswith('question '):
            cur = s[9:]; qs[cur] = [0, 0]; continue
        if cur is None or not s or s.startswith('#') or s == 'end' or s.startswith(('options ', 'note ', 'integer')):
            continue
        qs[cur][0] += 1
        try:
            qs[cur][1] += len(tokenize(s)) - 1
        except Exception:
            qs[cur][1] += len(s.split())
    return qs

if __name__ == '__main__':
    for p in sys.argv[1:]:
        qs = measure(p)
        L = sum(v[0] for v in qs.values()); T = sum(v[1] for v in qs.values())
        print('%s: %d questions, %d lines, %d tokens, %.1f lines/q, %.0f tokens/q' % (os.path.basename(p), len(qs), L, T, L / len(qs), T / len(qs)))
