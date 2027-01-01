"""Exercise actual solver replies, then damage copies at the replay boundary."""
import copy
import json
from pathlib import Path
import sys

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
from quod import k1runner, k1status, program
from quod.k1scalar import printed


class Cases:
    def __init__(self, family):
        src = root / 'tests/review' / (family + '.flk')
        self.shared, qs = program.parse_program(src.read_text(encoding='utf8'), src.name)
        self.questions = {q.qid: q for q in qs}
        self.rows = {q.qid: program.run_question(q, self.shared) for q in qs}
        self.bad = []
        self.seen = set()

    def check(self, name, good):
        print('ok' if good else 'FAIL', name)
        if not good:
            self.bad.append(name)

    def mark(self, name, value):
        self.seen.add(name)
        row = self.rows[name]
        answer = row.get('answer')
        if isinstance(value, str):
            right = answer == value
        elif answer is not None:
            lo, hi = printed(answer)
            right = lo <= value <= hi
        else:
            right = False
        self.check(name + ' answer', row['status'] == 'ANSWERED' and right)
        self.check(name + ' checked', k1status.marked(row))

    def skip(self, name):
        self.seen.add(name)
        self.check(name + ' no mark', not self.rows[name].get('k1_mark'))

    def damage(self, name, why, edit, answer=None):
        row = copy.deepcopy(self.rows[name])
        if 'k1' not in row:
            self.check(why, False)
            return
        proof = row['k1']['proof'].splitlines()
        step = json.loads(proof.pop())
        edit(step)
        row['k1']['proof'] = '\n'.join(proof + [json.dumps(step)])
        if answer is not None:
            row.update(answer=answer, value=answer)
        k1runner.attach(self.questions[name], self.shared, row)
        self.check(why, row.get('k1_status') == 'REJECT' and 'k1_mark' not in row
                   and 'k1_receipt' not in row)

    def transplant(self, name, source):
        row = copy.deepcopy(self.rows[name])
        if 'k1' not in row:
            self.check(name + ' source binding', False)
            return
        shared, (q,) = program.parse_program('question ' + name + '\n' + source + '\nend', 'changed.flk')
        k1runner.attach(q, shared, row)
        self.check(name + ' source binding', row.get('k1_status') in ('REJECT', 'OPEN')
                   and 'k1_mark' not in row and 'k1_receipt' not in row)

    def finish(self):
        assert self.seen == self.questions.keys(), self.seen ^ self.questions.keys()
        sys.exit(int(bool(self.bad)))
