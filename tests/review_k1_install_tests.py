"""Use --installed with the clean venv interpreter, outside the checkout."""
import json
from pathlib import Path
import subprocess
import sys
import sysconfig
import tempfile

root = Path(__file__).resolve().parents[1]
src = root / 'tests/review/k1_install.flk'
installed = sys.argv[1:] == ['--installed']
if not installed:
    sys.path.insert(0, str(root))

import quod
from quod import k1status
from quod.final_check import label, trust
from mcp_server import verdict
from mcp_claim import judge

bad = []


def check(name, ok):
    print('ok' if ok else 'FAIL', name)
    if not ok:
        bad.append(name)


if installed:
    from importlib.metadata import distribution
    dist = distribution('quod')
    paths = {p.as_posix() for p in dist.files}
    check('installed module', Path(quod.__file__).resolve().is_relative_to(Path(sysconfig.get_path('purelib'))))
    check('wheel owns pinned checker', 'kernel/k1/kernel.py' in paths and k1status.frozen())
    cli = [str(Path(sysconfig.get_path('scripts')) / ('quod.exe' if sys.platform == 'win32' else 'quod'))]
else:
    cli = [sys.executable, '-I', '-B', str(root / 'run.py')]

with tempfile.TemporaryDirectory() as tmp:
    path = Path(tmp) / 'demo.flk'
    path.write_bytes(src.read_bytes())
    rows = list(map(json.loads, subprocess.check_output(cli + [str(path)], cwd=tmp).splitlines()))
    view = subprocess.check_output(cli + ['--read', str(path), 'fraction'], cwd=tmp).decode('utf8')
check('complete replies', [r['q'] for r in rows] == ['fraction', 'cover', 'roots', 'untouched'])
check('correct fraction', rows[0]['answer'] == '1/3' and rows[0]['level'] == 'EXACT')
check('reader one confirmation', view.count('checked by K1 — only the maths of the code as written') == 1
      and view.count('checked by K1') == 1 and 'Independently confirmed' not in view)
for row in rows[:3]:
    name = row['q']
    check(name + ' mark', row.get('k1_mark') == 'checked by K1 — only the maths of the code as written' and row.get('k1_status') == 'ACCEPT')
    check(name + ' label', row['label'] == row['level'] + ' (checked by K1 — only the maths of the code as written)')
    check(name + ' trust', row['trust'] == 'proved, independently confirmed')
    check(name + ' MCP', verdict(row) == 'PROVED (independently confirmed)')
check('MCP reason', 'not independently confirmed' not in judge(rows[2], '2')[1])
check('final check provenance kept', rows[1]['confirmed'] == 'engine-only')
check('ordinary result unchanged', rows[-1].get('k1_mark') is None
      and rows[-1]['label'] == 'EXACT (independently confirmed)')
for field, value in [('k1_status', 'OPEN'), ('k1_status', 'REJECT'), ('k1_receipt', ''), ('level', 'TESTED'),
                     ('basis', 'integer'), ('typed', True), ('elimination', True)]:
    altered = dict(rows[1], **{field: value})
    check('no stale mark ' + field, 'K1' not in label(altered)
          and trust(altered) != 'proved, independently confirmed')
sys.exit(int(bool(bad)))
