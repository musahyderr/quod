"""The restatement and reader views now live in quod/explain.py, so that an installed quod has them; this file keeps the old path
(`python tools/explain.py ...` and `import tools.explain`)."""
import os
import runpy
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if __name__ == '__main__':
    sys.path.insert(0, ROOT)
    runpy.run_module('quod.explain', run_name='__main__')
else:
    sys.path.insert(0, ROOT)
    from quod import explain as _module
    sys.modules[__name__] = _module
