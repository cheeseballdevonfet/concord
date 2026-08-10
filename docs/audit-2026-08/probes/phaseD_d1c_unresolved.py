"""Phase D probe D1 (3/3): the unresolved-name workbook on the REAL June
batches (6 = the original CONSOLIDATED staging, 7 = the s78 re-ingest).

Audit phase D of docs/SPRINT_SYSTEM_AUDIT_PLAN.md. For each batch:

  - unresolved_names.analyse() vs an INDEPENDENT re-derivation (this
    probe's own loop over the staged rows through ingestion.resolve_* -
    the rule-1.3 second route for the blocked-premium money figure);
  - the two un-duplication identities (rows and premium:
    insurer + partner - both == headline);
  - the workbook cross-footed sheet by sheet: Summary counts, per-sheet
    data-row counts and column sums, the printed Indian-grouped 'Total on
    this sheet' sentences parsed back and compared;
  - the file-defect sheet incl. the repeated-header row 311 flag;
  - internal-token scan + engineering-breadcrumb scan (batch ids, paths)
    over every cell - the s72 pre-send review classes.

READ-ONLY: the ORM runs on a byte-copy of the DB (phase-G convention);
workbooks land in the scratch dir only (the command's own repo-write
refusal is exercised separately - see the finding's evidence).

Usage:
  .venv\\Scripts\\python docs/audit-2026-08/probes/phaseD_d1c_unresolved.py [scratch_dir]
"""
import hashlib
import os
import re
import shutil
import sys
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
REAL_DB = ROOT / "backend" / "db.sqlite3"
ZERO = Decimal("0")
UPPER = re.compile(r"\b[A-Z][A-Z0-9]*(?:_[A-Z0-9]+)+\b")
LOWER = re.compile(r"\b[a-z][a-z0-9]*(?:_[a-z0-9]+)+\b")


def md5(path):
    h = hashlib.md5()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    scratch = Path(sys.argv[1]) if len(sys.argv) > 1 else \
        Path(os.environ.get("TEMP", ".")) / "phaseD_d1c"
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
    from core import ingestion, models, unresolved_export, unresolved_names

    for batch_id in (6, 7):
        batch = models.IngestionBatch.objects.get(pk=batch_id)
        print("\n================ BATCH %d (%s, %s) ================"
              % (batch_id, batch.status, batch.original_filename))
        analysis = unresolved_names.analyse(batch)
        head = analysis["headline"]
        print("HEADLINE: %s" % unresolved_names.headline_line(analysis))

        my_ins, my_par = {}, {}
        my_blocked = my_both = my_defects = 0
        my_prem = my_both_prem = ZERO
        my_ins_rows = my_par_rows = my_noprem = 0
        my_ins_prem = my_par_prem = ZERO
        for row in batch.rows.all().order_by("source_row_number", "id"):
            if row.status == models.IngestionRowStatus.ERROR:
                my_defects += 1
                continue
            iraw = (row.insurer_raw or "").strip()
            praw = (row.partner_raw or "").strip()
            ib = bool(iraw) and ingestion.resolve_insurer(iraw) is None
            pb = bool(praw) and ingestion.resolve_partner(praw) is None
            prem = row.net_premium or ZERO
            if ib:
                my_ins[iraw] = my_ins.get(iraw, 0) + 1
                my_ins_rows += 1
                my_ins_prem += prem
            if pb:
                my_par[praw] = my_par.get(praw, 0) + 1
                my_par_rows += 1
                my_par_prem += prem
            if ib and pb:
                my_both += 1
                my_both_prem += prem
            if ib or pb:
                my_blocked += 1
                if row.net_premium is None:
                    my_noprem += 1
                else:
                    my_prem += row.net_premium

        for name, a, b in (
                ("blocked_rows", head["blocked_rows"], my_blocked),
                ("net_premium", head["net_premium"], my_prem),
                ("distinct_insurers", head["distinct_insurers"], len(my_ins)),
                ("distinct_partners", head["distinct_partners"], len(my_par)),
                ("insurer_rows", head["insurer_rows"], my_ins_rows),
                ("partner_rows", head["partner_rows"], my_par_rows),
                ("insurer_premium", head["insurer_premium"], my_ins_prem),
                ("partner_premium", head["partner_premium"], my_par_prem),
                ("both_columns_rows", head["both_columns_rows"], my_both),
                ("defect_rows", head["defect_rows"], my_defects),
                ("rows_without_premium", head["rows_without_premium"],
                 my_noprem)):
            print("  2nd-route %-22s analyse=%s mine=%s %s"
                  % (name, a, b, "OK" if a == b else "**BREAK**"))
        ok1 = head["blocked_rows"] == (head["insurer_rows"]
                                       + head["partner_rows"]
                                       - head["both_columns_rows"])
        ok2 = head["net_premium"] == (head["insurer_premium"]
                                      + head["partner_premium"] - my_both_prem)
        print("  identity rows %s | identity premium %s (both_prem=%s)"
              % ("OK" if ok1 else "**BREAK**",
                 "OK" if ok2 else "**BREAK**", my_both_prem))
        print("  vs stored batch counts (STALE by design): HELD=%d, analyse "
              "blocked=%d" % (batch.counts()["HELD"], head["blocked_rows"]))

        path = scratch / ("d1c-unresolved-%d.xlsx" % batch_id)
        unresolved_export.build_workbook(analysis).save(path)
        wb = load_workbook(path)
        ws = wb["Summary"]
        summary = {}
        for row in ws.iter_rows(min_col=1, max_col=2):
            lab, val = row[0].value, row[1].value
            if lab and val is not None:
                summary[str(lab).strip()] = val
        for lab, want in (
                ("Company names to confirm", head["distinct_insurers"]),
                ("Partner names to confirm", head["distinct_partners"]),
                ("of which entirely hidden behind a company name",
                 head["masked_partners"]),
                ("Rows these names are blocking", head["blocked_rows"]),
                ("of which blocked on BOTH a company and a partner name",
                 head["both_columns_rows"]),
                ("Rows blocked with no premium in the file",
                 head["rows_without_premium"]),
                ("Rows that are a file problem, not a name",
                 head["defect_rows"])):
            got = summary.get(lab)
            print("  summary %-52r = %r want %r %s"
                  % (lab[:52], got, want, "OK" if got == want else "**BREAK**"))
        got = summary.get("Net premium on those rows")
        want2 = float(head["net_premium"].quantize(Decimal("0.01")))
        print("  summary net-premium = %r want %r %s"
              % (got, want2,
                 "OK" if got is not None and abs(got - want2) < 0.005
                 else "**BREAK**"))

        for title, entries, total_rows, total_prem in (
                ("Company names", analysis["insurers"], head["insurer_rows"],
                 head["insurer_premium"]),
                ("Partner names", analysis["partners"], head["partner_rows"],
                 head["partner_premium"])):
            s = wb[title]
            data_rows = 0
            col2_sum = 0
            col3_sum = ZERO
            for r in range(5, s.max_row + 1):
                if s.cell(row=r, column=2).value is None:
                    continue
                data_rows += 1
                col2_sum += s.cell(row=r, column=2).value
                v = s.cell(row=r, column=3).value
                if v is not None:
                    col3_sum += Decimal(str(v)).quantize(Decimal("0.01"))
            print("  %s: data-rows=%d (want %d) rows-col-sum=%d (want %d) %s"
                  % (title, data_rows, len(entries), col2_sum, total_rows,
                     "OK" if data_rows == len(entries)
                     and col2_sum == total_rows else "**BREAK**"))
            want3 = total_prem.quantize(Decimal("0.01"))
            print("  %s premium col sum=%s want %s %s"
                  % (title, col3_sum, want3,
                     "OK" if abs(col3_sum - want3)
                     <= Decimal("0.01") * max(1, len(entries))
                     else "**BREAK**"))
            for r in range(5, s.max_row + 1):
                v = s.cell(row=r, column=1).value
                if isinstance(v, str) and v.startswith("Total on this sheet"):
                    m = re.match(r"Total on this sheet: (\d+) row\(s\), "
                                 r"Rs ([\d,]+\.\d\d)\.", v)
                    if m:
                        n, amt = int(m.group(1)), m.group(2)
                        wamt = unresolved_names.fmt_inr(total_prem)
                        print("  %s printed total: n=%d want %d | amt=%s "
                              "want %s %s"
                              % (title, n, total_rows, amt, wamt,
                                 "OK" if n == total_rows and amt == wamt
                                 else "**BREAK**"))

        s = wb["Row defects"]
        d_rows = sum(1 for r in range(2, s.max_row + 1)
                     if s.cell(row=r, column=1).value is not None)
        print("  Row defects: data-rows=%d want %d %s"
              % (d_rows, len(analysis["defects"]),
                 "OK" if d_rows == len(analysis["defects"]) else "**BREAK**"))
        for d in analysis["defects"]:
            print("    defect row %-5s repeated_header=%s plain=%r"
                  % (d["source_row_number"], d["repeated_header"],
                     (d["plain_reason"] or "")[:100]))

        hits = {}
        crumbs = []
        for sname in wb.sheetnames:
            s = wb[sname]
            for row in s.iter_rows():
                for cell in row:
                    v = cell.value
                    if not isinstance(v, str):
                        continue
                    for m in UPPER.findall(v) + LOWER.findall(v):
                        hits.setdefault(m, []).append(
                            "%s!%s" % (sname, cell.coordinate))
                    low = v.lower()
                    if ("batch" in low and "header" not in low) \
                            or "\\" in v or "C:/" in v or "client_data" in low:
                        crumbs.append(("%s!%s" % (sname, cell.coordinate),
                                       v[:100]))
        if hits:
            print("  TOKENS in workbook:")
            for tok, ws_ in sorted(hits.items()):
                print("    %-24s x%d  %s" % (tok, len(ws_), ws_[0]))
        else:
            print("  TOKENS in workbook: none")
        print("  breadcrumbs (batch id / paths): %s" % (crumbs or "none"))

    print("\nreal db md5 after: %s (must equal the first line)" % md5(REAL_DB))
    print("DONE phaseD_d1c_unresolved")


if __name__ == "__main__":
    main()
