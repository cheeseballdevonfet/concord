"""Phase H probe H3: the critical path to a payout file - what has EVER
run on real data, proven from the real DB, read-only.

Audit phase H of docs/SPRINT_SYSTEM_AUDIT_PLAN.md. H3 demands: every step
from file arrival to a signed payout advice, with owner, and - for each -
whether it has EVER been executed on real data, citing evidence for each
"never".

This probe is PURE READ-ONLY sqlite over file:...?mode=ro - no Django, no
copy, no write path at all. The md5 is printed before and after anyway.

The one summary number that makes the whole downstream chain undeniable:
the June cycle's policies carry ZERO CommissionRecords on the real DB, so
no approval, no payout batch, no document and no send can have happened for
the real book THROUGH THE APP - each is also shown directly.

Hosted-instance cells are NOT observed here (connecting needs Tanish's go,
plan F1 note); the findings cite the phase-F records for those.

Usage:
  .venv\\Scripts\\python docs/audit-2026-08/probes/phaseH_h3_evidence.py
"""
import hashlib
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
REAL_DB = ROOT / "backend" / "db.sqlite3"
REAL_CYCLE = "2026-06-01"


def md5(path):
    h = hashlib.md5()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def asc(s):
    return str(s).encode("ascii", "backslashreplace").decode()


def main():
    before = md5(REAL_DB)
    print("real db md5 (before): %s" % before)
    con = sqlite3.connect(r"file:%s?mode=ro" % REAL_DB.as_posix(), uri=True)
    cur = con.cursor()

    def one(sql, params=()):
        return cur.execute(sql, params).fetchone()[0]

    print("\n" + "=" * 72)
    print("H3-A  FULL AUDIT-ACTION CENSUS (the real DB's entire AuditLog)")
    print("=" * 72)
    for act, n, lo, hi in cur.execute(
            "select action, count(*), min(timestamp), max(timestamp) "
            "from core_auditlog group by 1 order by 1"):
        print("  %-32s x%-5d %s .. %s" % (act, n, lo[:10], hi[:10]))
    print("  TOTAL rows: %d" % one("select count(*) from core_auditlog"))

    print("\n" + "=" * 72)
    print("H3-B  THE KEYSTONE: records for the real book")
    print("=" * 72)
    n = one("select count(*) from core_commissionrecord r join core_policy "
            "p on p.id = r.policy_id join core_ingestionbatch b on "
            "b.id = p.ingestion_batch_id where b.cycle_month = ?",
            (REAL_CYCLE,))
    print("  CommissionRecords on June-cycle (real-book) policies: %d" % n)
    print("  calc_run_executed audit rows: %d"
          % one("select count(*) from core_auditlog where action = "
                "'calc_run_executed'"))

    print("\n" + "=" * 72)
    print("H3-C  STEP-BY-STEP EVIDENCE")
    print("=" * 72)

    print("\n  [1] closure upload + consolidate (REAL file):")
    for r in cur.execute(
            "select id, cycle_month, status, original_filename from "
            "core_ingestionbatch where id in (6, 7)"):
        print("    batch %s" % (tuple(asc(x) for x in r),))
    for r in cur.execute(
            "select action, entity_id, timestamp from core_auditlog where "
            "action in ('ingestion_batch_staged', "
            "'ingestion_batch_consolidated', 'ingestion_batch_revalidated') "
            "order by timestamp"):
        print("    audit %s" % (tuple(asc(x) for x in r),))

    print("\n  [2] master onboarding (REAL names; the s63/s78 acts):")
    for act in ("vendor_partner_created", "partner_created",
                "partner_alias_added", "insurer_created",
                "insurer_alias_added"):
        row = cur.execute(
            "select count(*), min(timestamp), max(timestamp) from "
            "core_auditlog where action = ?", (act,)).fetchone()
        print("    %-24s x%-3d %s .. %s"
              % (act, row[0], (row[1] or "-")[:10], (row[2] or "-")[:10]))

    print("\n  [3] grid load + bless (the s62 act):")
    for r in cur.execute(
            "select status, count(*) from core_rategridversion group by 1"):
        print("    versions %s" % (r,))
    print("    cells loaded (audit): %d, activations: %d"
          % (one("select count(*) from core_auditlog where action = "
                 "'RATE_GRID_CELL_LOADED'"),
             one("select count(*) from core_auditlog where action = "
                 "'RATE_GRID_VERSION_ACTIVATED'")))

    print("\n  [4] slab assignment (the s63 act):")
    print("    PartnerSlabAssignment rows: %d (effective months: %s)"
          % (one("select count(*) from core_partnerslabassignment"),
             [tuple(r) for r in cur.execute(
                 "select effective_month, count(*) from "
                 "core_partnerslabassignment group by 1")]))

    print("\n  [5] calc config (GST/TDS/... rows the engine resolves):")
    for r in cur.execute(
            "select key, qualifier, value, effective_month, is_archived "
            "from core_calcconfig order by key, qualifier, "
            "effective_month"):
        print("    %s" % (tuple(asc(x) for x in r),))
    print("    RENEWAL_HOLD_PCT rows: %d"
          % one("select count(*) from core_calcconfig where key = "
                "'RENEWAL_HOLD_PCT'"))

    print("\n  [6] source template (the s71 hosted-readability act):")
    try:
        for r in cur.execute("select id, name from core_sourcetemplate"):
            nkeys = one("select count(*) from core_sourcetemplatekey where "
                        "template_id = ?", (r[0],))
            print("    template %s keys=%d" % (tuple(asc(x) for x in r),
                                               nkeys))
    except sqlite3.OperationalError as e:
        print("    (schema differs: %s - enumerating tables)" % e)
        for r in cur.execute("select name from sqlite_master where "
                             "type='table' and name like '%template%'"):
            print("      table: %s" % r)
    for r in cur.execute(
            "select id, source_template_id from core_ingestionbatch "
            "where id in (6, 7)"):
        print("    batch %d source_template_id=%s" % r)

    print("\n  [7] CALC RUN on real data: see H3-B (0 records, 0 audit "
          "rows). NEVER RUN locally.")

    print("\n  [8] approvals (whose records has the chain ever touched):")
    for r in cur.execute(
            "select count(*), min(a.timestamp), max(a.timestamp) from "
            "core_approval a"):
        print("    Approval rows: %d (%s .. %s)"
              % (r[0], (r[1] or "-")[:10], (r[2] or "-")[:10]))
    batches = [tuple(r) for r in cur.execute(
        "select distinct p.ingestion_batch_id, b.original_filename from "
        "core_approval a join core_policy p on p.id = a.policy_id "
        "join core_ingestionbatch b on b.id = p.ingestion_batch_id")]
    print("    distinct batches those records ride: %s"
          % [(i, asc(f)) for i, f in batches])

    print("\n  [9] reconciliation (has a real insurer MIS ever been "
          "reconciled here):")
    try:
        for r in cur.execute(
                "select id, cycle_month, status, original_filename, "
                "created_at from core_reconciliationrun order by id"):
            print("    run %s" % (tuple(asc(x) for x in r),))
    except sqlite3.OperationalError:
        cols = [r[1] for r in cur.execute(
            "pragma table_info(core_reconciliationrun)")]
        print("    (columns: %s)" % cols)
        for r in cur.execute("select * from core_reconciliationrun "
                             "order by id"):
            print("    run %s" % (tuple(asc(x)[:60] for x in r),))
    print("    InsurerMisRow count: %d"
          % one("select count(*) from core_insurermisrow"))

    print("\n  [10] payout batches + documents (what exists, whose):")
    for r in cur.execute(
            "select pb.id, pb.status, pt.name from core_payoutbatch pb "
            "join core_partner pt on pt.id = pb.partner_id order by pb.id"):
        print("    batch %s" % (tuple(asc(x) for x in r),))
    print("    Document rows (E2 frozen copies): %d"
          % one("select count(*) from core_document"))
    print("    payout batches joined to any June-cycle record: %d"
          % one("select count(distinct r.payout_batch_id) from "
                "core_commissionrecord r join core_policy p on "
                "p.id = r.policy_id join core_ingestionbatch b on "
                "b.id = p.ingestion_batch_id where b.cycle_month = ? and "
                "r.payout_batch_id is not null", (REAL_CYCLE,)))

    print("\n  [11] payment ledger (facts recorded after approval):")
    print("    PaymentLedgerEntry rows: %d"
          % one("select count(*) from core_paymentledgerentry"))

    print("\n  [12] sends (seam (b) - is there ANY dispatch state):")
    for r in cur.execute(
            "select status, count(*) from core_notification group by 1"):
        print("    notification %s" % (r,))
    print("    (no send/dispatch table exists beyond Notification "
          "status vocabulary; SENT/FAILED are declared, unreached)")

    print("\n  [13] local accounts (who could even act locally):")
    for r in cur.execute(
            "select username, role, is_active from core_user "
            "order by username"):
        print("    %s" % (tuple(asc(x) for x in r),))

    after = md5(REAL_DB)
    print("\nreal db md5 (after):  %s" % after)
    print("REAL DB UNTOUCHED: %s" % ("YES" if after == before else
                                     "*** NO - STOP ***"))


if __name__ == "__main__":
    main()
