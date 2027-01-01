"""K1 replay and refusal controls for sorted-pair."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from k1_review_case import Cases

c = Cases("k1_sorted_pair")
c.mark('high', 2)
c.mark('low', -2)
c.skip('wide')
c.skip('many')
c.damage('high', 'replace by smaller member', lambda s: s.update(result=[1, 1]), '1')
c.transplant('low', 'var x in [-10,10]\ngiven sort([x,1])[1]=-2\nfind v = value x\nanswer v')
c.finish()
