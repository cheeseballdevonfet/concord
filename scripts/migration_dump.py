#!/usr/bin/env python
"""Take the dump a database move starts from (PROD-DATA-MOVE-1). READ-ONLY.

    .\\scripts\\hosted_read.ps1 -Act migration_dump.py -ActArgs '--out','<dir>'

Writes three files into <dir>, which must be OUTSIDE the repository:

    concord_dump.xml   every row (Django XML fixture; XML keeps times to the
                       microsecond, JSON does not)
    snapshot.json      scripts/db_parity.py's row-by-row snapshot, to compare
                       the target database against after the load
    meta.json          when it was taken, the migration level and row counts

Both the dump and the snapshot are read inside ONE transaction. On PostgreSQL
it is REPEATABLE READ, READ ONLY: they see the same instant even while people
work, and the database itself refuses any write from this act.

REAL DATA (seam (c)): the files hold every figure, partner, customer field
and password hash in the database. It prints counts only. Keep the folder
off the repository and delete it when the move is done.
"""
import argparse
import datetime
import hashlib
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'backend'))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'concord.settings')

# contenttypes and permissions are re-created by migrate on the target (their
# ids differ there, so references to them are written by natural key);
# sessions are per-login state.
EXCLUDE = ['contenttypes', 'auth.permission', 'sessions']


def sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def take(out):
    import django
    django.setup()
    from django.apps import apps
    from django.core.management import call_command
    from django.db import connection, transaction
    from django.db.migrations.recorder import MigrationRecorder
    import db_parity

    dump = os.path.join(out, 'concord_dump.xml')
    with transaction.atomic():
        if connection.vendor == 'postgresql':
            with connection.cursor() as cursor:
                cursor.execute('SET TRANSACTION ISOLATION LEVEL '
                               'REPEATABLE READ, READ ONLY')
        taken_at = datetime.datetime.now(datetime.timezone.utc)
        call_command('dumpdata', exclude=EXCLUDE, format='xml',
                     use_natural_foreign_keys=True, output=dump, verbosity=0)
        snap = db_parity.snapshot()
        counts = {m._meta.label: m._base_manager.count()
                  for m in apps.get_models()
                  if m._meta.app_label not in ('contenttypes', 'sessions')
                  and m._meta.label != 'auth.Permission'}
        applied = sorted(name for app, name in
                         MigrationRecorder(connection).applied_migrations()
                         if app == 'core')
    with open(os.path.join(out, 'snapshot.json'), 'w', encoding='utf-8') as fh:
        json.dump(snap, fh, sort_keys=True)
    meta = {
        'taken_at_utc': taken_at.strftime('%Y-%m-%d %H:%M:%S'),
        'vendor': connection.vendor,
        'last_core_migration': applied[-1] if applied else None,
        'core_migrations_applied': len(applied),
        'row_counts': counts,
        'dump_sha256': sha256(dump),
        'dump_bytes': os.path.getsize(dump),
    }
    with open(os.path.join(out, 'meta.json'), 'w', encoding='utf-8') as fh:
        json.dump(meta, fh, sort_keys=True, indent=1)
    return meta


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--out', required=True, help='a folder outside the repo')
    args = ap.parse_args()
    out = os.path.abspath(args.out)
    if (out + os.sep).lower().startswith((ROOT + os.sep).lower()):
        raise SystemExit('REFUSED: --out must be outside the repository '
                         '(the dump holds real data).')
    if os.path.exists(out) and os.listdir(out):
        raise SystemExit('REFUSED: %s is not empty.' % out)
    os.makedirs(out, exist_ok=True)
    meta = take(out)
    print('taken %s UTC from %s; core at %s (%d applied)' % (
        meta['taken_at_utc'], meta['vendor'], meta['last_core_migration'],
        meta['core_migrations_applied']))
    print('%d models, %d rows; dump %.1f MB' % (
        len(meta['row_counts']), sum(meta['row_counts'].values()),
        meta['dump_bytes'] / 1048576.0))
    print('written to ' + out)
    return 0


if __name__ == '__main__':
    sys.exit(main())
