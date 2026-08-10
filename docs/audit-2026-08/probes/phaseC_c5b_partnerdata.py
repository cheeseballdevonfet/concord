"""Phase C probe C5b: the client's 'Partner Data' sheet vs the master.

The June Master Payout V2 workbook carries a 'Partner Data' sheet (127
rows): Partner Name / Partner Type ('T', 'Regular', 'Aggregate', 'Agent' -
a THIRD vocabulary, distinct from the API's Regular/SAAS) / GST Status
(GST / Non-GST). This probe resolves each name through the production
resolver and compares GST status against Partner.gst_registered, and
reports the type-vocabulary distribution (no mapping to TYPE_1/TYPE_2 is
pinned for 'Aggregate'/'Agent'/'T' anywhere - reported, not guessed).

READ-ONLY: workbook read_only, ORM on a scratch copy. Writes nothing.

Usage:  .venv\\Scripts\\python docs/audit-2026-08/probes/phaseC_c5b_partnerdata.py [scratch_dir]
"""
import os
import shutil
import sys
from collections import Counter
from pathlib import Path

import openpyxl

ROOT = Path(__file__).resolve().parents[3]
REAL_DB = ROOT / "backend" / "db.sqlite3"
V2 = ROOT / "client_data" / "June Master Payout _V2_after red delete.xlsx"


def main():
    scratch = Path(sys.argv[1]) if len(sys.argv) > 1 else \
        Path(os.environ.get("TEMP", ".")) / "phaseC_c5b"
    scratch.mkdir(parents=True, exist_ok=True)
    copy = scratch / "db_copy.sqlite3"
    shutil.copyfile(REAL_DB, copy)

    sys.path.insert(0, str(ROOT / "backend"))
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "concord.settings")
    import django
    django.setup()
    from django.conf import settings
    settings.DATABASES["default"]["NAME"] = str(copy)
    from core.ingestion import resolve_partner_detail

    wb = openpyxl.load_workbook(V2, read_only=True, data_only=True)
    ws = wb["Partner Data"]
    rows = []
    for r in ws.iter_rows(min_row=2, values_only=True):
        if r and r[1]:
            rows.append((str(r[1]).strip(),
                         str(r[3]).strip() if r[3] else '',
                         str(r[4]).strip() if r[4] else ''))
    wb.close()
    print("Partner Data rows with a name: %d" % len(rows))
    print("type vocabulary: %s" % Counter(t for _, t, _ in rows))
    print("gst vocabulary:  %s" % Counter(g for _, _, g in rows))

    resolved = unresolved = 0
    gst_flip = []
    for name, ptype, gst in rows:
        p, basis = resolve_partner_detail(name)
        if p is None:
            unresolved += 1
            continue
        resolved += 1
        want = gst.upper().startswith('GST')
        if gst and p.gst_registered != want:
            gst_flip.append((name, p.name, gst, p.gst_registered))
    print("resolved into the master: %d; unresolved: %d"
          % (resolved, unresolved))
    print("GST flips (sheet vs master) on resolvable names: %d"
          % len(gst_flip))
    for f in gst_flip:
        print("   sheet %r -> master %r: sheet=%r master gst_registered=%s"
              % f)

    print("\nMMPL absence from the other client sources:")
    import json as _json
    hits = []
    for i in range(1, 6):
        d = _json.loads((ROOT / "client_data" /
                         ("partner_details_api_sample_2026-08-07_page%d.json"
                          % i)).read_text(encoding="utf-8"))
        for item in d["response"]:
            blob = _json.dumps(item).lower()
            if 'mmpl' in blob or 'pansari' in blob:
                hits.append(item.get("short_code"))
    print("   API records mentioning MMPL/Pansari: %s" % (hits or 'NONE'))
    sub_hits = []
    for fn in ("Sub_Brokers_List_23-07-2026_1784794714 (1) (1).xlsx",
               "Sub_Brokers_List_23-07-2026_1784794714.xlsx"):
        wb2 = openpyxl.load_workbook(ROOT / "client_data" / fn,
                                     read_only=True, data_only=True)
        for row in wb2.worksheets[0].iter_rows(values_only=True):
            if row and any('mmpl' in str(c).lower() or
                           'pansari' in str(c).lower()
                           for c in row if c):
                sub_hits.append(row[:3])
        wb2.close()
    print("   sub-broker rows mentioning MMPL/Pansari: %s"
          % (sub_hits or 'NONE'))

    print("\nMMPL provenance (the one flip above):")
    from core.models import (AuditLog, Partner, PartnerSlabAssignment,
                             Policy)
    m = Partner.objects.get(name='MMPL - Naman Pansari')
    print("   partner id=%s code=%r type=%s gst=%s tds=%s state=%r "
          "slab_fk=%s created=%s"
          % (m.pk, m.partner_code, m.partner_type, m.gst_registered,
             m.tds_basis, m.state_code, m.partner_slab_id, m.created_at))
    print("   slab assignment rows: %d"
          % PartnerSlabAssignment.objects.filter(partner=m).count())
    for a in AuditLog.objects.filter(entity_type='Partner',
                                     entity_id=str(m.pk)):
        print("   audit %s %s: %s" % (a.pk, a.action,
                                      str(a.after_values)[:120]))
    pols = Policy.objects.filter(partner=m)
    print("   consolidated policies riding it: %d %s"
          % (pols.count(), sorted(pols.values_list('policy_no', flat=True))))


if __name__ == '__main__':
    main()
