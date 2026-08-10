#!/usr/bin/env python
"""phaseA_schema_diff.py - Phase A4 second derivation: does the LOCAL dev
database's actual schema match what the tracked migrations build?

Route 1 (Django's own view) is `manage.py makemigrations --check` +
`manage.py migrate --check`. This probe is the INDEPENDENT route: it
builds a FRESH sqlite database from the tracked migrations alone (in
%TEMP%, via the DATABASE_URL override the settings already support -
nothing inside the repo is written and the real DB is opened mode=ro),
then compares, table by table:

- table presence (either side missing);
- PRAGMA table_info: column name/type/notnull/default/pk, in column order;
- PRAGMA index_list + index_info: index name, uniqueness, column list;
- PRAGMA foreign_key_list: (from, to-table, to-col, on_delete), sorted;
- the raw CREATE TABLE sql, whitespace-normalised, as a WARN-level signal
  (CHECK constraints live only in that text - PRAGMAs cannot see them).

Exit 1 on any PRAGMA-level drift, else 0. WARN lines never gate.

READ-ONLY towards everything real: the live DB is opened with
file:...?mode=ro and the scratch DB is created under %TEMP% and removed.
"""
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))          # probes/
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))   # repo root
VENV_PY = os.path.join(ROOT, '.venv', 'Scripts', 'python.exe')
BACKEND = os.path.join(ROOT, 'backend')
REAL_DB = os.path.join(BACKEND, 'db.sqlite3')


def table_shape(cur, table):
    cols = cur.execute('PRAGMA table_info(%s)' % qi(table)).fetchall()
    idx = []
    for name, unique, origin in [(r[1], r[2], r[3]) for r in
                                 cur.execute('PRAGMA index_list(%s)'
                                             % qi(table)).fetchall()]:
        if name.startswith('sqlite_autoindex'):
            continue
        icols = [r[2] for r in cur.execute('PRAGMA index_info(%s)'
                                           % qi(name)).fetchall()]
        idx.append((name, unique, origin, tuple(icols)))
    fks = sorted((r[2], r[3], r[4], r[6]) for r in
                 cur.execute('PRAGMA foreign_key_list(%s)'
                             % qi(table)).fetchall())
    return cols, sorted(idx), fks


def qi(name):
    return '"%s"' % name.replace('"', '""')


def norm_sql(sql):
    return re.sub(r'\s+', ' ', (sql or '').replace('"', '')).strip()


def tables(cur):
    return {r[0]: r[1] for r in cur.execute(
        "SELECT name, sql FROM sqlite_master WHERE type='table' "
        "AND name NOT LIKE 'sqlite_%'").fetchall()}


def main():
    try:
        sys.stdout.reconfigure(errors='replace')
    except Exception:
        pass
    if not os.path.exists(REAL_DB):
        print('no local backend/db.sqlite3 - nothing to compare')
        return 1
    tmp = tempfile.mkdtemp(prefix='concord_phaseA_schema_')
    fresh_db = os.path.join(tmp, 'fresh.sqlite3')
    env = dict(os.environ)
    env['DATABASE_URL'] = 'sqlite:///' + fresh_db.replace('\\', '/')
    env['CONCORD_SECRET_KEY'] = 'phaseA-schema-probe-throwaway'
    try:
        r = subprocess.run([VENV_PY, 'manage.py', 'migrate', '--noinput',
                            '-v', '0'], cwd=BACKEND, env=env,
                           capture_output=True, text=True)
        if r.returncode != 0:
            print('fresh migrate FAILED:\n%s' % (r.stdout + r.stderr)[-800:])
            return 1
        real = sqlite3.connect('file:%s?mode=ro'
                               % REAL_DB.replace('\\', '/'), uri=True)
        fresh = sqlite3.connect(fresh_db)
        rc, fc = real.cursor(), fresh.cursor()
        rt, ft = tables(rc), tables(fc)
        drift = 0
        warns = 0
        only_real = sorted(set(rt) - set(ft))
        only_fresh = sorted(set(ft) - set(rt))
        for t in only_real:
            drift += 1
            print('DRIFT: table %r exists in the LIVE db but not in a '
                  'fresh migrate' % t)
        for t in only_fresh:
            drift += 1
            print('DRIFT: table %r built by migrations but MISSING in the '
                  'live db' % t)
        for t in sorted(set(rt) & set(ft)):
            rshape = table_shape(rc, t)
            fshape = table_shape(fc, t)
            for label, a, b in (('columns', rshape[0], fshape[0]),
                                ('indexes', rshape[1], fshape[1]),
                                ('foreign keys', rshape[2], fshape[2])):
                if a != b:
                    drift += 1
                    print('DRIFT: %s.%s differ' % (t, label))
                    print('  live : %s' % (a,))
                    print('  fresh: %s' % (b,))
            if norm_sql(rt[t]) != norm_sql(ft[t]):
                warns += 1
                print('WARN: %s CREATE TABLE text differs (checks/quoting '
                      'level; PRAGMA shapes matched above unless flagged)'
                      % t)
                print('  live : %s' % norm_sql(rt[t])[:300])
                print('  fresh: %s' % norm_sql(ft[t])[:300])
        real.close()
        fresh.close()
        print('== schema diff: %d tables compared | %d drift | %d warn ==' %
              (len(set(rt) & set(ft)), drift, warns))
        print('VERDICT: %s' % ('DRIFT FOUND' if drift else
                               'NO PRAGMA-LEVEL DRIFT (live db == tracked '
                               'migrations)'))
        return 1 if drift else 0
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == '__main__':
    sys.exit(main())
