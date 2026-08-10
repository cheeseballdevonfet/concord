"""Phase B probe 1: raw-SQL derivations for the money-path audit (route 1).

Audit phase B of docs/SPRINT_SYSTEM_AUDIT_PLAN.md. READ-ONLY: the database
is opened with sqlite URI mode=ro; this script cannot write.

This is the FIRST of the two independent derivation routes rule 1.3
requires; the second is phaseB_money_orm.py (Django ORM over a
byte-identical copy). Sections are keyed to the plan's B-areas.

Usage:  .venv\\Scripts\\python docs/audit-2026-08/probes/phaseB_money_sql.py
"""
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
DB = ROOT / "backend" / "db.sqlite3"


def main():
    con = sqlite3.connect(f"file:{DB.as_posix()}?mode=ro", uri=True)
    cur = con.cursor()

    def one(sql, *args):
        return cur.execute(sql, args).fetchone()

    def all_(sql, *args):
        return cur.execute(sql, args).fetchall()

    print("== phase B raw-SQL derivations (db opened mode=ro) ==")

    # --- B4: zero cells across ACTIVE versions -----------------------------
    print("\n[B4-1] ACTIVE versions and their zero cells")
    active = all_(
        "SELECT id, product, partner_slab_id FROM core_rategridversion "
        "WHERE status='ACTIVE' ORDER BY id")
    print("    ACTIVE versions:", active)
    ids = tuple(r[0] for r in active)
    ph = ",".join("?" * len(ids))
    print("    ACTIVE non-archived cells:",
          one(f"SELECT COUNT(*) FROM core_rategridcell WHERE version_id IN ({ph}) "
              "AND is_archived=0", *ids)[0])
    print("    ACTIVE zero cells:",
          one(f"SELECT COUNT(*) FROM core_rategridcell WHERE version_id IN ({ph}) "
              "AND is_archived=0 AND rate=0", *ids)[0])
    print("    ACTIVE zero cells keyed PORTABILITY:",
          one(f"SELECT COUNT(*) FROM core_rategridcell WHERE version_id IN ({ph}) "
              "AND is_archived=0 AND rate=0 AND key_signature LIKE '%PORTABILITY%'",
              *ids)[0])
    print("    ACTIVE zero cells NOT keyed PORTABILITY, by version:")
    for row in all_(
            f"SELECT version_id, key_signature, rate FROM core_rategridcell "
            f"WHERE version_id IN ({ph}) AND is_archived=0 AND rate=0 "
            "AND key_signature NOT LIKE '%PORTABILITY%' ORDER BY version_id, key_signature",
            *ids):
        print("      ", row)
    print("    ACTIVE non-PORTABILITY zero count:",
          one(f"SELECT COUNT(*) FROM core_rategridcell WHERE version_id IN ({ph}) "
              "AND is_archived=0 AND rate=0 AND key_signature NOT LIKE '%PORTABILITY%'",
              *ids)[0])
    print("    OD-basis cells by version status:")
    for row in all_(
            "SELECT v.status, c.basis, COUNT(*) FROM core_rategridcell c "
            "JOIN core_rategridversion v ON v.id=c.version_id "
            "WHERE c.is_archived=0 GROUP BY v.status, c.basis ORDER BY v.status, c.basis"):
        print("      ", row)

    # --- B2: rule machinery + membership shapes ----------------------------
    print("\n[B2-1] RateRule rows (any status):",
          one("SELECT COUNT(*) FROM core_raterule")[0])
    print("[B2-2] membership entries per table:")
    for row in all_(
            "SELECT t.product, t.name, t.effective_month, COUNT(e.id) "
            "FROM core_membershiptable t LEFT JOIN core_membershipentry e "
            "ON e.table_id=t.id GROUP BY t.id ORDER BY t.product, t.name"):
        print("      ", row)
    print("[B2-3] band intervals per scheme:")
    for row in all_(
            "SELECT s.product, s.dimension_name, i.label, i.lower, "
            "i.lower_inclusive, i.upper, i.upper_inclusive "
            "FROM core_bandscheme s JOIN core_bandinterval i ON i.scheme_id=s.id "
            "ORDER BY s.product, s.dimension_name, i.label"):
        print("      ", row)

    # --- B3/B8: the real consolidated policies' money inputs ---------------
    print("\n[B3-1] the 19 non-motor consolidated policies (money inputs)")
    for row in all_(
            "SELECT p.id, p.policy_no, p.product, p.plan_type, p.insurer, "
            "p.net_premium, p.sum_insured, p.ppt, p.issue_date, "
            "pa.name, pa.gst_registered, pa.tds_basis "
            "FROM core_policy p JOIN core_partner pa ON pa.id=p.partner_id "
            "WHERE p.product <> 'MOTOR' AND p.ingestion_batch_id=6 "
            "ORDER BY p.product, p.policy_no"):
        print("      ", row)
    print("    consolidated by product:")
    for row in all_(
            "SELECT product, COUNT(*) FROM core_policy WHERE ingestion_batch_id=6 "
            "GROUP BY product ORDER BY product"):
        print("      ", row)

    # --- B8: health renewal/fresh composition per partner (real book) ------
    print("\n[B8-1] HEALTH consolidated policies by partner x plan_type")
    for row in all_(
            "SELECT pa.name, p.plan_type, COUNT(*) "
            "FROM core_policy p JOIN core_partner pa ON pa.id=p.partner_id "
            "WHERE p.product='HEALTH' AND p.ingestion_batch_id=6 "
            "GROUP BY pa.name, p.plan_type ORDER BY pa.name"):
        print("      ", row)
    print("[B8-2] CommissionHold rows by status:",
          all_("SELECT status, COUNT(*) FROM core_commissionhold GROUP BY status"))
    print("[B8-3] partners with renewal_hold_flag set:",
          one("SELECT COUNT(*) FROM core_partner WHERE renewal_hold_flag=1")[0])
    print("[B8-4] RENEWAL_HOLD_PCT config rows:",
          all_("SELECT value, effective_month, is_archived FROM core_calcconfig "
               "WHERE key='RENEWAL_HOLD_PCT'"))

    # --- B7: config + partner snapshot shapes -------------------------------
    print("\n[B7-1] CalcConfig rows (all):")
    for row in all_(
            "SELECT key, qualifier, value, effective_month, is_archived "
            "FROM core_calcconfig ORDER BY key, qualifier, effective_month"):
        print("      ", row)
    print("[B7-2] partner tds_basis / gst_registered distribution:")
    for row in all_(
            "SELECT tds_basis, gst_registered, COUNT(*) FROM core_partner "
            "GROUP BY tds_basis, gst_registered ORDER BY tds_basis"):
        print("      ", row)
    print("[B7-3] CommissionRecord tds_pct snapshots (all records):")
    for row in all_(
            "SELECT cr.id, p.policy_no, cr.status, cr.tds_pct, cr.rate_used, "
            "cr.net_payable FROM core_commissionrecord cr "
            "JOIN core_policy p ON p.id=cr.policy_id ORDER BY cr.id"):
        print("      ", row)

    # --- B9: motor readiness -------------------------------------------------
    print("\n[B9-1] MotorBasisRule rows:")
    for row in all_(
            "SELECT vehicle_type, policy_type, basis, effective_month, is_archived "
            "FROM core_motorbasisrule ORDER BY vehicle_type, policy_type"):
        print("      ", row)
    print("[B9-2] DRAFT motor cells by basis:")
    for row in all_(
            "SELECT c.version_id, c.basis, COUNT(*) FROM core_rategridcell c "
            "JOIN core_rategridversion v ON v.id=c.version_id "
            "WHERE v.product='MOTOR' AND c.is_archived=0 "
            "GROUP BY c.version_id, c.basis ORDER BY c.version_id"):
        print("      ", row)
    print("[B9-3] real motor consolidated policies:",
          one("SELECT COUNT(*) FROM core_policy WHERE product='MOTOR' "
              "AND ingestion_batch_id=6")[0])

    # --- B1/B5: slab assignment timeline (feeds the authority audit) --------
    print("\n[B5-1] slab assignments by effective_month:")
    for row in all_(
            "SELECT effective_month, COUNT(*) FROM core_partnerslabassignment "
            "WHERE is_archived=0 GROUP BY effective_month ORDER BY effective_month"):
        print("      ", row)
    print("[B5-2] partners with NO assignment rows but a legacy FK slab:",
          one("SELECT COUNT(*) FROM core_partner pa WHERE pa.partner_slab_id "
              "IS NOT NULL AND NOT EXISTS (SELECT 1 FROM "
              "core_partnerslabassignment a WHERE a.partner_id=pa.id "
              "AND a.is_archived=0)")[0])
    print("[B5-3] partners with NEITHER assignment rows NOR legacy FK:",
          one("SELECT COUNT(*) FROM core_partner pa WHERE pa.partner_slab_id "
              "IS NULL AND NOT EXISTS (SELECT 1 FROM "
              "core_partnerslabassignment a WHERE a.partner_id=pa.id "
              "AND a.is_archived=0)")[0])

    con.close()


if __name__ == "__main__":
    main()
