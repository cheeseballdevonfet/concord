"""Run the Django dev server against a THROWAWAY COPY of the local database.

WHY. A browser pass on a new screen needs real-shaped data and real acts
(recording a cancellation, settling a recovery) - and the local database is
real data (seam (c)). Every rehearsal in this repo runs on a sandbox copy;
this is the same discipline for the dev server. The copy is made fresh at
each start (pass --keep to reuse the last one), lives outside the repo, and
nothing here can reach the real file: DATABASE_URL is set to the copy for
the child process only.

    .venv\\Scripts\\python scripts\\sandbox_runserver.py           # fresh copy
    .venv\\Scripts\\python scripts\\sandbox_runserver.py --keep    # reuse it

Wired as the "backend-sandbox" entry of .claude/launch.json so the Browser
pane starts it like any other dev server. REFUSES when DATABASE_URL is
already set in the shell (a hosted URL there would be the s107 near miss).
"""
import argparse
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / 'backend' / 'db.sqlite3'
SANDBOX_DIR = Path(tempfile.gettempdir()) / 'concord-sandbox'
SANDBOX = SANDBOX_DIR / 'db.sqlite3'


def _python():
    venv = ROOT / '.venv' / 'Scripts' / 'python.exe'
    if venv.exists():
        return str(venv)
    venv = ROOT / '.venv' / 'bin' / 'python'
    return str(venv) if venv.exists() else sys.executable


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--keep', action='store_true',
                    help='reuse the existing sandbox copy instead of a fresh one')
    ap.add_argument('--bind', default='127.0.0.1:8000')
    opts = ap.parse_args()

    if os.environ.get('DATABASE_URL'):
        print('REFUSED: DATABASE_URL is set in this shell - this server runs on '
              'a sandbox COPY only. Clear it first.')
        return 2
    if not SOURCE.exists():
        print('REFUSED: no local database at %s' % SOURCE)
        return 2

    SANDBOX_DIR.mkdir(parents=True, exist_ok=True)
    if opts.keep and SANDBOX.exists():
        print('SANDBOX : reusing %s' % SANDBOX)
    else:
        # sqlite's online-backup API: a consistent copy even if the app has
        # the source open (a plain file copy could catch a half-written page).
        src = sqlite3.connect(str(SOURCE))
        if SANDBOX.exists():
            SANDBOX.unlink()
        dst = sqlite3.connect(str(SANDBOX))
        with dst:
            src.backup(dst)
        src.close()
        dst.close()
        print('SANDBOX : fresh copy of %s -> %s (%d bytes)'
              % (SOURCE.name, SANDBOX, SANDBOX.stat().st_size))
    print('REAL DB : untouched (%s)' % SOURCE)

    env = dict(os.environ)
    env['DATABASE_URL'] = 'sqlite:///' + SANDBOX.as_posix()
    env['CONCORD_SECRET_KEY'] = 'sandbox-runserver-throwaway'
    env['PYTHONUNBUFFERED'] = '1'
    cmd = [_python(), str(ROOT / 'backend' / 'manage.py'), 'runserver', opts.bind]
    print('RUN     : %s' % ' '.join(cmd[1:]))
    # A child process, not exec: Windows has no execv semantics worth relying
    # on, and the Browser pane tracks THIS process.
    proc = subprocess.Popen(cmd, cwd=str(ROOT / 'backend'), env=env)
    try:
        return proc.wait()
    except KeyboardInterrupt:
        proc.terminate()
        return 130


if __name__ == '__main__':
    sys.exit(main())
