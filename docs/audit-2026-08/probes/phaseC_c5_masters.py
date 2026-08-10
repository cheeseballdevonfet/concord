"""Phase C probe C5: master data vs the client's own sources.

Partner master (80 rows) against: the five 2026-08-07 partner-API sample
pages (the real /api/vendors/list wire), the Sub-Broker list (both on-disk
versions, md5-diffed first per rule 1.4), and Pooja's filled sheet's 10
NEW names. Field comparisons per the finance-confirmed mappings:
partner_type Regular/SAAS -> TYPE_1/TYPE_2, GST_registered exact-string,
tds_percentage_rate 2/1 -> ORGANISATION/INDIVIDUAL (0 -> unset),
state name -> IndianState code. Insurer master (23) vs the closure file's
spellings.

READ-ONLY: ORM on a byte-identical scratch copy; client files opened
read-only; writes nothing.

Usage:  .venv\\Scripts\\python docs/audit-2026-08/probes/phaseC_c5_masters.py [scratch_dir]
"""
import hashlib
import json
import os
import shutil
import sys
from pathlib import Path

import openpyxl

ROOT = Path(__file__).resolve().parents[3]
REAL_DB = ROOT / "backend" / "db.sqlite3"
CD = ROOT / "client_data"
API_PAGES = [CD / ("partner_details_api_sample_2026-08-07_page%d.json" % i)
             for i in range(1, 6)]
SUBB_NEW = CD / "Sub_Brokers_List_23-07-2026_1784794714 (1) (1).xlsx"
SUBB_OLD = CD / "Sub_Brokers_List_23-07-2026_1784794714.xlsx"


def md5(path):
    h = hashlib.md5()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def read_subbroker(path):
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    ws = wb.worksheets[0]
    rows = list(ws.iter_rows(values_only=True))
    wb.close()
    header = [str(c).strip() if c else '' for c in rows[0]]
    io = header.index('Organization Name')
    ic = header.index('Short Code')
    out = []
    for r in rows[1:]:
        if r and r[io]:
            out.append((str(r[io]).strip(), str(r[ic]).strip()
                        if r[ic] else ''))
    return out


def main():
    scratch = Path(sys.argv[1]) if len(sys.argv) > 1 else \
        Path(os.environ.get("TEMP", ".")) / "phaseC_c5"
    scratch.mkdir(parents=True, exist_ok=True)
    copy = scratch / "db_copy.sqlite3"
    shutil.copyfile(REAL_DB, copy)
    print("real db md5: %s / copy: %s" % (md5(REAL_DB), md5(copy)))

    sys.path.insert(0, str(ROOT / "backend"))
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "concord.settings")
    import django
    django.setup()
    from django.conf import settings
    settings.DATABASES["default"]["NAME"] = str(copy)

    from core import normalize
    from core.models import Insurer, IngestionRow, Partner, state_code_for_name

    print("\n[1] the API sample pages (2026-08-07)")
    api = {}
    for p in API_PAGES:
        d = json.loads(p.read_text(encoding="utf-8"))
        for item in d["response"]:
            api[item["short_code"]] = item
    print("   records: %d across 5 pages" % len(api))
    gst_vals = sorted({repr(i.get("GST_registered")) for i in api.values()})
    tds_vals = sorted({repr(i.get("tds_percentage_rate"))
                       for i in api.values()})
    typ_vals = sorted({repr(i.get("partner_type")) for i in api.values()})
    print("   GST_registered values: %s" % gst_vals)
    print("   tds_percentage_rate values: %s" % tds_vals)
    print("   partner_type values: %s" % typ_vals)
    gstin_keys = sorted({k for i in api.values() for k in i
                         if 'gst' in k.lower() and k != 'GST_registered'})
    print("   other gst-ish keys: %s" % gstin_keys)

    print("\n[2] sub-broker list versions (rule 1.4: distinct sources?)")
    print("   old md5: %s" % md5(SUBB_OLD))
    print("   new md5: %s" % md5(SUBB_NEW))
    old = read_subbroker(SUBB_OLD)
    new = read_subbroker(SUBB_NEW)
    print("   rows: old %d / new %d; set diff old-new %s / new-old %s"
          % (len(old), len(new),
             sorted(set(old) - set(new)) or '-',
             sorted(set(new) - set(old)) or '-'))

    print("\n[3] partner master vs API, field by field")
    api_by_org = {normalize.normalize_name(i["organization_name"]): i
                  for i in api.values()}
    partners = list(Partner.objects.all().order_by('name'))
    matched = []
    unmatched_master = []
    for p in partners:
        rec = None
        if p.partner_code and p.partner_code in api:
            rec = api[p.partner_code]
        elif normalize.normalize_name(p.name) in api_by_org:
            rec = api_by_org[normalize.normalize_name(p.name)]
        if rec is None:
            unmatched_master.append(p.name)
        else:
            matched.append((p, rec))
    print("   master rows: %d; matched to an API record: %d" %
          (len(partners), len(matched)))
    print("   master rows with NO API record (synthetic + strays): %s"
          % unmatched_master)
    api_matched_codes = {rec["short_code"] for _, rec in matched}
    api_unmatched = sorted(set(api) - api_matched_codes)
    print("   API records with NO master row: %s" % (api_unmatched or '-'))

    diffs = 0
    for p, rec in sorted(matched, key=lambda t: t[0].name):
        problems = []
        if p.name != rec["organization_name"].strip():
            problems.append("name master=%r api=%r"
                            % (p.name, rec["organization_name"]))
        want_type = {'Regular': 'TYPE_1', 'SAAS': 'TYPE_2'}.get(
            rec.get("partner_type"))
        if want_type and p.partner_type != want_type:
            problems.append("partner_type master=%s api=%s(%s)"
                            % (p.partner_type, rec.get("partner_type"),
                               want_type))
        want_gst = rec.get("GST_registered") == "GST Registered"
        if p.gst_registered != want_gst:
            problems.append("gst_registered master=%s api=%r"
                            % (p.gst_registered, rec.get("GST_registered")))
        tds = rec.get("tds_percentage_rate")
        want_tds = {2: 'ORGANISATION', 1: 'INDIVIDUAL',
                    '2': 'ORGANISATION', '1': 'INDIVIDUAL'}.get(tds)
        if want_tds and p.tds_basis != want_tds:
            problems.append("tds_basis master=%s api=%r(%s)"
                            % (p.tds_basis, tds, want_tds))
        if not want_tds and tds in (0, '0') and p.tds_basis:
            problems.append("tds api=0 but master basis=%s" % p.tds_basis)
        want_state = state_code_for_name(rec.get("state") or '')
        if want_state and p.state_code and p.state_code != want_state:
            problems.append("state master=%s api=%r(%s)"
                            % (p.state_code, rec.get("state"), want_state))
        if want_state and not p.state_code:
            problems.append("state EMPTY in master, api=%r(%s)"
                            % (rec.get("state"), want_state))
        if p.partner_code and p.partner_code != rec["short_code"]:
            problems.append("code master=%r api=%r"
                            % (p.partner_code, rec["short_code"]))
        if not p.partner_code:
            problems.append("partner_code UNSET (api %r)"
                            % rec["short_code"])
        if problems:
            diffs += 1
            print("   %r: %s" % (p.name, '; '.join(problems)))
    print("   matched rows with at least one field difference: %d of %d"
          % (diffs, len(matched)))

    tally = {'gst_flip': [], 'tds_flip': [], 'tds_zeroed': [],
             'state_missing': [], 'state_conflict': [], 'name_drift': []}
    june_partners = set(
        Partner.objects.filter(
            policies__ingestion_batch_id__in=(6, 7)).values_list(
            'name', flat=True))
    for p, rec in matched:
        tds = rec.get("tds_percentage_rate")
        want_tds = {2: 'ORGANISATION', 1: 'INDIVIDUAL',
                    '2': 'ORGANISATION', '1': 'INDIVIDUAL'}.get(tds)
        if p.gst_registered != (rec.get("GST_registered")
                                == "GST Registered"):
            tally['gst_flip'].append(p.name)
        if want_tds and p.tds_basis != want_tds:
            tally['tds_flip'].append(p.name)
        if not want_tds and tds in (0, '0') and p.tds_basis:
            tally['tds_zeroed'].append(p.name)
        want_state = state_code_for_name(rec.get("state") or '')
        if want_state and not p.state_code:
            tally['state_missing'].append(p.name)
        if want_state and p.state_code and p.state_code != want_state:
            tally['state_conflict'].append(p.name)
        if p.name != rec["organization_name"].strip():
            tally['name_drift'].append(p.name)
    print("   class tallies (n, of which with consolidated June policies):")
    for k, names in tally.items():
        inj = sorted(set(names) & june_partners)
        print("     %-15s %2d  june: %s" % (k, len(names), inj or '-'))

    print("\n[4] Pooja's 10 NEW names vs the API list")
    new_names = ['LKP', 'Leaz9', 'Vishal Jain', 'Mona Aswin Jain',
                 'Birla Building', 'Chirag Thakker - Moneybhai',
                 'Law Accumen', 'Navjeet Venture', 'Sharmistha Guha',
                 'Vishal Arora']
    for name in new_names:
        key = normalize.normalize_name(name)
        hit = api_by_org.get(key)
        sub = [o for o, c in new
               if key and key in normalize.normalize_name(o)]
        print("   %r: api=%s sub-broker~%s"
              % (name, hit["short_code"] if hit else None, sub or '-'))

    print("\n[5] insurer master coverage vs the closure file")
    file_spellings = sorted(set(
        IngestionRow.objects.filter(batch_id=7).exclude(insurer_raw='')
        .exclude(source_row_number=311)
        .values_list('insurer_raw', flat=True)))
    from core.ingestion import resolve_insurer
    used = set()
    for s in file_spellings:
        ins = resolve_insurer(s)
        if ins:
            used.add(ins.canonical_name)
    print("   closure spellings: %d, all resolving into %d canonical "
          "insurers" % (len(file_spellings), len(used)))
    allc = {i.canonical_name for i in Insurer.objects.all()}
    print("   master insurers with NO closure row: %s"
          % sorted(allc - used))


if __name__ == '__main__':
    main()
