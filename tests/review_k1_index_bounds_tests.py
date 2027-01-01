"""Index bounds must hold even when the other layer is bypassed."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from quod import k1runner, k1values, program

bad = []
for j, value, valid in [(-3, 2, False), (-1, 8, False), (0, 2, True), (2, 8, True), (3, 8, False)]:
    shared, (q,) = program.parse_program(f'question cell\nanswer [2,4,8][{j}]\nend')
    row = program.run_question(q, shared)
    ok = (row['status'] == 'ANSWERED' and row['answer'] == str(value) if valid
          else row['status'] != 'ANSWERED' and 'out of range' in row.get('detail', ''))
    cert = k1values.certificate(['finite', ['index', ['list', 2, 4, 8], j]], value)
    replay = k1runner.replay(cert['query'], cert['proof'])
    for part, passed in [('evaluator', ok), ('kernel', replay == ('ACCEPT' if valid else 'REJECT'))]:
        print('ok' if passed else 'FAIL', part, j)
        if not passed:
            bad.append((part, j))
sys.exit(int(bool(bad)))
