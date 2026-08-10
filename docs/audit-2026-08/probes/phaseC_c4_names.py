"""Phase C probe C4: name resolution - BOTH error directions, incl. the
s78 fresh aliases.

[1] key-collision sweep across canonical names and alias tables (a
    collision makes an alias dead or re-points a spelling - the expensive
    direction). [2] the deliberate holds still hold (in-house, new
    partners, no-target names). [3] the in-house head-token rule swept for
    false positives over every master name and every book spelling.
    [4] every applied alias byte-checked against Pooja's filled sheet (the
    authority), read directly from the sheet in this probe. [5] a full
    resolution census of the book's distinct spellings with basis. [6] the
    210 consolidated policies re-resolved today (drift check). [7] the 7
    fresh grid-membership pairs against the book-loaded vocabulary and the
    rates they steer to.

READ-ONLY: ORM on a byte-identical scratch copy; sheet opened read_only;
writes nothing.

Usage:  .venv\\Scripts\\python docs/audit-2026-08/probes/phaseC_c4_names.py [scratch_dir]
"""
import hashlib
import os
import shutil
import sys
from pathlib import Path

import openpyxl

ROOT = Path(__file__).resolve().parents[3]
REAL_DB = ROOT / "backend" / "db.sqlite3"
SHEET = ROOT / "client_data" / "name-mapping-for-pooja-2026-08-08 filled.xlsx"


def md5(path):
    h = hashlib.md5()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    scratch = Path(sys.argv[1]) if len(sys.argv) > 1 else \
        Path(os.environ.get("TEMP", ".")) / "phaseC_c4"
    scratch.mkdir(parents=True, exist_ok=True)
    copy = scratch / "db_copy.sqlite3"
    shutil.copyfile(REAL_DB, copy)
    print("real db md5: %s" % md5(REAL_DB))
    print("copy    md5: %s" % md5(copy))

    sys.path.insert(0, str(ROOT / "backend"))
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "concord.settings")
    import django
    django.setup()
    from django.conf import settings
    settings.DATABASES["default"]["NAME"] = str(copy)

    from core import inhouse_entities, normalize
    from core.ingestion import resolve_insurer, resolve_partner_detail
    from core.models import (IngestionRow, Insurer, InsurerAlias,
                             MembershipEntry, Partner, PartnerAlias, Policy,
                             RateGridCell)

    print("\n[1] key-collision sweep")
    ins_keys = {i.normalized_key: i for i in Insurer.objects.all()}
    par_keys = {p.normalized_key: p for p in Partner.objects.all()}
    n = 0
    for a in InsurerAlias.objects.select_related('insurer'):
        hit = ins_keys.get(a.normalized_key)
        if hit is not None:
            n += 1
            print("   DEAD/SHADOWED insurer alias %r -> %r: key equals "
                  "canonical %r (canonical wins%s)"
                  % (a.raw_name, a.insurer.canonical_name,
                     hit.canonical_name,
                     '' if hit.pk == a.insurer_id else ' - DIFFERENT TARGET'))
    for a in PartnerAlias.objects.select_related('partner'):
        hit = par_keys.get(a.normalized_key)
        if hit is not None:
            n += 1
            print("   DEAD/SHADOWED partner alias %r -> %r: key equals "
                  "canonical %r (canonical wins%s)"
                  % (a.raw_name, a.partner.name, hit.name,
                     '' if hit.pk == a.partner_id else ' - DIFFERENT TARGET'))
    print("   collisions found: %d" % n)

    print("\n[2] the deliberate holds still hold (resolve -> must be None)")
    holds = ['Tirupati', 'Biki Banerjee', 'LKP', 'LEAZ9', 'Dist Vishal Jain',
             'Aswin Jain', 'BIRLA BUILDING', 'Chirag Thakker - Moneybhai',
             'Law Accumen', 'Navjeet Venture', 'Sharmistha Guha',
             'Vishal Arora', 'BHARATSURE', 'INTERIORS  MORE PVT LTD',
             'Ketki Bhagat - Janak Bhagat']
    bad = 0
    for name in holds:
        p, basis = resolve_partner_detail(name)
        if p is not None:
            bad += 1
            print("   RESOLVES (should not): %r -> %r via %s"
                  % (name, p.name, basis))
    print("   %d of %d unresolvable as required" % (len(holds) - bad,
                                                    len(holds)))

    print("\n[3] in-house head-token rule: false-positive sweep")
    matches = []
    for p in Partner.objects.all():
        if inhouse_entities.is_in_house(p.name):
            matches.append('MASTER PARTNER %r' % p.name)
    raws = set(IngestionRow.objects.filter(batch_id__in=(6, 7))
               .values_list('partner_raw', flat=True))
    for raw in sorted(raws):
        if raw and inhouse_entities.is_in_house(raw):
            matches.append('book spelling %r' % raw)
    for m in matches:
        print("   in-house match: %s" % m)
    print("   total matches: %d (anything beyond Tirupati spellings = a "
          "refused real partner)" % len(matches))

    print("\n[4] applied aliases vs Pooja's filled sheet (byte-exact)")
    wb = openpyxl.load_workbook(SHEET, read_only=True, data_only=True)
    pmap = {}   # file spelling -> (fill, is_new)
    ws = wb['Partner names']
    for row in ws.iter_rows(min_row=5, values_only=True):
        if row and row[0]:
            pmap[str(row[0])] = (row[3], row[4])
    cmap = {}
    ws = wb['Company names']
    for row in ws.iter_rows(min_row=5, values_only=True):
        if row and row[0]:
            cmap[str(row[0])] = (row[3], row[4])
    wb.close()
    print("   sheet rows: %d partner, %d company" % (len(pmap), len(cmap)))

    applied_p = {a.raw_name: a.partner.name
                 for a in PartnerAlias.objects.select_related('partner')
                 .filter(pk__gte=13)}
    for raw, target in sorted(applied_p.items()):
        fill = pmap.get(raw)
        if fill is None:
            print("   partner alias %r -> %r: NOT ON THE SHEET (%s)"
                  % (raw, target,
                     'the s78 follow-on (code)-suffix class under '
                     "Tanish's recorded OK" if 'ASSL' in raw else
                     'UNEXPLAINED'))
        elif fill[0] == target:
            print("   partner alias %r -> %r: sheet fill byte-exact"
                  % (raw, target))
        else:
            print("   partner alias %r -> %r: INTERPRETED (sheet fill %r)"
                  % (raw, target, fill[0]))
    unapplied = [r for r in pmap if r not in applied_p]
    print("   sheet partner rows NOT applied: %s" % unapplied)

    mega = IngestionRow.objects.filter(batch_id=7,
                                       partner_raw='Mega Financial Services')
    print("   Mega rows in batch 7: %d, statuses %s, premium sum %s"
          % (mega.count(),
             sorted(set(mega.values_list('status', flat=True))),
             sum((r.net_premium or 0) for r in mega)))

    for raw, (fill, is_new) in sorted(cmap.items()):
        ins = resolve_insurer(raw)
        fill_ins = resolve_insurer(fill) if fill else None
        state = ('both spellings resolve to %r' % ins.canonical_name
                 if ins and fill_ins and ins.pk == fill_ins.pk
                 else 'MISMATCH: file->%s fill->%s'
                 % (ins and ins.canonical_name, fill_ins
                    and fill_ins.canonical_name))
        print("   company %r / fill %r: %s" % (raw, fill, state))

    print("\n[5] resolution census over the book's distinct spellings")
    ins_raws = sorted(set(IngestionRow.objects.filter(batch_id=7)
                          .exclude(insurer_raw='')
                          .values_list('insurer_raw', flat=True)))
    unresolved_i = [r for r in ins_raws if resolve_insurer(r) is None]
    print("   distinct insurer spellings: %d; unresolved now: %d %s"
          % (len(ins_raws), len(unresolved_i), unresolved_i or ''))
    par_raws = sorted(set(IngestionRow.objects.filter(batch_id=7)
                          .exclude(partner_raw='')
                          .values_list('partner_raw', flat=True)))
    by_basis = {'name': [], 'alias': [], '': []}
    for r in par_raws:
        p, basis = resolve_partner_detail(r)
        by_basis[basis].append((r, p.name if p else None))
    print("   distinct partner spellings: %d -> name %d / alias %d / "
          "unresolved %d" % (len(par_raws), len(by_basis['name']),
                             len(by_basis['alias']), len(by_basis[''])))
    for r, t in by_basis['alias']:
        print("     via alias: %r -> %r" % (r, t))
    for r, _ in by_basis['']:
        print("     unresolved: %r" % r)

    print("\n[6] drift check: the 210 policies' spellings re-resolved today")
    stable = moved = 0
    for pol in Policy.objects.filter(ingestion_batch_id__in=(6, 7)):
        srow = IngestionRow.objects.get(policy=pol)
        ins = resolve_insurer(srow.insurer_raw)
        par, _ = resolve_partner_detail(srow.partner_raw)
        if ins is not None and ins.pk == pol.insurer_ref_id \
                and par is not None and par.pk == pol.partner_id:
            stable += 1
        else:
            moved += 1
            print("   MOVED: policy %s %r/%r now -> %s/%s"
                  % (pol.pk, srow.insurer_raw, srow.partner_raw,
                     ins and ins.canonical_name, par and par.name))
    print("   stable: %d; moved: %d" % (stable, moved))

    print("\n[7] the 7 fresh grid-membership pairs (entries 92-98)")
    fresh = MembershipEntry.objects.filter(pk__gte=92).select_related(
        'table')
    for e in fresh:
        member_rows = MembershipEntry.objects.filter(
            table=e.table, member_value=e.member_value).exclude(pk=e.pk)
        cells = RateGridCell.objects.filter(
            grid_version__status='ACTIVE',
            grid_version__product='HEALTH',
            row_key=e.member_value).count() \
            if hasattr(RateGridCell, 'row_key') else 'n/a'
        print("   %r -> %r [table %s]" % (e.source_key, e.member_value,
                                          e.table.name))
        print("      co-listed sources for that member: %s"
              % sorted(member_rows.values_list('source_key', flat=True)))
    canon = {i.canonical_name for i in Insurer.objects.all()}
    for e in fresh:
        print("   source_key is a canonical insurer name: %s (%r)"
              % (e.source_key in canon, e.source_key))


if __name__ == '__main__':
    main()
