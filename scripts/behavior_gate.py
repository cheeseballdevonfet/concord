#!/usr/bin/env python
"""behavior_gate.py - runs the Django test suite as the preship behavior
gate (invoked by scripts/preship.py, also runnable standalone).

CONTRACT (preship.py's BEHAVIOR_GATE convention):
  exit 0 = all assertions pass AND at least one test actually executed
  exit 1 = an assertion FAILED (a real red)
  exit 2 = the HARNESS ITSELF is sick (venv/manage.py missing, import
           error so tests never ran, or zero tests executed - a vacuous
           green is a fake green, so it is treated as harness sickness)

The gate runs the suite with the project venv's interpreter (the system
python has no Django). Paths are resolved from this file's location -
nothing is hardcoded to a machine.
"""
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _venv_python():
    """The project venv's interpreter, on whichever platform we are on.

    CI-1 (s106): this was hardcoded to `.venv/Scripts/python.exe`, so the
    gate could only ever run on Windows. Local development IS
    Windows-native and stays that way - but a CI runner that has to be
    Windows just to execute a checker costs double the minutes for no
    engineering reason, and an OS-locked harness cannot be run by anyone
    else on the team. The Windows layout is still tried FIRST so nothing
    about the local box changes.

    Returns the path even when it does not exist, so main() keeps its
    HARNESS SICK message (a missing venv is a sick harness, exit 2 - never
    a silent pass).
    """
    windows = os.path.join(ROOT, '.venv', 'Scripts', 'python.exe')
    if os.path.exists(windows):
        return windows
    posix = os.path.join(ROOT, '.venv', 'bin', 'python')
    if os.path.exists(posix):
        return posix
    return windows


VENV_PY = _venv_python()
MANAGE = os.path.join(ROOT, 'backend', 'manage.py')
BACKEND_DIR = os.path.join(ROOT, 'backend')
RAN_RE = re.compile(r'^Ran (\d+) tests? in', re.MULTILINE)


def main():
    try:
        sys.stdout.reconfigure(errors='replace')
        sys.stderr.reconfigure(errors='replace')
    except Exception:
        pass
    if not os.path.exists(VENV_PY):
        print('HARNESS SICK: venv interpreter missing at %s '
              '(create it: python -m venv .venv; then pip install -r '
              'backend/requirements.txt)' % VENV_PY)
        return 2
    if not os.path.exists(MANAGE):
        print('HARNESS SICK: %s missing - backend scaffold gone?' % MANAGE)
        return 2
    r = subprocess.run(
        [VENV_PY, MANAGE, 'test', '--noinput', '-v', '1'],
        cwd=BACKEND_DIR, capture_output=True, text=True)
    out = (r.stdout or '') + (r.stderr or '')
    m = RAN_RE.search(out)
    tail = '\n'.join(out.splitlines()[-15:])
    if m is None:
        print('HARNESS SICK: no "Ran N tests" line - the suite never '
              'executed (import error / DB failure?). Output tail:')
        print(tail)
        return 2
    n = int(m.group(1))
    if n == 0:
        print('HARNESS SICK: 0 tests executed - a vacuous pass is a fake '
              'green. Output tail:')
        print(tail)
        return 2
    if r.returncode != 0:
        print('BEHAVIOR GATE FAILED (%d tests ran). Output tail:' % n)
        print(tail)
        return 1
    print('behavior gate: %d tests passed (django suite green)' % n)
    return 0


if __name__ == '__main__':
    sys.exit(main())
