"""FLK_CPPCHECK=required: a certificate the C++ checker skipped or does not support is refused, not passed on with a
note (review of c991dec: optional replay could be skipped silently). With FLK_CPPCHECK=1 the old optional behaviour
stays. Uses a stand-in for the checker process; it does not build the C++ checker."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from quod import cppcheck
failed = 0


def report(ok, what, extra=''):
    global failed
    failed += not ok
    print('ok  ' if ok else 'FAIL', what, '' if ok else extra)


real = cppcheck._one
try:
    for reply in ('SKIPPED', 'UNSUPPORTED kind x'):
        cppcheck._one = lambda c, reply=reply: reply
        os.environ['FLK_CPPCHECK'] = '1'
        report(cppcheck.enabled() and cppcheck.second({'kind': 'x'}) is None, 'optional: %s keeps the answer' % reply)
        os.environ['FLK_CPPCHECK'] = 'required'
        why = cppcheck.second({'kind': 'x'})
        report(cppcheck.enabled() and why is not None and 'required' in why, 'required: %s refuses' % reply, why)
    cppcheck._one = lambda c: 'ACCEPT'
    report(cppcheck.second({'kind': 'x'}) is None, 'required: ACCEPT keeps the answer')
finally:
    cppcheck._one = real
    os.environ.pop('FLK_CPPCHECK', None)
print(failed, 'failed')
sys.exit(int(bool(failed)))
