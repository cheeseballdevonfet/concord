#!/usr/bin/env python
"""Build the standalone source copy of Concord for BeyondSure's own GitHub.

    python scripts/export_source_copy.py --out <dir outside the repo>

The copy is taken from a git commit (HEAD by default), so untracked files and
gitignored client data cannot enter it. What goes in is an ALLOW LIST: a file
added to the repo later stays out until it is named here. History stays out
too: the copy starts from one commit, because the history carries the
correspondence and the internal notes.

Output: <out>/concord (a git repo on main, one commit) and <out>/<name>.zip.
It sends nothing and pushes nothing. Sharing the zip is Tanish's act (seam (b)).
"""
import argparse
import datetime
import io
import os
import re
import subprocess
import sys
import tarfile
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

ALLOW_DIRS = ('backend/', 'frontend/', 'docs/handover/')
ALLOW_FILES = {
    '.gitattributes', '.gitignore', 'render.yaml',
    'docs/USER_GUIDE.md', 'docs/RUNBOOK_MONTHLY.md',
    # Operator tools the handover set describes. The one-off data acts and the
    # gates that read the internal docs stay out.
    'scripts/api_contract_check.py', 'scripts/create_partner_login.py',
    'scripts/db_backup.py', 'scripts/partner_api_pull.py',
    'scripts/partner_api_sync.py', 'scripts/product_list_export.py',
    'scripts/recon_apply_mappings.py', 'scripts/render_build.sh',
    'scripts/sandbox_runserver.py',
}
# Inside an allowed folder, but they test the gates that stay out.
DENY_FILES = {
    'backend/core/tests_ask_check.py', 'backend/core/tests_harness.py',
    'backend/core/tests_export_source_copy.py',
}
# One test pins the contract table to the internal feasibility report, which
# stays out. Everything else in that file runs in the copy.
SKIP_IF_ABSENT = (
    'backend/core/tests_api_contract.py',
    "        text = open(REPORT, encoding='ascii').read()\n",
    "        if not os.path.exists(REPORT):\n"
    "            self.skipTest('the feasibility report is not in this copy')\n"
    "        text = open(REPORT, encoding='ascii').read()\n",
)

CI_YML = """# Runs the tests on every push to main and on pull requests.
name: tests

on:
  push:
    branches: [main]
  pull_request:

permissions:
  contents: read

jobs:
  tests:
    runs-on: ubuntu-latest
    timeout-minutes: 25
    steps:
      - uses: actions/checkout@v5
      - uses: actions/setup-python@v6
        with:
          python-version: '3.12'
      - uses: actions/setup-node@v5
        with:
          node-version: '22'
          cache: npm
          cache-dependency-path: frontend/package-lock.json
      - run: python -m pip install -r backend/requirements-dev.txt
      - run: python manage.py test core --parallel 4
        working-directory: backend
      - run: npm ci
        working-directory: frontend
      - run: npm run test
        working-directory: frontend
      - run: npm run typecheck
        working-directory: frontend
      - run: npm run lint
        working-directory: frontend
      - run: npm run build
        working-directory: frontend
"""

README = """# Concord

BeyondSure's commission platform. Source copy taken {date}.

## Put it on GitHub

On Windows, unzip to a short path such as `C:\\`: some file names are long.

Create an EMPTY repository (no README, no licence), then from this folder:

```
git remote add origin <your repository URL>
git push -u origin main
```

This copy starts from one commit. The earlier history is not included.

## Run it locally

Python 3.12 and Node 22. From this folder:

```
python -m venv .venv
.venv\\Scripts\\python -m pip install -r backend/requirements-dev.txt
cd backend
..\\.venv\\Scripts\\python manage.py migrate
..\\.venv\\Scripts\\python manage.py test core
..\\.venv\\Scripts\\python manage.py runserver
```

In a second terminal:

```
cd frontend
npm ci
npm run dev
```

On Linux or macOS use `.venv/bin/python`.

## What is here

- `backend/`: Django + Django REST Framework. `render.yaml` is the hosting setup.
- `frontend/`: React + TypeScript.
- `docs/handover/`: tech stack, technical and functional documentation,
  developer reference, onboarding and user guide.
- `.github/workflows/ci.yml`: runs the tests on each push.

## What is not here

- Live data, passwords and keys. No database comes with this copy. A new Render
  deploy from `render.yaml` creates a new, empty database.
- The earlier git history, project correspondence and internal working notes.
- One-off data scripts, and the internal check suite (`preship` and the gates it
  runs). The handover docs mention these, and some other docs, that are not in
  this copy. `.github/workflows/ci.yml` runs the tests instead.

The live app does not change when this copy is pushed: it still deploys from
the repository it was connected to until the hosting is moved.
"""


def run(cmd, cwd):
    return subprocess.run(cmd, cwd=cwd, check=True, capture_output=True,
                          text=True).stdout.strip()


def selected(name):
    if name in DENY_FILES:
        return False
    return name in ALLOW_FILES or name.startswith(ALLOW_DIRS)


def write(dest, name, data):
    path = os.path.join(dest, *name.split('/'))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'wb') as fh:
        fh.write(data)


def extract(dest, commit):
    raw = subprocess.run(['git', 'archive', '--format=tar', commit], cwd=ROOT,
                         check=True, capture_output=True).stdout
    names = []
    with tarfile.open(fileobj=io.BytesIO(raw)) as tar:
        for member in tar.getmembers():
            if member.isfile() and selected(member.name):
                write(dest, member.name, tar.extractfile(member).read())
                names.append(member.name)
    return names


def patch_skip(dest):
    name, old, new = SKIP_IF_ABSENT
    path = os.path.join(dest, *name.split('/'))
    with open(path, 'rb') as fh:
        text = fh.read().decode('ascii')
    if text.count(old) != 1:
        raise SystemExit('REFUSED: the line to patch moved in ' + name)
    with open(path, 'wb') as fh:
        fh.write(text.replace(old, new).encode('ascii'))


def commit_copy(dest, date):
    def identity(key):
        return run(['git', 'config', key], ROOT)
    run(['git', 'init', '-b', 'main', '--template=', '.'], dest)
    run(['git', 'add', '-A'], dest)
    run(['git', '-c', 'user.name=' + identity('user.name'),
         '-c', 'user.email=' + identity('user.email'),
         'commit', '-m', 'Concord source copy, %s' % date, '-m',
         'Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>'], dest)


def zip_copy(dest, zip_path):
    parent = os.path.dirname(dest)
    with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED) as zf:
        for folder, _, files in os.walk(dest):
            for name in sorted(files):
                path = os.path.join(folder, name)
                zf.write(path, os.path.relpath(path, parent))


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--out', required=True, help='a new folder outside the repo')
    ap.add_argument('--commit', default='HEAD')
    ap.add_argument('--name', default='Concord source copy')
    args = ap.parse_args()

    out = os.path.abspath(args.out)
    if (out + os.sep).startswith(ROOT + os.sep):
        raise SystemExit('REFUSED: --out must be outside the repo')
    dest = os.path.join(out, 'concord')
    if os.path.exists(dest):
        raise SystemExit('REFUSED: %s already exists' % dest)
    os.makedirs(dest)

    build = run(['git', 'rev-parse', '--short', args.commit], ROOT)
    date = datetime.date.today().isoformat()
    names = extract(dest, args.commit)
    missing = sorted(ALLOW_FILES - set(names))
    if missing:
        raise SystemExit('REFUSED: allow-listed files absent: %s' % missing)
    patch_skip(dest)
    write(dest, '.github/workflows/ci.yml', CI_YML.encode('ascii'))
    write(dest, 'README.md', README.format(date=date).encode('ascii'))
    commit_copy(dest, date)
    zip_path = os.path.join(out, '%s %s.zip' % (args.name, date))
    zip_copy(dest, zip_path)

    print('build %s: %d files, %.1f MB' % (
        build, len(names) + 2, os.path.getsize(zip_path) / 1024.0 / 1024.0))
    print(zip_path)
    return 0


if __name__ == '__main__':
    sys.exit(main())
