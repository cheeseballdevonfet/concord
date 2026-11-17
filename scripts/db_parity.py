#!/usr/bin/env python
"""Compare what two Concord databases hold, row by row (MYSQL-COPY-1).

    # 1. snapshot each database (DATABASE_URL picks it; unset = local SQLite)
    python scripts/db_parity.py snapshot --out before.json
    python scripts/db_parity.py snapshot --out after.json
    # 2. compare
    python scripts/db_parity.py compare before.json after.json

Use it to show a move from one database to another lost or changed nothing:
PostgreSQL before, MySQL after, or the same sample run on two engines.

A snapshot holds every row of every Concord table, keyed by primary key, with
each field as text. Timestamps set on save (auto_now / auto_now_add) and
password hashes are left out. Stored file bytes are replaced by a content
fingerprint: for an .xlsx, every part except its own created/modified stamp.
Everything else - every amount, rate, status, reason and link - must match
exactly, or `compare` lists the difference and exits 1.

A copied database (the same rows moved) must match as is, with one MySQL
exception: a decimal inside a JSON field can come back one unit in the last
place away (see json_float_diffs). Pass --float-ulps 1 when one side is
MySQL; the cells are counted and printed. Two SEPARATE runs
of the same steps differ in what the clock wrote; compare those with
--ignore-clock, which skips date-time fields, ISO times inside JSON, and a
file's raw hash and size (its content fingerprint is still compared).

The snapshot holds real figures when run on real data: keep it outside the
repository and delete it after use.
"""
import argparse
import hashlib
import io
import json
import math
import os
import re
import sys
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'backend'))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'concord.settings')


ISO_TIME = re.compile(r'\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}(\.\d+)?'
                      r'(Z|[+-]\d{2}:?\d{2})?')
FILE_STAMPS = ('sha256', 'byte_size')


def skipped(field):
    if getattr(field, 'auto_now', False) or getattr(field, 'auto_now_add', False):
        return True
    return field.name == 'password'


def content_fingerprint(data):
    """sha256 of a file's content, without an .xlsx's own time stamp."""
    data = bytes(data)
    try:
        zf = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile:
        return hashlib.sha256(data).hexdigest()
    h = hashlib.sha256()
    for name in sorted(zf.namelist()):
        if name == 'docProps/core.xml':
            continue
        h.update(name.encode('utf-8') + b'\0' + zf.read(name) + b'\0')
    return 'xlsx:' + h.hexdigest()


def as_text(value):
    if value is None:
        return None
    if isinstance(value, (dict, list)):
        return json.dumps(value, sort_keys=True, default=str)
    return str(value)


def snapshot():
    import django
    django.setup()
    from django.apps import apps
    from django.db import connection, models
    out = {'vendor': connection.vendor, 'tables': {}, 'clock': {}}
    for model in sorted(apps.get_app_config('core').get_models(),
                        key=lambda m: m._meta.db_table):
        fields = [f for f in model._meta.concrete_fields if not skipped(f)]
        binary = [f for f in fields if isinstance(f, models.BinaryField)]
        clock = [f.attname for f in fields
                 if isinstance(f, models.DateTimeField)]
        if binary:
            clock += [f.attname for f in fields if f.name in FILE_STAMPS]
        rows = {}
        for obj in model._base_manager.order_by('pk').iterator():
            row = {}
            for f in fields:
                value = getattr(obj, f.attname)
                if f in binary:
                    row[f.attname] = (None if value is None
                                      else content_fingerprint(value))
                else:
                    row[f.attname] = as_text(value)
            rows[str(obj.pk)] = row
        out['tables'][model._meta.db_table] = rows
        out['clock'][model._meta.db_table] = sorted(clock)
    return out


def without_clock(value):
    """A JSON value with ISO times and file hashes/sizes blanked."""
    if value is None or not value.startswith(('{', '[')):
        return value
    def scrub(v):
        if isinstance(v, dict):
            return {k: ('-' if k in FILE_STAMPS else scrub(x))
                    for k, x in v.items()}
        if isinstance(v, list):
            return [scrub(x) for x in v]
        if isinstance(v, str):
            return ISO_TIME.sub('<time>', v)
        return v
    try:
        return json.dumps(scrub(json.loads(value)), sort_keys=True)
    except ValueError:
        return value


def json_float_diffs(va, vb, ulps):
    """How many decimals inside two JSON texts differ by at most `ulps`
    units in the last place, when that is ALL that differs; None otherwise.

    MySQL reads a decimal inside JSON text with up to one unit of error in
    its last binary digit (measured on 8.1.0: '15084.779999999999' is stored
    as 15084.78, while the same value as a SQL DOUBLE is kept), so a JSON value copied from PostgreSQL or SQLite can come back
    one step away. Such a cell is counted here, never ignored silently.
    """
    if va == vb:
        return 0
    if not (va and vb and va[:1] in '{[' and vb[:1] in '{['):
        return None
    try:
        x, y = json.loads(va), json.loads(vb)
    except ValueError:
        return None
    near = [0]

    def walk(p, q):
        if isinstance(p, float) and isinstance(q, float):
            if p == q:
                return True
            if abs(p - q) <= ulps * math.ulp(max(abs(p), abs(q))):
                near[0] += 1
                return True
            return False
        if type(p) is not type(q):
            return False
        if isinstance(p, dict):
            return set(p) == set(q) and all(walk(p[k], q[k]) for k in p)
        if isinstance(p, list):
            return len(p) == len(q) and all(walk(i, j) for i, j in zip(p, q))
        return p == q

    return near[0] if walk(x, y) else None


def compare(a, b, limit=40, ignore_clock=False, float_ulps=0):
    problems = []
    near = 0
    for table in sorted(set(a['tables']) | set(b['tables'])):
        ra, rb = a['tables'].get(table), b['tables'].get(table)
        if ra is None or rb is None:
            problems.append('%s: only in %s' % (table, 'A' if rb is None else 'B'))
            continue
        if len(ra) != len(rb):
            problems.append('%s: %d rows in A, %d in B' % (table, len(ra), len(rb)))
        clock = set(a.get('clock', {}).get(table, [])) if ignore_clock else set()
        for pk in sorted(set(ra) & set(rb), key=lambda k: (len(k), k)):
            for name in sorted(set(ra[pk]) | set(rb[pk])):
                if name in clock:
                    continue
                va, vb = ra[pk].get(name), rb[pk].get(name)
                if ignore_clock:
                    va, vb = without_clock(va), without_clock(vb)
                if va != vb:
                    n = (json_float_diffs(va, vb, float_ulps)
                         if float_ulps else None)
                    if n is None:
                        problems.append('%s pk=%s %s: A=%r B=%r'
                                        % (table, pk, name, va, vb))
                    else:
                        near += n
        for pk in sorted(set(ra) ^ set(rb), key=lambda k: (len(k), k)):
            problems.append('%s pk=%s: only in %s'
                            % (table, pk, 'A' if pk in ra else 'B'))
    rows = sum(len(t) for t in a['tables'].values())
    print('A: %s, B: %s; %d tables, %d rows in A%s'
          % (a['vendor'], b['vendor'], len(a['tables']), rows,
             '; clock fields ignored' if ignore_clock else ''))
    if near:
        print('  %d decimal(s) inside JSON differ by at most %d unit(s) in '
              'the last place (allowed by --float-ulps)' % (near, float_ulps))
    for p in problems[:limit]:
        print('  DIFF ' + p)
    if len(problems) > limit:
        print('  ... and %d more' % (len(problems) - limit))
    print('PARITY: %s' % ('MATCH' if not problems else
                          '%d difference(s)' % len(problems)))
    return 0 if not problems else 1


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='cmd', required=True)
    s = sub.add_parser('snapshot')
    s.add_argument('--out', required=True)
    c = sub.add_parser('compare')
    c.add_argument('a')
    c.add_argument('b')
    c.add_argument('--ignore-clock', action='store_true',
                   help='two separate runs: skip what the clock wrote')
    c.add_argument('--float-ulps', type=int, default=0,
                   help='when one side is MySQL: allow decimals inside JSON '
                        'to differ by this many units in the last place (1)')
    args = ap.parse_args()
    if args.cmd == 'snapshot':
        data = snapshot()
        with open(args.out, 'w', encoding='utf-8') as fh:
            json.dump(data, fh, sort_keys=True)
        print('%s: %d tables, %d rows -> %s' % (
            data['vendor'], len(data['tables']),
            sum(len(t) for t in data['tables'].values()), args.out))
        return 0
    with open(args.a, encoding='utf-8') as fa, open(args.b, encoding='utf-8') as fb:
        return compare(json.load(fa), json.load(fb),
                       ignore_clock=args.ignore_clock,
                       float_ulps=args.float_ulps)


if __name__ == '__main__':
    sys.exit(main())
