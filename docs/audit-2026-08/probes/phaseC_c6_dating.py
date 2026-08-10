"""Phase C probe C6: effective dating across the three dated things.

Builds ONE timeline (grid versions, membership tables, slab assignments,
calc config, motor basis, recon/document config), then quantifies
resolvability by RUNNING the production resolver (no as_of forcing) over
every June-cycle policy, plus one DECLARED as_of=2026-07-15 simulation per
product to show what the same policies do at July dating.

READ-ONLY: ORM on a byte-identical scratch copy; the resolver computes no
money and writes nothing.

Usage:  .venv\\Scripts\\python docs/audit-2026-08/probes/phaseC_c6_dating.py [scratch_dir]
"""
import hashlib
import os
import shutil
import sys
from collections import Counter
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
REAL_DB = ROOT / "backend" / "db.sqlite3"


def md5(path):
    h = hashlib.md5()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    scratch = Path(sys.argv[1]) if len(sys.argv) > 1 else \
        Path(os.environ.get("TEMP", ".")) / "phaseC_c6"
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

    from core.models import (CalcConfig, DocumentConfig, MembershipTable,
                             MotorBasisRule, PartnerSlabAssignment, Policy,
                             RateGridVersion, ReconConfig)
    from core.rate_resolver import resolve_rate

    print("\n[1] the timeline")
    print("   -- RateGridVersion (product/status/effective_from) --")
    for v in RateGridVersion.objects.order_by('effective_month', 'product',
                                              'id'):
        print("   v%-3s %-7s %-9s slab=%s eff=%s src=%s"
              % (v.pk, v.product, v.status, v.partner_slab_id,
                 v.effective_month, (v.source_ref or '')[:52]))
    print("   earliest effective_month of ANY status: %s"
          % RateGridVersion.objects.order_by('effective_month')
          .values_list('effective_month', flat=True).first())
    print("   -- MembershipTable --")
    for t in MembershipTable.objects.order_by('pk'):
        print("   t%s %-24s eff=%s archived=%s"
              % (t.pk, t.name, t.effective_month, t.is_archived))
    print("   -- PartnerSlabAssignment effective_month distribution --")
    dist = Counter(PartnerSlabAssignment.objects.values_list(
        'effective_month', flat=True))
    for m, n in sorted(dist.items()):
        print("   %s x %d" % (m, n))
    outliers = PartnerSlabAssignment.objects.exclude(
        effective_month=date(2026, 7, 1)).select_related('partner', 'slab')
    for a in outliers:
        print("   outlier: %s -> %s eff=%s"
              % (a.partner.name, a.slab, a.effective_month))
    from core.models import Partner
    no_slab = Partner.objects.exclude(
        pk__in=PartnerSlabAssignment.objects.values_list('partner_id',
                                                         flat=True))
    print("   partners with NO assignment row: %d %s"
          % (no_slab.count(), sorted(no_slab.values_list('name',
                                                         flat=True))))
    print("   -- CalcConfig --")
    for c in CalcConfig.objects.order_by('key', 'effective_month'):
        print("   %s[%s]=%s eff=%s archived=%s"
              % (c.key, c.qualifier, c.value, c.effective_month,
                 c.is_archived))
    print("   MotorBasisRule rows: %d" % MotorBasisRule.objects.count())
    print("   ReconConfig rows: %d" % ReconConfig.objects.count())
    for d in DocumentConfig.objects.order_by('key', 'effective_month'):
        print("   DocumentConfig %s=%r eff=%s" % (d.key, d.value,
                                                  d.effective_month))

    print("\n[2] PRODUCTION-PATH resolution of every June-cycle policy "
          "(no as_of)")
    pols = list(Policy.objects.filter(
        ingestion_batch__cycle_month=date(2026, 6, 1)))
    print("   policies in the June cycle: %d" % len(pols))
    tally = Counter()
    date_tally = Counter()
    for p in pols:
        r = resolve_rate(p)
        cat = getattr(r, 'hold_category', '') or 'RESOLVED'
        tally[cat] += 1
        ym = ('%s' % (p.issue_date.strftime('%Y-%m')
                      if p.issue_date else 'NO-DATE'))
        date_tally[(ym, cat)] += 1
    for cat, n in tally.most_common():
        print("   %-22s %d" % (cat, n))
    print("   by issue month x category:")
    for (ym, cat), n in sorted(date_tally.items()):
        print("     %s %-22s %d" % (ym, cat, n))

    print("\n[3] SIMULATION (declared, rule 1.2): the SAME policies "
          "resolved with as_of=2026-07-15 - NOT the production path "
          "(production uses issue_date); shows the July-dating outcome "
          "only.")
    sim = Counter()
    health_resolved_by_insurer = Counter()
    for p in pols:
        r = resolve_rate(p, as_of=date(2026, 7, 15))
        cat = getattr(r, 'hold_category', '') or 'RESOLVED'
        sim[(p.product, cat)] += 1
        if p.product == 'HEALTH' and cat == 'RESOLVED':
            health_resolved_by_insurer[p.insurer] += 1
    for (prod, cat), n in sorted(sim.items()):
        print("   %-7s %-22s %d" % (prod, cat, n))
    from core.models import MembershipEntry
    s78_keys = set(MembershipEntry.objects.filter(pk__gte=92)
                   .values_list('source_key', flat=True))
    s78_n = sum(n for ins, n in health_resolved_by_insurer.items()
                if ins in s78_keys)
    print("   resolved HEALTH by insurer (s78-alias insurers marked *):")
    for ins, n in sorted(health_resolved_by_insurer.items()):
        print("     %s%-52s %d" % ('*' if ins in s78_keys else ' ', ins, n))
    print("   riding the s78-added aliases: %d of %d"
          % (s78_n, sum(health_resolved_by_insurer.values())))

    print("\n[4] the pre-June-dated policies inside the June cycle")
    old = [p for p in pols if p.issue_date and p.issue_date < date(2026, 6, 1)]
    print("   policies dated before 2026-06-01: %d (months: %s)"
          % (len(old), sorted({p.issue_date.strftime('%Y-%m')
                               for p in old})))


if __name__ == '__main__':
    main()
