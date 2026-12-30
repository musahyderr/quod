"""The question-to-program mismatch flags now live in quod/mismatch.py, so that an installed quod has them; this file keeps the old path
(`python tools/mismatch.py ...` and `import tools.mismatch`)."""
import os
import runpy
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if __name__ == '__main__':
    sys.path.insert(0, ROOT)
    runpy.run_module('quod.mismatch', run_name='__main__')
else:
    sys.path.insert(0, ROOT)
    from quod import mismatch as _module
    sys.modules[__name__] = _module
