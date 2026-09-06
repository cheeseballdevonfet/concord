"""s71 LAUNCH-BLOCKERS slice F: take a database backup AND PROVE IT RESTORES.

A dump nobody has restored is not a backup. This does both in one act:

  1. `manage.py dumpdata` the source database to a JSON file;
  2. create a THROWAWAY sqlite database, migrate it, and `loaddata` the dump
     into it;
  3. compare per-model row counts, source vs restored, and FAIL LOUDLY on any
     difference.

Step 3 is the point. Steps 1 and 2 can both "succeed" while producing a file
that silently drops rows - the counts are what make the claim checkable.

WHY NOT pg_dump: it is not installed on this machine (verified 2026-08-09,
`pg_dump` is not on PATH), so the runbook's original recipe cannot be run
here at all. dumpdata needs nothing but Django, which is already the
prerequisite for everything else.

WHY THE THREE EXCLUDES: contenttypes and auth.permission are RE-CREATED by
migrate on the target, so including them collides on natural keys and the
restore fails; sessions are per-login state, worthless in a backup and a
credential-adjacent thing to keep lying around in a file.

WHAT THIS PROTECTS: the free Postgres instance expires 2026-08-19, and
settings.CONCORD_DOCUMENT_STORAGE defaults to 'DB' - so the FROZEN payout
advices and partner MIS files live inside that database as blobs. Losing it
loses them too. Store the output OFF the Render host.

REAL DATA (seam (c)): the dump of a real database CONTAINS real partner
identities and real figures. It is not a repo artifact - write it outside the
working tree and keep it wherever the client's data is allowed to live.

A DATABASE THAT LAGS THE CODE (FM-15, 2026-09-07). dumpdata serialises the
CURRENT models. Pull a commit that carries a migration, run this BEFORE
`migrate`, and dumpdata dies on the column the database does not have yet
("no such column: core_payoutbatch.total_recovered") - the backup that was
meant to protect the migration is the one thing the migration breaks. So
the source database is asked for its unapplied migrations FIRST: none ->
the ordinary dump; some, sqlite -> a RAW FILE COPY through sqlite's online
backup API, integrity-checked and row-counted (restore = copy the file
back with the app stopped); some, Postgres -> REFUSED with the reason (back
it up before deploying the code, or pg_dump on the host). Never a fake
green, never a dump that cannot be taken.

Usage (local sqlite):
    python scripts/db_backup.py --out C:/backups/concord-2026-08-09.json

Usage (the hosted Postgres - run with the external URL set in the SAME shell,
and unset it afterwards). No CONCORD_SECRET_KEY needed: this script supplies a
throwaway one for the local read, because a local command signs nothing.
    $env:DATABASE_URL = "<external connection string>"
    python scripts/db_backup.py --out C:/backups/concord-hosted.json
    Remove-Item Env:DATABASE_URL
"""
import argparse
import io
import json
import os
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BACKEND = ROOT / 'backend'
MANAGE = BACKEND / 'manage.py'

# Re-created by migrate on the target (including them breaks the restore).
EXCLUDE = ('contenttypes', 'auth.permission', 'sessions')


def _python():
    """The project venv's python if it exists, else the running interpreter."""
    venv = ROOT / '.venv' / 'Scripts' / 'python.exe'
    if venv.exists():
        return str(venv)
    venv = ROOT / '.venv' / 'bin' / 'python'
    if venv.exists():
        return str(venv)
    return sys.executable


def _run(args, env=None, capture=True):
    proc = subprocess.run(
        args, cwd=str(BACKEND), env=env,
        stdout=subprocess.PIPE if capture else None,
        stderr=subprocess.PIPE, text=True, encoding='utf-8', errors='replace')
    return proc


def _counts(env, label):
    """Per-model row counts on the database `env` points at."""
    code = (
        'import json;'
        'from django.apps import apps;'
        'out={};'
        '[out.setdefault(m._meta.label, m.objects.count())'
        ' for m in apps.get_models()];'
        'print("COUNTS:" + json.dumps(out))'
    )
    proc = _run([_python(), str(MANAGE), 'shell', '-c', code], env=env)
    if proc.returncode != 0:
        print('Could not count rows on the %s database:' % label)
        print(proc.stderr.strip()[-2000:])
        return None
    for line in proc.stdout.splitlines():
        if line.startswith('COUNTS:'):
            return json.loads(line[len('COUNTS:'):])
    print('No count line came back from the %s database.' % label)
    return None


def _unapplied(env):
    """Migration names the SOURCE database has NOT applied (showmigrations
    --plan lines that start with '[ ]'), or None when it could not be
    asked - which is itself a stop, never an assumption of 'none'."""
    proc = _run([_python(), str(MANAGE), 'showmigrations', '--plan'], env=env)
    if proc.returncode != 0:
        print('Could not read the migration state of the source database:')
        print(proc.stderr.strip()[-2000:])
        return None
    out = []
    for line in proc.stdout.splitlines():
        line = line.strip()
        if line.startswith('[ ]'):
            out.append(line[3:].strip())
    return out


def schema_lag_plan(unapplied, sqlite):
    """PURE: what this backup does given the unapplied migrations of the
    source and whether it is sqlite. ('dump', '') when the schema is
    current; ('raw-copy', why) for a lagging sqlite database; ('refuse',
    why) for a lagging Postgres one."""
    if not unapplied:
        return 'dump', ''
    names = ', '.join(unapplied[:5]) + (' ...' if len(unapplied) > 5 else '')
    if sqlite:
        return 'raw-copy', (
            'The code is AHEAD of this database by %d migration(s) (%s). '
            'dumpdata runs on the current models and would fail on a column '
            'the database does not have yet (FM-15, 2026-09-07), so this '
            'backup is a RAW FILE COPY of the sqlite database through the '
            'online-backup API - integrity-checked and row-counted - not a '
            'dumpdata. Restore = copy the file back with the app stopped.'
            % (len(unapplied), names))
    return 'refuse', (
        'REFUSED: the code is AHEAD of this database by %d migration(s) '
        '(%s). dumpdata cannot serialise a database that lags the models, '
        'and a Postgres database has no raw-copy path here. Back it up '
        'BEFORE deploying the new code (the previous release\'s checkout '
        'runs dumpdata cleanly), or take a pg_dump on the host. Nothing was '
        'written.' % (len(unapplied), names))


def _sqlite_path(env):
    """The source sqlite file, read from settings (never guessed)."""
    code = ("from django.conf import settings;"
            "print('DBPATH:' + str(settings.DATABASES['default']['NAME']))")
    proc = _run([_python(), str(MANAGE), 'shell', '-c', code], env=env)
    if proc.returncode != 0:
        print('Could not read the database path from settings:')
        print(proc.stderr.strip()[-2000:])
        return None
    for line in proc.stdout.splitlines():
        if line.startswith('DBPATH:'):
            return Path(line[len('DBPATH:'):].strip())
    print('settings printed no database path.')
    return None


def raw_copy(src, out):
    """Copy the sqlite database at `src` to `out` (suffix forced to
    .sqlite3) through sqlite's online backup API - a consistent snapshot
    even with the app connected - then integrity-check the copy and count
    every table on both sides. Returns (dst, integrity, counts, mismatches)
    where counts is {table: rows on the copy} and mismatches lists tables
    whose source and copy counts differ (an empty list is the proof)."""
    src = Path(src)
    out = Path(out)
    dst = out if out.suffix == '.sqlite3' else out.with_suffix('.sqlite3')
    dst.parent.mkdir(parents=True, exist_ok=True)
    if dst.exists():
        dst.unlink()
    src_conn = sqlite3.connect(str(src))
    dst_conn = sqlite3.connect(str(dst))
    try:
        with dst_conn:
            src_conn.backup(dst_conn)
        integrity = dst_conn.execute('PRAGMA integrity_check').fetchone()[0]
        counts, mismatches = {}, []
        tables = [r[0] for r in dst_conn.execute(
            "select name from sqlite_master where type='table' "
            "order by name")]
        for name in tables:
            q = 'select count(*) from "%s"' % name.replace('"', '""')
            here = dst_conn.execute(q).fetchone()[0]
            there = src_conn.execute(q).fetchone()[0]
            counts[name] = here
            if here != there:
                mismatches.append('%s: source %d, copy %d'
                                  % (name, there, here))
    finally:
        src_conn.close()
        dst_conn.close()
    return dst, integrity, counts, mismatches


def main():
    ap = argparse.ArgumentParser(
        description='Dump the database AND prove the dump restores.')
    ap.add_argument('--out', required=True,
                    help='Where to write the dump (OUTSIDE the repo).')
    ap.add_argument('--skip-restore-check', action='store_true',
                    help='Dump only. NOT a backup - it has not been proven. '
                         'Use only when the restore step itself is broken '
                         'and you are recording that fact.')
    opts = ap.parse_args()

    out = Path(opts.out).resolve()
    if ROOT in out.parents:
        print('REFUSED: %s is inside the repository. A dump of a real '
              'database carries real partner identities and figures - write '
              'it somewhere outside the working tree.' % out)
        return 2
    out.parent.mkdir(parents=True, exist_ok=True)

    env = dict(os.environ)
    # PAY-8 / AUD-P6-002: a PRESENT-but-EMPTY DATABASE_URL used to read as
    # "no URL" and quietly back up the LOCAL book while the operator believed
    # they were backing up the host. settings.py now refuses it at import;
    # this refuses it here too, because a backup script that reports the wrong
    # source is worse than one that does not run.
    raw_url = env.get('DATABASE_URL')
    if raw_url is not None and not raw_url.strip():
        print('REFUSED: DATABASE_URL is SET but EMPTY. That would back up the '
              'LOCAL database while looking like a remote backup. Set the '
              'full URL, or UNSET the variable entirely.')
        return 2
    source_label = ('the DATABASE_URL database' if raw_url
                    else 'the local sqlite database')
    print('Source: %s' % source_label)
    # settings REFUSES a DATABASE_URL run with no CONCORD_SECRET_KEY (s71) -
    # correct for a host that signs session cookies, pure friction for a LOCAL
    # read against a remote database, which signs nothing. Supply a throwaway
    # so a run-night backup cannot fail on a missing env var, and SAY that it
    # happened rather than doing it quietly.
    if env.get('DATABASE_URL') and not env.get('CONCORD_SECRET_KEY'):
        env['CONCORD_SECRET_KEY'] = 'db-backup-local-act-throwaway'
        print('Note: supplied a throwaway CONCORD_SECRET_KEY for this local '
              'read (it signs nothing here).')

    # -- 0. does the database lag the code? (FM-15) ----------------------
    unapplied = _unapplied(env)
    if unapplied is None:
        return 1
    is_sqlite = (not raw_url) or raw_url.strip().startswith('sqlite')
    kind, why = schema_lag_plan(unapplied, is_sqlite)
    if kind == 'refuse':
        print(why)
        return 2
    if kind == 'raw-copy':
        print(why)
        src = _sqlite_path(env)
        if src is None or not src.exists():
            print('REFUSED: the sqlite file %s does not exist.' % src)
            return 1
        dst, integrity, counts, mismatches = raw_copy(src, out)
        print('Raw copy: %s (%d bytes); integrity_check: %s; %d table(s), '
              '%d row(s)' % (dst, dst.stat().st_size, integrity,
                             len(counts), sum(counts.values())))
        if integrity != 'ok' or mismatches:
            print('NOT A BACKUP: the copy does not match the source.')
            for m in mismatches:
                print('  ' + m)
            return 1
        print('RAW COPY OK - every table counts the same on both sides. '
              'This is a file backup, not a dumpdata: restore by copying '
              'it back over the source with the app stopped.')
        return 0

    # -- 1. dump ---------------------------------------------------------
    # NOT `dumpdata --output <file>`. On Windows that writes the file in the
    # console locale encoding (cp1252 here), and the FIRST real dump proved
    # what that costs: the client's closure export carries a header with a
    # non-breaking space (U+00A0), which lands in the file as the single byte
    # 0xA0 - not valid UTF-8 - and loaddata, which decodes UTF-8, dies with
    # "'utf-8' codec can't decode byte 0xa0". The dump looked perfect and
    # could not be restored. So: capture stdout as BYTES under
    # PYTHONIOENCODING=utf-8 and write them ourselves.
    args = [_python(), str(MANAGE), 'dumpdata', '--indent', '2']
    for label in EXCLUDE:
        args += ['--exclude', label]
    denv = dict(env)
    denv['PYTHONIOENCODING'] = 'utf-8'
    proc = subprocess.run(args, cwd=str(BACKEND), env=denv,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if proc.returncode != 0:
        print('DUMP FAILED:')
        print(proc.stderr.decode('utf-8', 'replace').strip()[-2000:])
        return 1
    out.write_bytes(proc.stdout)
    # Prove the bytes we just wrote actually decode before calling it a dump.
    try:
        out.read_text(encoding='utf-8')
    except UnicodeDecodeError as exc:
        print('DUMP IS NOT UTF-8 (%s) - it would not restore. Refusing to '
              'call it a backup.' % exc)
        return 1
    size = out.stat().st_size
    print('Dumped %s (%d bytes)' % (out, size))
    if size == 0:
        print('REFUSED: the dump is empty.')
        return 1

    before = _counts(env, 'source')
    if before is None:
        return 1
    print('Source rows: %d models, %d rows total'
          % (len(before), sum(before.values())))

    if opts.skip_restore_check:
        print('NOT VERIFIED: --skip-restore-check was passed. This file is a '
              'dump, not a proven backup.')
        return 0

    # -- 2. restore into a throwaway database ----------------------------
    with tempfile.TemporaryDirectory() as tmp:
        target = Path(tmp) / 'restore_check.sqlite3'
        renv = dict(os.environ)
        renv['DATABASE_URL'] = 'sqlite:///%s' % target.as_posix()
        # settings refuses a DATABASE_URL boot with no secret key (s71) - this
        # throwaway database never serves anything, so a throwaway key is
        # exactly right.
        renv['CONCORD_SECRET_KEY'] = 'restore-check-throwaway-not-a-secret'

        proc = _run([_python(), str(MANAGE), 'migrate', '--noinput'], env=renv)
        if proc.returncode != 0:
            print('RESTORE FAILED (migrate):')
            print(proc.stderr.strip()[-2000:])
            return 1

        proc = _run([_python(), str(MANAGE), 'loaddata', str(out)], env=renv)
        if proc.returncode != 0:
            print('RESTORE FAILED (loaddata) - the dump does NOT load back:')
            print(proc.stderr.strip()[-3000:])
            return 1
        print((proc.stdout or '').strip())

        after = _counts(renv, 'restored')
        if after is None:
            return 1

    # -- 3. compare ------------------------------------------------------
    # The three EXCLUDEd things are not expected to match and saying so is
    # not a loophole: contenttypes and auth.Permission are re-created by
    # migrate (they DID match here, which is a good sign, but they are not
    # evidence either way), and sessions are deliberately not backed up.
    skip = {'contenttypes.ContentType', 'auth.Permission', 'sessions.Session'}
    diffs = []
    for label in sorted(set(before) | set(after)):
        if label in skip:
            continue
        a, b = before.get(label, 0), after.get(label, 0)
        if a != b:
            diffs.append((label, a, b))
    if diffs:
        print('RESTORE MISMATCH - the dump is NOT a faithful backup:')
        for label, a, b in diffs:
            print('  %-40s source %-8d restored %d' % (label, a, b))
        return 1

    checked = sorted(set(before) - skip)
    print('Restore verified: every backed-up model matches '
          '(%d models, %d rows; the 3 excluded models are not compared).'
          % (len(checked), sum(before[m] for m in checked)))
    print('Backup is PROVEN. Store %s off the host.' % out)
    return 0


if __name__ == '__main__':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8',
                                  errors='replace', line_buffering=True)
    sys.exit(main())
