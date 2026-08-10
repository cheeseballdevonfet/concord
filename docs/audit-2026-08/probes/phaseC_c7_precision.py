"""Phase C probe C7: storage precision - sub-paise values in 2dp columns.

Counts sub-paise stored values per money field per table (raw SQL route),
shows what the ORM route returns for the same rows (Django's SQLite read
converter quantizes to 2dp HALF_EVEN - the divergence between the two
routes IS the phenomenon), checks whether HALF_EVEN vs the blessed
HALF_UP ever disagree on the real values, quantifies the sum drift per
batch and the staging->Policy promotion delta, and shows the file's own
cells carry the sub-paise values (the source is the client's export, not
our parse).

READ-ONLY: raw SQL over mode=ro; ORM on a byte-identical scratch copy;
workbook read_only. Writes nothing.

Usage:  .venv\\Scripts\\python docs/audit-2026-08/probes/phaseC_c7_precision.py [scratch_dir]
"""
import hashlib
import os
import shutil
import sqlite3
import sys
from decimal import ROUND_HALF_EVEN, ROUND_HALF_UP, Decimal
from pathlib import Path

import openpyxl

ROOT = Path(__file__).resolve().parents[3]
REAL_DB = ROOT / "backend" / "db.sqlite3"
XLSX = ROOT / "client_data" / "concord testing data june.xlsx"
MONEY = ('net_premium', 'sum_insured', 'od_amount', 'tp_amount',
         'gst_amount')


def md5(path):
    h = hashlib.md5()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def subpaise(v):
    if v is None:
        return False
    d = Decimal(str(v))
    return d != d.quantize(Decimal('0.01'), rounding=ROUND_HALF_EVEN)


def main():
    con = sqlite3.connect("file:%s?mode=ro" % REAL_DB.as_posix(), uri=True)
    con.row_factory = sqlite3.Row
    cur = con.cursor()

    print("[1] sub-paise stored values, raw SQL route (mode=ro)")
    for table, where in (("core_ingestionrow", "batch_id=6"),
                         ("core_ingestionrow", "batch_id=7"),
                         ("core_policy", "1=1")):
        rows = list(cur.execute("SELECT * FROM %s WHERE %s" % (table, where)))
        counts = {f: 0 for f in MONEY}
        examples = []
        for r in rows:
            for f in MONEY:
                if subpaise(r[f]):
                    counts[f] += 1
                    if len(examples) < 3:
                        examples.append((r['id'], f, r[f]))
        print("   %s [%s] rows=%d  %s  e.g. %s"
              % (table, where, len(rows),
                 {f: c for f, c in counts.items() if c} or 'NONE', examples))

    print("\n[2] HALF_EVEN vs HALF_UP on every sub-paise stored value")
    differ = same = 0
    for r in cur.execute("SELECT net_premium, sum_insured, od_amount, "
                         "tp_amount, gst_amount FROM core_ingestionrow "
                         "WHERE batch_id IN (6,7)"):
        for f in MONEY:
            v = r[f]
            if v is None or not subpaise(v):
                continue
            d = Decimal(str(v))
            he = d.quantize(Decimal('0.01'), rounding=ROUND_HALF_EVEN)
            hu = d.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
            if he != hu:
                differ += 1
                print("   DIFFERS: %s %s -> HALF_EVEN %s / HALF_UP %s"
                      % (f, v, he, hu))
            else:
                same += 1
    print("   sub-paise values checked: %d; HALF_EVEN==HALF_UP for all "
          "but %d" % (differ + same, differ))

    print("\n[3] sum drift per batch (raw-stored sum vs per-row-2dp sum)")
    for batch, extra in ((6, ""), (6, " AND status='HELD'"), (7, "")):
        raws = [r[0] for r in cur.execute(
            "SELECT net_premium FROM core_ingestionrow WHERE batch_id=%d%s "
            "AND net_premium IS NOT NULL" % (batch, extra))]
        raw_sum = sum(Decimal(str(v)) for v in raws)
        q_sum = sum(Decimal(str(v)).quantize(Decimal('0.01'),
                                             rounding=ROUND_HALF_EVEN)
                    for v in raws)
        print("   batch %d%-18s n=%3d raw=%14s 2dp=%14s delta=%s"
              % (batch, extra or ' (all)', len(raws), raw_sum, q_sum,
                 q_sum - raw_sum))

    print("\n[4] promotion delta: staged net_premium vs the Policy's")
    tot = Decimal('0')
    n = 0
    for r in cur.execute(
            "SELECT r.net_premium AS s, p.net_premium AS p FROM "
            "core_ingestionrow r JOIN core_policy p ON p.id=r.policy_id "
            "WHERE r.batch_id IN (6,7) AND r.net_premium IS NOT NULL"):
        d = abs(Decimal(str(r['s'])) - Decimal(str(r['p'])))
        if d:
            n += 1
            tot += d
    print("   consolidated rows where staged != policy: %d; total "
          "absolute delta: %s rupees" % (n, tot))

    print("\n[5] the file's own cells (provenance: the sub-paise is the "
          "client's)")
    wb = openpyxl.load_workbook(XLSX, read_only=True, data_only=True)
    ws = wb.worksheets[0]
    rows = list(ws.iter_rows(values_only=True))
    wb.close()
    hdr = [('' if c is None else str(c).strip()) for c in rows[0]]
    i_np = hdr.index('net_premium')
    for n_ in (259, 262, 272):
        print("   sheet row %d net_premium cell: %r" % (n_, rows[n_ - 1][i_np]))
    sub_file = sum(1 for r in rows[1:]
                   if r and len(r) > i_np and isinstance(r[i_np], float)
                   and subpaise(r[i_np]))
    print("   file rows with a sub-paise net_premium cell: %d" % sub_file)
    con.close()

    # ORM route (second derivation): what a consumer reading the field sees
    scratch = Path(sys.argv[1]) if len(sys.argv) > 1 else \
        Path(os.environ.get("TEMP", ".")) / "phaseC_c7"
    scratch.mkdir(parents=True, exist_ok=True)
    copy = scratch / "db_copy.sqlite3"
    shutil.copyfile(REAL_DB, copy)
    sys.path.insert(0, str(ROOT / "backend"))
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "concord.settings")
    import django
    django.setup()
    from django.conf import settings
    settings.DATABASES["default"]["NAME"] = str(copy)
    from core.models import IngestionRow
    print("\n[6] ORM route on the same rows (what every Django consumer "
          "sees)")
    for rid in (None,):
        rows_ = IngestionRow.objects.filter(
            batch_id=7, source_row_number__in=(259, 262, 272))
        for r in rows_.order_by('source_row_number'):
            print("   row %d ORM net_premium: %s (type %s)"
                  % (r.source_row_number, r.net_premium,
                     type(r.net_premium).__name__))


if __name__ == '__main__':
    main()
