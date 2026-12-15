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
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import checkout_paths  # noqa: E402


def _venv_python():
    """The project venv's interpreter, on whichever platform we are on.

    CI-1 (s106): this was hardcoded to `.venv/Scripts/python.exe`, so the
    gate could only ever run on Windows. Local development IS
    Windows-native and stays that way - but a CI runner that has to be
    Windows just to execute a checker costs double the minutes for no
    engineering reason, and an OS-locked harness cannot be run by anyone
    else on the team. The Windows layout is still tried FIRST so nothing
    about the local box changes.

    WORKTREE-GATES-1 (2026-10-26): a linked worktree has no venv of its
    own (it is gitignored), so the main checkout's is tried next - one
    lookup, shared with fix_proof (checkout_paths.venv_python).

    Returns the path even when it does not exist, so main() keeps its
    HARNESS SICK message (a missing venv is a sick harness, exit 2 - never
    a silent pass).
    """
    return checkout_paths.venv_python(ROOT)


VENV_PY = _venv_python()
MANAGE = os.path.join(ROOT, 'backend', 'manage.py')
BACKEND_DIR = os.path.join(ROOT, 'backend')
RAN_RE = re.compile(r'^Ran (\d+) tests? in', re.MULTILINE)

# GATE-TIME-1 (2026-10-06). The suite reached 2,701 tests and 81-104 s
# against preship's 90 s budget - the limit had become the median, and a
# docs-only commit was blocked by the clock. No single test was slow (the
# slowest 1.5 s); the time was 2,701 small tests in ONE process. The same
# 2,701 run in 19-22 s across worker processes (six runs, every one green),
# so the gate runs the suite in parallel and the budget is left where it
# was: raising a timeout only moves the day it fails again.
#
# 'auto' = one worker per CPU (Django caps it at the number of test
# classes). The SAME tests, the SAME assertions and the SAME "Ran N tests"
# line - only the wall clock changes.
PARALLEL_WORKERS = 'auto'
# A failing test in a worker sends its traceback back to the parent, and a
# traceback cannot be pickled without tblib (Django's own documented
# requirement for --parallel; pinned in backend/requirements-dev.txt).
# WITHOUT it a red test crashes the runner - still a non-zero exit, never a
# green, but no "Ran N tests" line and no usable traceback. The verdict
# below names that case so nobody reads it as a broken database.
TBLIB_SIGNS = ("cannot pickle 'traceback'", 'tblib')
TAIL_LINES = 15
# A red run prints more: with several workers the failing test's traceback
# is not always inside the last 15 lines.
FAIL_TAIL_LINES = 60


def run_mode(serial_asked, tblib_ok):
    """(serial, note) - HOW this run executes. Parallel needs tblib (above);
    an environment without it - one that installed the runtime pins only
    (CI did until 2026-12-15, and timed out there in one process) - runs
    the SAME suite in one process, exactly as every run did before
    GATE-TIME-1, and the note says why it was slow. Never a refusal and
    never a skipped test: the fallback costs time, not coverage. PURE:
    main() supplies the two facts."""
    if serial_asked:
        return True, None
    if not tblib_ok:
        return True, (
            'note: ran in ONE process - tblib is not installed in the '
            'project venv, and the parallel run needs it to carry a failing '
            "test's traceback back (pip install -r "
            'backend/requirements-dev.txt). Slower, not weaker.')
    return False, None


def _tblib_installed():
    r = subprocess.run([VENV_PY, '-c', 'import tblib'],
                       capture_output=True, text=True)
    return r.returncode == 0


def suite_command(serial=False):
    """The exact command the gate runs. `serial` (the --serial flag) is the
    same suite in one process - slower, never weaker - for reading a
    failure in order."""
    cmd = [VENV_PY, MANAGE, 'test', '--noinput', '-v', '1']
    if not serial:
        cmd += ['--parallel', PARALLEL_WORKERS]
    return cmd


def verdict(returncode, out):
    """(exit_code, lines_to_print) for a finished run - PURE, so the
    harness tests pin every branch without running the suite.

      0  green AND at least one test ran
      1  a test failed
      2  the harness is sick: no "Ran N tests" line, or zero tests"""
    lines = out.splitlines()
    tail = '\n'.join(lines[-TAIL_LINES:])
    m = RAN_RE.search(out)
    if m is None:
        if returncode != 0 and any(s in out for s in TBLIB_SIGNS):
            return 2, [
                'HARNESS SICK: a test FAILED in a worker process and its '
                'traceback could not be carried back - tblib is missing '
                'from this venv. Install the dev pins (pip install -r '
                'backend/requirements-dev.txt), or run this gate with '
                '--serial to read the failure now. Output tail:',
                '\n'.join(lines[-FAIL_TAIL_LINES:])]
        return 2, ['HARNESS SICK: no "Ran N tests" line - the suite never '
                   'executed (import error / DB failure?). Output tail:',
                   tail]
    n = int(m.group(1))
    if n == 0:
        return 2, ['HARNESS SICK: 0 tests executed - a vacuous pass is a '
                   'fake green. Output tail:', tail]
    if returncode != 0:
        return 1, ['BEHAVIOR GATE FAILED (%d tests ran). Output tail:' % n,
                   '\n'.join(lines[-FAIL_TAIL_LINES:])]
    return 0, ['behavior gate: %d tests passed (django suite green)' % n]


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    try:
        sys.stdout.reconfigure(errors='replace')
        sys.stderr.reconfigure(errors='replace')
    except Exception:
        pass
    if not os.path.exists(VENV_PY):
        print('HARNESS SICK: venv interpreter missing at %s '
              '(create it: python -m venv .venv; then pip install -r '
              'backend/requirements-dev.txt)' % VENV_PY)
        return 2
    if not os.path.exists(MANAGE):
        print('HARNESS SICK: %s missing - backend scaffold gone?' % MANAGE)
        return 2
    asked = '--serial' in argv
    serial, note = run_mode(asked, asked or _tblib_installed())
    r = subprocess.run(
        suite_command(serial=serial),
        cwd=BACKEND_DIR, capture_output=True, text=True)
    if note:
        # BEFORE the verdict: preship quotes the gate's last line.
        print(note)
    code, lines = verdict(r.returncode, (r.stdout or '') + (r.stderr or ''))
    for line in lines:
        print(line)
    return code


if __name__ == '__main__':
    sys.exit(main())
