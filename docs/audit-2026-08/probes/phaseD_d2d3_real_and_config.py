"""Phase D probes D2 + D3: the outbound documents on REAL data, and the
document config local vs hosted vs unset.

Audit phase D of docs/SPRINT_SYSTEM_AUDIT_PLAN.md.

D2 - WITHOUT generating anything that could be sent:
  - Document / PayoutBatch / real-cycle CommissionRecord counts (local),
    and the same three model counts inside the PROVEN hosted dumps;
  - the real-72 partner split (synthetic = the seed's six + the two s60
    demo creates), the no-GSTIN-and-no-state set, the subset of it with
    consolidated June business, and the GST-registered-no-state set whose
    advice GST split prints WITHHELD;
  - the place-of-supply disposition matrix over the real partners under
    the PRODUCTION resolver (local home state), plus the pure-arithmetic
    flip list under the certificate-verified '19' (a comparison of two
    observed state codes - no config is written to test it).

D3 - the three DocumentConfig keys:
  - local rows (ORM over the DB copy);
  - hosted rows read from the 2026-08-10 pre/post-slice4 dump FILES (no
    live connection is made);
  - what an advice prints when a key is unset is observed in probe
    phaseD_d1b_documents.py ('Not on record' lines).

READ-ONLY: ORM on a byte-copy of the DB; dumps are parsed as files.

Usage:
  .venv\\Scripts\\python docs/audit-2026-08/probes/phaseD_d2d3_real_and_config.py \\
      [scratch_dir] [--backups C:/Users/tanix/concord-backups]
"""
import datetime
import hashlib
import json
import os
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
REAL_DB = ROOT / "backend" / "db.sqlite3"
JUN = datetime.date(2026, 6, 1)
TODAY = datetime.date(2026, 8, 11)

SYNTHETIC = {"Anand Insure", "Sundar Associates", "Patel and Co",
             "GreenLeaf Advisors", "GreenCabs Mobility",
             "Meridian Risk Advisors", "Bright Referrals",
             "MMPL - Naman Pansari"}


def md5(path):
    h = hashlib.md5()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    backups = Path("C:/Users/tanix/concord-backups")
    if "--backups" in sys.argv:
        backups = Path(sys.argv[sys.argv.index("--backups") + 1])
    scratch = Path(args[0]) if args else \
        Path(os.environ.get("TEMP", ".")) / "phaseD_d2d3"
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

    from core import document_config, invoices, models, payouts

    print("\n=== D2: the outbound documents on REAL data ===")
    print("local Document.objects.count() =", models.Document.objects.count())
    print("local PayoutBatch months:",
          sorted({str(b.month) for b in models.PayoutBatch.objects.all()}))
    print("scope_for_cycle(2026-06) records =",
          len(list(payouts.scope_for_cycle(JUN))))
    idx = invoices.build_index(JUN)
    print("build_index(2026-06): partners on sheet = %d, kpis = %s"
          % (len(idx["rows"]), idx["kpis"]))

    ps = list(models.Partner.objects.order_by("name"))
    real = [p for p in ps if p.name not in SYNTHETIC]
    print("\npartners: total=%d real(non-synthetic)=%d" % (len(ps), len(real)))
    no_both = [p for p in real if not (p.state_code or "").strip()
               and not (p.gstin or "").strip()]
    print("real partners with NO gstin AND NO state_code: %d" % len(no_both))
    print(sorted(p.name for p in no_both))
    june_ids = set(models.Policy.objects
                   .filter(ingestion_batch__cycle_month=JUN)
                   .values_list("partner_id", flat=True))
    with_june = [p for p in no_both if p.id in june_ids]
    print("...of which carry consolidated June policies: %d -> %s"
          % (len(with_june), sorted(p.name for p in with_june)))

    home_local = document_config.home_state_code(TODAY)
    print("\nlocal home_state_code(today) = %r" % home_local)
    counts = {}
    flips = []
    for p in real:
        disp, _home, theirs = invoices.place_of_supply(p, TODAY)
        counts[disp] = counts.get(disp, 0) + 1
        t = (p.state_code or "").strip()
        disp19 = "unknown" if not t else (
            "intra_state" if t == "19" else "inter_state")
        if t and disp != disp19:
            flips.append((p.name, t, disp, disp19))
    print("disposition counts under local home=%r: %s" % (home_local, counts))
    print("would FLIP under home=19 (certificate-verified): %d" % len(flips))
    for name, t, a, b in flips:
        print("   %-46s state=%s  %s -> %s" % (name[:46], t, a, b))
    gst_nostate = sorted(p.name for p in real
                         if p.gst_registered and not (p.state_code or "").strip())
    print("\nGST-registered real partners whose split prints WITHHELD "
          "(no state on record): %d -> %s" % (len(gst_nostate), gst_nostate))

    print("\n=== D3: document config - local vs hosted (proven dumps) ===")
    print("-- local rows --")
    for r in models.DocumentConfig.objects.order_by("pk"):
        print("  %s = %r effective %s archived %s note %r"
              % (r.key, r.value, r.effective_month, r.is_archived, r.note))

    for dump in ("concord-hosted-2026-08-10-pre-slice4-writes.json",
                 "concord-hosted-2026-08-10-post-slice4-writes.json"):
        path = backups / dump
        if not path.exists():
            print("\n-- hosted %s: FILE NOT FOUND at %s --" % (dump, path))
            continue
        data = json.loads(path.read_text(encoding="utf-8"))
        dc = [o for o in data if o["model"] == "core.documentconfig"]
        cc = [o for o in data if o["model"] == "core.calcconfig"]
        print("\n-- hosted %s (%d objects) --" % (dump, len(data)))
        print("  core.documentconfig rows: %d" % len(dc))
        for o in dc:
            print("    pk %s: %s" % (o["pk"], o["fields"]))
        print("  core.calcconfig rows: %d" % len(cc))
        for o in cc:
            f = o["fields"]
            print("    pk %s: key=%s value=%s effective=%s archived=%s"
                  % (o["pk"], f.get("key"), f.get("value"),
                     f.get("effective_month"), f.get("is_archived")))
        parts = [o for o in data if o["model"] == "core.partner"]
        nostate = [o for o in parts
                   if not (o["fields"].get("state_code") or "").strip()]
        gst_ns = [o for o in nostate if o["fields"].get("gst_registered")]
        print("  hosted partners: %d | no state_code: %d | GST-registered "
              "w/o state: %d" % (len(parts), len(nostate), len(gst_ns)))
        print("  hosted core.document: %d | payoutbatch: %d | "
              "commissionrecord: %d"
              % (len([o for o in data if o["model"] == "core.document"]),
                 len([o for o in data if o["model"] == "core.payoutbatch"]),
                 len([o for o in data
                      if o["model"] == "core.commissionrecord"])))

    print("\nreal db md5 after: %s (must equal the first line)" % md5(REAL_DB))
    print("DONE phaseD_d2d3_real_and_config")


if __name__ == "__main__":
    main()
