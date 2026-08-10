"""Phase D probe D1 (1/3): the six BRD reports + zero sweep + the Master
Payout A1b export, cross-footed THREE ways.

Audit phase D of docs/SPRINT_SYSTEM_AUDIT_PLAN.md. For each report payload
on the synthetic cycle (2026-07, the only cycle carrying CommissionRecords)
and the REAL June cycle (2026-06):

  (i)   payload-internal: every money/int column of the rows re-summed in
        Decimal and compared to the payload's totals row;
  (ii)  xlsx load-back: the export written to the scratch dir, reloaded
        with openpyxl, its data cells re-summed against its totals cell;
  (iii) raw SQL over file:backend/db.sqlite3?mode=ro with an INDEPENDENT
        display-status classification (the rule-1.3 money second route).

Every artifact is also scanned for internal tokens (UPPER_SNAKE and
lower_snake vocabulary) and the Master Payout export is traced record by
record (policy_no + net payable + the HOLD marker on every held record's
computed-money column).

READ-ONLY: the ORM runs on a byte-copy of the DB (phase-G convention); the
SQL route opens the real file with mode=ro; workbooks land in the scratch
dir only.

Usage:
  .venv\\Scripts\\python docs/audit-2026-08/probes/phaseD_d1_reports.py [scratch_dir]
"""
import datetime
import hashlib
import os
import re
import shutil
import sqlite3
import sys
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
REAL_DB = ROOT / "backend" / "db.sqlite3"
CYCLES = [datetime.date(2026, 7, 1), datetime.date(2026, 6, 1)]
ZERO = Decimal("0")
UPPER = re.compile(r"\b[A-Z][A-Z0-9]*(?:_[A-Z0-9]+)+\b")
LOWER = re.compile(r"\b[a-z][a-z0-9]*(?:_[a-z0-9]+)+\b")


def md5(path):
    h = hashlib.md5()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def D(v):
    return Decimal(str(v))


def q2(v):
    return None if v is None else D(v).quantize(Decimal("0.01"))


def scan_tokens(label, strings):
    hits = {}
    for where, s in strings:
        if not isinstance(s, str):
            continue
        for m in UPPER.findall(s) + LOWER.findall(s):
            hits.setdefault(m, []).append(where)
    if hits:
        print("  TOKENS in %s:" % label)
        for tok, wheres in sorted(hits.items()):
            print("    %-28s x%d  e.g. %s" % (tok, len(wheres), wheres[0]))
    else:
        print("  TOKENS in %s: none" % label)


def payload_strings(payload, prefix=""):
    out = []
    if isinstance(payload, dict):
        for k, v in payload.items():
            out += payload_strings(v, "%s.%s" % (prefix, k))
    elif isinstance(payload, list):
        for i, v in enumerate(payload):
            out += payload_strings(v, "%s[%d]" % (prefix, i))
    elif isinstance(payload, str):
        out.append((prefix, payload))
    return out


def main():
    scratch = Path(sys.argv[1]) if len(sys.argv) > 1 else \
        Path(os.environ.get("TEMP", ".")) / "phaseD_d1"
    scratch.mkdir(parents=True, exist_ok=True)
    copy = scratch / "db_copy.sqlite3"
    shutil.copyfile(REAL_DB, copy)
    print("real db md5: %s" % md5(REAL_DB))
    print("copy    md5: %s  (ORM runs on the copy)" % md5(copy))

    sys.path.insert(0, str(ROOT / "backend"))
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "concord.settings")
    import django
    django.setup()
    from django.conf import settings
    settings.DATABASES["default"]["NAME"] = str(copy)

    from openpyxl import load_workbook
    from core import models, payouts, reports, reports_export

    def wb_strings(path):
        wb = load_workbook(path)
        out = []
        for ws in wb.worksheets:
            for row in ws.iter_rows():
                for cell in row:
                    if isinstance(cell.value, str):
                        out.append(("%s!%s" % (ws.title, cell.coordinate),
                                    cell.value))
        return wb, out

    print("\n-- inventory --")
    for b in models.IngestionBatch.objects.order_by("pk"):
        print("batch %s | cycle %s | status %s | file %r | counts %s"
              % (b.pk, b.cycle_month, b.status, b.original_filename,
                 b.counts()))
    print("CommissionRecord total: %d | Document: %d | PayoutBatch: %d | "
          "CommissionHold: %d"
          % (models.CommissionRecord.objects.count(),
             models.Document.objects.count(),
             models.PayoutBatch.objects.count(),
             models.CommissionHold.objects.count()))

    # -- (iii) the raw-SQL independent classification (mode=ro, REAL file) --
    con = sqlite3.connect("file:%s?mode=ro" % REAL_DB.as_posix(), uri=True)
    con.row_factory = sqlite3.Row

    def sql_records(cycle):
        rows = con.execute(
            """
            SELECT cr.id, cr.status, cr.net_payable, cr.gross_referral,
                   cr.gst_amount, cr.tds_amount
            FROM core_commissionrecord cr
            JOIN core_policy p ON p.id = cr.policy_id
            JOIN core_ingestionbatch b ON b.id = p.ingestion_batch_id
            WHERE b.cycle_month = ? AND cr.status != 'REJECTED'
            """, (cycle.isoformat(),)).fetchall()
        out = []
        for r in rows:
            item = con.execute(
                """
                SELECT hold_state, match_result
                FROM core_reconciliationitem
                WHERE commission_record_id = ?
                ORDER BY created_at DESC, id DESC LIMIT 1
                """, (r["id"],)).fetchone()
            if r["status"] == "HOLD":
                ds = "hold"
            elif item is None:
                ds = "calculated"
            elif item["hold_state"] == "OPEN":
                ds = {"NOT_FOUND": "pending", "MISMATCH": "mismatch"}.get(
                    item["match_result"], "hold")
            else:
                ds = "reconciled"
            out.append((r, ds))
        return out

    for cycle in CYCLES:
        tag = cycle.strftime("%Y-%m")
        print("\n================ CYCLE %s ================" % tag)
        sqlrecs = sql_records(cycle)
        sql_payable = [r for (r, ds) in sqlrecs
                       if ds in ("reconciled", "calculated")
                       and r["net_payable"] is not None]
        sql_tot = {k: sum((q2(r[k]) or ZERO for r in sql_payable), ZERO)
                   for k in ("gross_referral", "gst_amount", "tds_amount",
                             "net_payable")}
        print("SQL route: records=%d payable=%d sums=%s"
              % (len(sqlrecs), len(sql_payable),
                 {k: str(v) for k, v in sql_tot.items()}))

        for key in reports.REPORT_KEYS:
            payload = reports.build_report(key, cycle)
            rows, totals = payload["rows"], payload["totals"]
            print("\n--- %s [%s]: rows=%d totals=%s blocked=%s"
                  % (key, tag, len(rows), "yes" if totals else "none",
                     "yes" if payload["blocked"] else "no"))

            if totals:
                money_keys = [c["key"] for c in payload["columns"]
                              if c["kind"] == "money"]
                int_keys = [c["key"] for c in payload["columns"]
                            if c["kind"] == "int"]
                for k in money_keys:
                    resum = sum((D(r["cells"][k]) for r in rows
                                 if r["cells"].get(k) is not None), ZERO)
                    tv = totals.get(k)
                    ok = (tv is None and resum == ZERO) or (
                        tv is not None and D(tv) == resum)
                    print("  foot %-10s rows-sum=%s totals=%s %s"
                          % (k, resum, tv, "OK" if ok else "**BREAK**"))
                for k in int_keys:
                    resum = sum(r["cells"][k] for r in rows
                                if r["cells"].get(k) is not None)
                    tv = totals.get(k)
                    print("  foot %-10s rows-sum=%s totals=%s %s"
                          % (k, resum, tv, "OK" if tv == resum else "**BREAK**"))
            if payload.get("aging"):
                n = sum(b["count"] for b in payload["aging"])
                amt = sum((D(b["amount"]) for b in payload["aging"]
                           if b["amount"] is not None), ZERO)
                print("  aging: bucket-count-sum=%d rows=%d %s | amount-sum=%s"
                      % (n, len(rows), "OK" if n == len(rows) else "**BREAK**",
                         amt))

            if key == "partner-payout" and totals:
                for pk, sk in (("gross", "gross_referral"),
                               ("gst", "gst_amount"), ("tds", "tds_amount"),
                               ("net", "net_payable")):
                    ok = D(totals[pk]) == sql_tot[sk]
                    print("  SQL2 %-6s payload=%s sql=%s %s"
                          % (pk, totals[pk], sql_tot[sk],
                             "OK" if ok else "**BREAK**"))
                print("  SQL2 policies payload=%s sql=%d %s"
                      % (totals["policies"], len(sql_payable),
                         "OK" if totals["policies"] == len(sql_payable)
                         else "**BREAK**"))
            if key == "gst-tds" and totals:
                for pk, sk in (("taxable", "gross_referral"),
                               ("gst", "gst_amount"), ("tds", "tds_amount")):
                    ok = D(totals[pk]) == sql_tot[sk]
                    print("  SQL2 %-7s payload=%s sql=%s %s"
                          % (pk, totals[pk], sql_tot[sk],
                             "OK" if ok else "**BREAK**"))

            scan_tokens("%s payload [%s]" % (key, tag),
                        payload_strings(payload))

            if payload["blocked"] is None and (rows or totals):
                path = scratch / ("d1-%s-%s.xlsx" % (key, tag))
                reports_export.build_report_xlsx(payload).save(path)
                wb, strings = wb_strings(path)
                ws = wb.active
                if totals:
                    money_cols = [i for i, c in enumerate(payload["columns"], 1)
                                  if c["kind"] == "money"]
                    totals_row = 4 + len(rows) + 1
                    for ci in money_cols:
                        col = payload["columns"][ci - 1]
                        file_total = ws.cell(row=totals_row, column=ci).value
                        resum = sum((D(ws.cell(row=rr, column=ci).value)
                                     for rr in range(5, 5 + len(rows))
                                     if ws.cell(row=rr, column=ci).value
                                     is not None), ZERO)
                        ft = q2(file_total)
                        ok = (ft or ZERO) == resum.quantize(Decimal("0.01"))
                        print("  xlsx %-10s cells-resum=%s totals-cell=%s %s"
                              % (col["key"], resum, file_total,
                                 "OK" if ok else "**BREAK**"))
                scan_tokens("%s.xlsx [%s]" % (key, tag), strings)

        print("\n--- master-payout A1b [%s]" % tag)
        path = scratch / ("d1-master-payout-%s.xlsx" % tag)
        reports_export.build_master_payout_xlsx(cycle).save(path)
        wb, strings = wb_strings(path)
        ws = wb.active
        n_data = ws.max_row - 4 if ws.max_row > 4 else 0
        scope = list(payouts.scope_for_cycle(cycle))
        print("  rows in file=%d scope=%d %s"
              % (n_data, len(scope),
                 "OK" if n_data == len(scope) else "**BREAK**"))
        calc_cols = {c: header for c, (header, kind, _res) in enumerate(
            reports_export.MASTER_PAYOUT_COLUMNS, start=1)
            if kind == "money_calc"}
        breaks = 0
        for i, rec in enumerate(scope):
            rr = 5 + i
            held = rec.net_payable is None
            for c, header in calc_cols.items():
                v = ws.cell(row=rr, column=c).value
                if held and v != "HOLD":
                    print("  **BREAK** held record %s col %s = %r"
                          % (rec.id, header, v))
                    breaks += 1
                if not held and v == "HOLD":
                    print("  **BREAK** payable record %s shows HOLD in %s"
                          % (rec.id, header))
                    breaks += 1
            if not held and q2(ws.cell(row=rr, column=32).value) != \
                    q2(rec.net_payable):
                print("  **BREAK** record %s net trace" % rec.id)
                breaks += 1
            if (ws.cell(row=rr, column=5).value or "") != \
                    (rec.policy.policy_no or ""):
                print("  **BREAK** row %d policy_no trace" % rr)
                breaks += 1
        print("  HOLD-marker + per-record trace: %d break(s) over %d records "
              "x %d calc cols" % (breaks, len(scope), len(calc_cols)))
        scan_tokens("master-payout.xlsx [%s]" % tag, strings)

    con.close()
    print("\nreal db md5 after: %s (must equal the first line)" % md5(REAL_DB))
    print("DONE phaseD_d1_reports")


if __name__ == "__main__":
    main()
