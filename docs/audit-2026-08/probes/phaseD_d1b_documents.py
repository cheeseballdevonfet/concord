"""Phase D probe D1 (2/3): the two OUTBOUND documents (Partner Payout MIS +
Payout Advice), cross-footed and guard-checked.

Audit phase D of docs/SPRINT_SYSTEM_AUDIT_PLAN.md. For every partner on the
2026-07 (synthetic) sheet:

  - MIS payload: paid rows re-summed vs totals; gross + GST - TDS +
    rounding_adjustment == net; held rows carry NO money cell;
  - MIS xlsx: held rows = the HOLD marker in every money column; the
    totals row equals the payload's Python-summed Decimals;
  - Advice payload: taxable + GST - TDS + adjustment == net; CGST + SGST
    sums EXACTLY to the GST total; advice net == MIS net; the unset
    HSN/SAC + payment-terms lines print 'Not on record';
  - internal-token scan over both payloads and both workbooks;
  - the s71 NOT-YET-APPROVED marker is confirmed PRESENT on both exported
    workbooks of a partner with unsigned members;
  - view guards: an on-hold partner's preview = LOUD 400 (both docs), via
    the real view classes (APIRequestFactory + force_authenticate - no
    session row, no last_login write);
  - the frozen-copy fallback: a GENERATED batch with NO stored Document
    (the pre-E2 seed batches) serves a LIVE re-derivation silently;
  - _split_gst odd-paisa behaviour (docstring says half-up; quantize's
    default is ROUND_HALF_EVEN - 0.01 -> cgst 0.00 shows the difference).

READ-ONLY: the ORM runs on a byte-copy of the DB (phase-G convention).

Usage:
  .venv\\Scripts\\python docs/audit-2026-08/probes/phaseD_d1b_documents.py [scratch_dir]
"""
import datetime
import hashlib
import os
import re
import shutil
import sys
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
REAL_DB = ROOT / "backend" / "db.sqlite3"
JUL = datetime.date(2026, 7, 1)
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


def main():
    scratch = Path(sys.argv[1]) if len(sys.argv) > 1 else \
        Path(os.environ.get("TEMP", ".")) / "phaseD_d1b"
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
    from rest_framework.test import APIRequestFactory, force_authenticate
    from core import (dashboard, invoices, invoices_export, models, payouts,
                      views)

    def scan(label, strings):
        hits = {}
        for where, s in strings:
            if not isinstance(s, str):
                continue
            for m in UPPER.findall(s) + LOWER.findall(s):
                hits.setdefault(m, []).append((where, s))
        if hits:
            print("  TOKENS in %s:" % label)
            for tok, ws in sorted(hits.items()):
                print("    %-24s x%d  %s = %r"
                      % (tok, len(ws), ws[0][0], ws[0][1][:110]))
        else:
            print("  TOKENS in %s: none" % label)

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

    def pstrings(payload, prefix=""):
        out = []
        if isinstance(payload, dict):
            for k, v in payload.items():
                out += pstrings(v, "%s.%s" % (prefix, k))
        elif isinstance(payload, list):
            for i, v in enumerate(payload):
                out += pstrings(v, "%s[%d]" % (prefix, i))
        elif isinstance(payload, str):
            out.append((prefix, payload))
        return out

    print("\n-- held-record attention reasons (verbatim) --")
    for r in payouts.scope_for_cycle(JUL):
        ds = payouts.display_status(r)
        if ds in ("hold", "mismatch", "pending"):
            print("record %s | partner %r | ds=%s | reason=%r"
                  % (r.id, r.policy.partner.name, ds,
                     dashboard._attention_reason(r)))

    partners = list(models.Partner.objects.filter(
        policies__ingestion_batch__cycle_month=JUL).distinct()
        .order_by("name"))
    print("\npartners on the 2026-07 sheet: %s" % [p.name for p in partners])

    for p in partners:
        print("\n=== partner %s (%s) gst_reg=%s state=%r gstin=%r ==="
              % (p.id, p.name, p.gst_registered, p.state_code, p.gstin))
        try:
            mis = invoices.partner_mis_document(JUL, p.id)
        except ValueError as exc:
            print("  MIS payload REFUSED (LOUD): %s" % exc)
            continue
        paid_rows = [r for r in mis["rows"] if r["paid"]]
        held_rows = [r for r in mis["rows"] if not r["paid"]]
        print("  MIS rows: %d paid + %d held | adj=%s"
              % (len(paid_rows), len(held_rows), mis["rounding_adjustment"]))
        if mis["totals"]:
            for k in ("gross", "gst", "tds", "net"):
                resum = sum((D(r["cells"][k]) for r in paid_rows
                             if r["cells"][k] is not None), ZERO)
                ok = D(mis["totals"][k]) == resum
                print("  MIS foot %-5s rows=%s totals=%s %s"
                      % (k, resum, mis["totals"][k],
                         "OK" if ok else "**BREAK**"))
            t = {k: D(mis["totals"][k]) for k in ("gross", "gst", "tds", "net")}
            adj = D(mis["rounding_adjustment"]) if mis["rounding_adjustment"] \
                else ZERO
            lhs = t["gross"] + t["gst"] - t["tds"] + adj
            print("  MIS cross-foot gross+gst-tds+adj=%s net=%s %s"
                  % (lhs, t["net"], "OK" if lhs == t["net"] else "**BREAK**"))
            held_cells = [r for r in held_rows
                          if any(r["cells"][k] is not None
                                 for k in ("rate", "gross", "gst", "tds",
                                           "net"))]
            print("  held rows with money cells: %d %s"
                  % (len(held_cells), "OK" if not held_cells else "**BREAK**"))
        for h in mis["held_excluded"]:
            print("  held_excluded: %r" % h)

        try:
            adv = invoices.partner_payout_advice(JUL, p.id)
        except ValueError as exc:
            print("  ADVICE payload REFUSED (LOUD): %s" % exc)
            continue
        g = adv["gst"]
        tax, tds = D(adv["taxable_value"]), D(adv["tds"]["amount"])
        gtot, net = D(g["total"]), D(adv["net_payable"])
        adj = D(adv["rounding_adjustment"]) if adv["rounding_adjustment"] \
            else ZERO
        print("  ADVICE %s: taxable=%s gst=%s tds=%s adj=%s net=%s foot %s"
              % (adv["advice_no"], tax, gtot, tds, adj, net,
                 "OK" if tax + gtot - tds + adj == net else "**BREAK**"))
        print("  ADVICE gst: applicable=%s disposition=%s cgst=%s sgst=%s "
              "igst=%s withheld=%s"
              % (g["applicable"], g["disposition"], g["cgst"], g["sgst"],
                 g["igst"], g["split_withheld"]))
        if g["cgst"] is not None:
            ok = D(g["cgst"]) + D(g["sgst"]) == gtot
            print("  ADVICE cgst+sgst=%s total=%s %s"
                  % (D(g["cgst"]) + D(g["sgst"]), gtot,
                     "OK" if ok else "**BREAK**"))
        if mis["totals"]:
            print("  ADVICE net == MIS net: %s"
                  % ("OK" if net == D(mis["totals"]["net"]) else "**BREAK**"))
        print("  ADVICE hsn_sac=%r payment_terms=%r"
              % (adv["hsn_sac"], adv["payment_terms"]))
        print("  ADVICE supply note: %r" % adv["place_of_supply"]["note"][:120])

        mpath = scratch / ("d1b-mis-%d.xlsx" % p.id)
        apath = scratch / ("d1b-advice-%d.xlsx" % p.id)
        invoices_export.build_partner_mis_xlsx(mis).save(mpath)
        invoices_export.build_payout_advice_xlsx(adv).save(apath)
        mwb, mstr = wb_strings(mpath)
        awb, astr = wb_strings(apath)
        ws = mwb.active
        hold_breaks = 0
        for i, row in enumerate(mis["rows"]):
            if not row["paid"]:
                for c in (5, 6, 7, 8, 9):
                    if ws.cell(row=5 + i, column=c).value != "HOLD":
                        hold_breaks += 1
        print("  MIS xlsx held-marker breaks: %d" % hold_breaks)
        if mis["totals"]:
            trow = 4 + len(mis["rows"]) + 1
            for c, k in ((6, "gross"), (7, "gst"), (8, "tds"), (9, "net")):
                fv = ws.cell(row=trow, column=c).value
                ok = fv is not None and \
                    D(fv).quantize(Decimal("0.01")) == D(mis["totals"][k])
                print("  MIS xlsx totals %-5s file=%s payload=%s %s"
                      % (k, fv, mis["totals"][k], "OK" if ok else "**BREAK**"))
        scan("mis payload p%d" % p.id, pstrings(mis))
        scan("mis.xlsx p%d" % p.id, mstr)
        scan("advice payload p%d" % p.id, pstrings(adv))
        scan("advice.xlsx p%d" % p.id, astr)
        for row in awb.active.iter_rows(min_col=1, max_col=2):
            lab, val = row[0].value, row[1].value
            if lab in ("Partner GSTIN", "Partner state", "HSN / SAC",
                       "Payment terms", "Place of supply", "GST split", "GST"):
                print("  advice line %-16s = %r" % (lab, val))
        marks = [c.value for w in (mwb, awb)
                 for row in w.active.iter_rows() for c in row
                 if isinstance(c.value, str) and "NOT YET APPROVED" in c.value]
        print("  NOT-YET-APPROVED markers on the two workbooks: %r" % marks)

    print("\n-- view-level guards --")
    factory = APIRequestFactory()
    fin = models.User.objects.filter(role=models.Role.FINANCE).first()
    greencabs = models.Partner.objects.filter(name="GreenCabs Mobility").first()
    for slug in ("mis", "invoice"):
        req = factory.get("/api/invoices/partner/%d/%s/?cycle=2026-07"
                          % (greencabs.id, slug))
        force_authenticate(req, user=fin)
        resp = views.InvoiceDocumentView.as_view()(
            req, partner_id=greencabs.id, doc=slug)
        print("on-hold partner %s preview -> HTTP %s %r"
              % (slug, resp.status_code, getattr(resp, "data", None)))

    pb = models.PayoutBatch.objects.order_by("pk").first()
    stored = invoices.stored_document(JUL, pb.partner_id, "mis")
    print("batch %s status=%s stored_document=%r Document.count=%d"
          % (pb.pk, pb.status, stored, models.Document.objects.count()))
    req = factory.get("/api/invoices/partner/%d/mis/export/?cycle=2026-07"
                      % pb.partner_id)
    force_authenticate(req, user=fin)
    resp = views.InvoiceDocumentExportView.as_view()(
        req, partner_id=pb.partner_id, doc="mis")
    body = resp.content if hasattr(resp, "content") else b""
    print("export for GENERATED batch w/o stored doc -> HTTP %s, %d bytes, "
          "disposition=%r  (LIVE re-derivation served, no marker)"
          % (resp.status_code, len(body), resp.get("Content-Disposition")))

    print("\n-- _split_gst odd-paisa --")
    for v in ("0.01", "0.03", "99.99", "18.27", "28677.97"):
        c, s = invoices._split_gst(D(v))
        print("total=%s -> cgst=%s sgst=%s sum-exact=%s"
              % (v, c, s, c + s == D(v)))

    idx = invoices.build_index(JUL)
    print("\nbuild_index kpis=%s counts=%s" % (idx["kpis"], idx["counts"]))
    for row in idx["rows"]:
        print("  %r status=%s net=%s can_generate=%s unapproved=%d"
              % (row["partner"], row["status"], row["net_payable"],
                 row["can_generate"], row["unapproved_count"]))
    log = invoices.send_log(JUL)
    print("send_log rows=%d dispatched=%s" % (len(log["rows"]),
                                              log["dispatched"]))
    print("\nreal db md5 after: %s (must equal the first line)" % md5(REAL_DB))
    print("DONE phaseD_d1b_documents")


if __name__ == "__main__":
    main()
