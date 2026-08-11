"""Phase H probe H1: the production-path run, RUN (not simulated).

Audit phase H of docs/SPRINT_SYSTEM_AUDIT_PLAN.md. H1 demands: run the real
book end to end AS PRODUCTION WOULD - `run_calc_cycle` with NO as_of
forcing, NO fixtures, NO monkeypatching - and report exactly how many
policies price, how many hold, and the reason distribution. Whatever the
number is, that is the number.

The real book is the June closure (client_data/'concord testing data
june.xlsx'), ingested twice as batches 6 and 7, BOTH cycle_month
2026-06-01, both CONSOLIDATED. The production command for that cycle is:

    manage.py run_calc_cycle --cycle 2026-06-01            (dry-run)
    manage.py run_calc_cycle --cycle 2026-06-01 --apply    (the real act)

The --apply is a GATED act on the real DB (docs/SPRINT_RUN_SITE_PLAN.md
section 4) and this sprint is READ-ONLY, so the apply here runs on a
throwaway BYTE-COPY of db.sqlite3; the real db md5 is printed before and
after to prove it untouched. The COMMAND SURFACE is the production one
(call_command -> the same handle() an operator's shell reaches); the only
non-production element is WHICH FILE the sqlite connection opens.

Second derivations (plan rule 1.3): every count/rupee printed from the
RunSummary/command output is re-derived by raw SQL over the copy.

Usage:
  .venv\\Scripts\\python docs/audit-2026-08/probes/phaseH_h1_run.py [scratch_dir]
"""
import hashlib
import io
import os
import re
import shutil
import sqlite3
import sys
from collections import Counter
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
REAL_DB = ROOT / "backend" / "db.sqlite3"
REAL_CYCLE = "2026-06-01"
SYNTH_CYCLE = "2026-07-01"


def md5(path):
    h = hashlib.md5()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def asc(s):
    """cp1252-safe print form for data-carried strings."""
    return str(s).encode("ascii", "backslashreplace").decode()


def reason_family(reason):
    """Collapse a hold_reason to its mechanism family for the distribution.
    The FULL distinct strings are printed too - this is a rollup, not a
    replacement."""
    r = reason or ""
    if not r:
        return "(empty reason)"
    if "Motor" in r or "motor" in r:
        return "motor platform gate"
    if "transaction/plan type" in r.lower() or "Unrecognised transaction" in r:
        return "unrecognised transaction/plan type"
    if "no ACTIVE" in r or "grid version" in r.lower() or "VERSION" in r:
        return "no grid version in force (dating)"
    if "slab" in r.lower():
        return "no partner slab in force (dating)"
    if "membership" in r.lower() or "not a member" in r.lower():
        return "grid membership (name/token)"
    if "issue date" in r.lower() or "date" in r.lower():
        return "date missing/out of range"
    return "other"


def main():
    scratch = Path(sys.argv[1]) if len(sys.argv) > 1 else \
        Path(os.environ.get("TEMP", ".")) / "phaseH_h1"
    scratch.mkdir(parents=True, exist_ok=True)
    copy = scratch / "db_copy.sqlite3"
    shutil.copyfile(REAL_DB, copy)
    before = md5(REAL_DB)
    print("real db md5 (before): %s" % before)
    print("byte-copy at: %s" % copy)

    sys.path.insert(0, str(ROOT / "backend"))
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "concord.settings")
    import django
    django.setup()
    from django.conf import settings
    settings.DATABASES["default"]["NAME"] = str(copy)

    from django.core.management import call_command

    print("\n" + "=" * 72)
    print("H1-A  DRY-RUN, THE PRODUCTION COMMAND, REAL CYCLE %s" % REAL_CYCLE)
    print("      (engine called ZERO times; classification only)")
    print("=" * 72)
    out = io.StringIO()
    call_command("run_calc_cycle", cycle=REAL_CYCLE, stdout=out)
    print(out.getvalue())

    print("=" * 72)
    print("H1-B  APPLY on the BYTE-COPY (the same command, --apply)")
    print("      NO as_of forcing, NO fixture, actor=finance (FINANCE role)")
    print("=" * 72)
    out = io.StringIO()
    call_command(
        "run_calc_cycle", cycle=REAL_CYCLE, apply=True, actor="finance",
        note="audit phase H observed run - THROWAWAY BYTE-COPY, never the "
             "real DB", stdout=out)
    print(out.getvalue())

    print("=" * 72)
    print("H1-C  SECOND DERIVATION: raw SQL over the copy after the apply")
    print("=" * 72)
    con = sqlite3.connect(r"file:%s?mode=ro" % copy.as_posix(), uri=True)
    cur = con.cursor()
    q = """select p.product, r.status, count(*)
           from core_commissionrecord r
           join core_policy p on p.id = r.policy_id
           join core_ingestionbatch b on b.id = p.ingestion_batch_id
           where b.cycle_month = ?
           group by 1, 2 order by 1, 2"""
    print("per-product x status (June-cycle records only):")
    total = Counter()
    for prod, status, n in cur.execute(q, (REAL_CYCLE,)):
        print("  %-8s %-12s %4d" % (prod, status, n))
        total[status] += n
    print("totals: %s" % dict(sorted(total.items())))

    print("\nCALCULATED-row money sums (should mirror H1-B; Decimal over "
          "text):")
    q = """select p.product,
                  count(*), coalesce(sum(r.gross_referral), 0),
                  coalesce(sum(r.net_payable), 0)
           from core_commissionrecord r
           join core_policy p on p.id = r.policy_id
           join core_ingestionbatch b on b.id = p.ingestion_batch_id
           where b.cycle_month = ? and r.status = 'CALCULATED'
           group by 1 order by 1"""
    rows = list(cur.execute(q, (REAL_CYCLE,)))
    if not rows:
        print("  (no CALCULATED rows)")
    for prod, n, g, npay in rows:
        print("  %-8s n=%d gross=%s net_payable=%s" % (prod, n, g, npay))

    print("\nhold_reason DISTRIBUTION (family rollup):")
    fam = Counter()
    distinct = Counter()
    q = """select r.hold_reason
           from core_commissionrecord r
           join core_policy p on p.id = r.policy_id
           join core_ingestionbatch b on b.id = p.ingestion_batch_id
           where b.cycle_month = ? and r.status = 'HOLD'"""
    for (reason,) in cur.execute(q, (REAL_CYCLE,)):
        fam[reason_family(reason)] += 1
        distinct[reason or "(empty)"] += 1
    for name, n in fam.most_common():
        print("  %4d  %s" % (n, name))
    print("\nhold_reason DISTINCT strings (verbatim, truncated to 150 "
          "chars):")
    for reason, n in distinct.most_common():
        print("  %4d  %s" % (n, asc(reason)[:150]))

    print("\nthe AUD-C3-001 double-consolidated pairs after the run "
          "(policy_no with >1 June-cycle record):")
    q = """select p.policy_no, count(*),
                  group_concat(r.status), group_concat(p.ingestion_batch_id)
           from core_commissionrecord r
           join core_policy p on p.id = r.policy_id
           join core_ingestionbatch b on b.id = p.ingestion_batch_id
           where b.cycle_month = ?
           group by p.policy_no having count(*) > 1 order by p.policy_no"""
    pairs = list(cur.execute(q, (REAL_CYCLE,)))
    print("  %d policy_no values carry MORE THAN ONE record" % len(pairs))
    for pno, n, statuses, batches in pairs:
        print("    %-22s x%d  statuses=%s batches=%s"
              % (asc(pno), n, statuses, batches))

    print("\ncalc_run audit row written by the apply (ON THE COPY ONLY):")
    q = """select action, entity_type, entity_id from core_auditlog
           where action = 'calc_run_executed' order by id desc limit 3"""
    for r in cur.execute(q):
        print("  %s" % (r,))
    con.close()

    print("\n" + "=" * 72)
    print("H1-D  CONTRAST: dry-run of the SYNTHETIC cycle %s" % SYNTH_CYCLE)
    print("      (the only cycle that has records today - all fixture-born)")
    print("=" * 72)
    out = io.StringIO()
    call_command("run_calc_cycle", cycle=SYNTH_CYCLE, stdout=out)
    print(out.getvalue())

    after = md5(REAL_DB)
    print("real db md5 (after):  %s" % after)
    print("REAL DB UNTOUCHED: %s" % ("YES" if after == before else
                                     "*** NO - STOP ***"))


if __name__ == "__main__":
    main()
