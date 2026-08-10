"""Phase G probe 1/2: raw-SQL derivation of the ledger's DB-backed claims.

Audit phase G (G1) of docs/SPRINT_SYSTEM_AUDIT_PLAN.md. READ-ONLY: the
database is opened with sqlite URI mode=ro; this script cannot write.

This is the FIRST of the two independent derivations the plan's rule 1.3
requires for money figures. The second route is phaseG_db_claims_orm.py
(Django ORM over a byte-identical copy of the DB).

Every section prints CLAIM (the ledger's words, compressed) then DERIVED
(what this route computes). Divergence is the finding, not an error.

Usage:  python docs/audit-2026-08/probes/phaseG_db_claims_sql.py
"""
import json
import sqlite3
import sys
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

    print("== G1 raw-SQL claim derivations (db opened mode=ro) ==")

    # --- s72 / top-up 7: batch 6 staging split + held premium ---
    print("\n[1] CLAIM (s72, t7): batch 6 = 277 HELD / 9 ERROR / 96 CONSOLIDATED / 1 DUPLICATE, held premium Rs 68,04,785.49")
    print("    staged rows total:", one("SELECT COUNT(*) FROM core_ingestionrow WHERE batch_id=6")[0])
    for st, n in all_("SELECT status, COUNT(*) FROM core_ingestionrow WHERE batch_id=6 GROUP BY status ORDER BY status"):
        print(f"    {st}: {n}")
    print("    held premium sum:", one("SELECT ROUND(SUM(net_premium),2) FROM core_ingestionrow WHERE batch_id=6 AND status='HELD'")[0])

    # --- s72 correction of top-up 8: the Tirupati partition ---
    print("\n[2] CLAIM (s72): partner_raw='Tirupati' held rows = 140 / Rs 44,83,827.75; remainder 137 / Rs 23,20,957.74")
    print("    exact 'Tirupati':", one("SELECT COUNT(*), ROUND(SUM(net_premium),2) FROM core_ingestionrow WHERE batch_id=6 AND status='HELD' AND partner_raw='Tirupati'"))
    print("    case-insensitive tirupati:", one("SELECT COUNT(*), ROUND(SUM(net_premium),2) FROM core_ingestionrow WHERE batch_id=6 AND status='HELD' AND LOWER(partner_raw)=LOWER('Tirupati')"))
    print("    any partner_raw containing 'irupati':", one("SELECT COUNT(*), ROUND(SUM(net_premium),2) FROM core_ingestionrow WHERE batch_id=6 AND status='HELD' AND partner_raw LIKE '%irupati%'"))
    print("    remainder (partner_raw NOT LIKE '%irupati%'):", one("SELECT COUNT(*), ROUND(SUM(net_premium),2) FROM core_ingestionrow WHERE batch_id=6 AND status='HELD' AND partner_raw NOT LIKE '%irupati%'"))
    print("    held rows whose REASON text names Tirupati (the s69 number s72 says was mixed in):",
          one("SELECT COUNT(*), ROUND(SUM(net_premium),2) FROM core_ingestionrow WHERE batch_id=6 AND status='HELD' AND reason LIKE '%irupati%'"))

    # --- top-up 7: the '51% of all held money' label ---
    print("\n[3] CLAIM (t7): Tirupati 140 rows = Rs 44,83,827.75 = '51% of all held money'")
    r = one("SELECT COUNT(*), SUM(net_premium) FROM core_ingestionrow WHERE batch_id=6 AND status='HELD' AND partner_raw='Tirupati'")
    tot = one("SELECT COUNT(*), SUM(net_premium) FROM core_ingestionrow WHERE batch_id=6 AND status='HELD'")
    print(f"    row share  : {r[0]}/{tot[0]} = {100.0*r[0]/tot[0]:.1f}%")
    print(f"    money share: {r[1]:.2f}/{tot[1]:.2f} = {100.0*r[1]/tot[1]:.1f}%")

    # --- top-up 7: product mix + SME/LIFE money ---
    print("\n[4] CLAIM (t7): mix MOTOR 151 / HEALTH 145 / SME 54 / TRAVEL 30 / LIFE 2; SME Rs 25,91,512.35; LIFE Rs 2,31,014")
    for p, n, s in all_("SELECT product, COUNT(*), ROUND(SUM(net_premium),2) FROM core_ingestionrow WHERE batch_id=6 GROUP BY product ORDER BY 2 DESC"):
        print(f"    {p or '(blank)'}: {n} rows, premium {s}")

    # --- top-up 8: SME transaction split + Rollover/Top Up/Fresh Multi Year ---
    print("\n[5] CLAIM (t8): SME plan_type Fresh 39 / Renewal 9 / Rollover 6; Rollover 6 rows Rs 5,56,772.49 all SME;")
    print("    'Top Up' 2 HEALTH rows Rs 9,930; 'Fresh Multi Year' 1 row Rs 66,542")
    for pt, n in all_("SELECT plan_type, COUNT(*) FROM core_ingestionrow WHERE batch_id=6 AND product='SME' GROUP BY plan_type ORDER BY 2 DESC"):
        print(f"    SME plan_type {pt!r}: {n}")
    print("    Rollover rows (any product):", all_("SELECT product, COUNT(*), ROUND(SUM(net_premium),2) FROM core_ingestionrow WHERE batch_id=6 AND plan_type LIKE '%ollover%' GROUP BY product"))
    print("    Rollover SME segment values:", all_("SELECT DISTINCT segment FROM core_ingestionrow WHERE batch_id=6 AND product='SME' AND plan_type LIKE '%ollover%'"))
    print("    Top Up rows:", all_("SELECT product, plan_type, COUNT(*), ROUND(SUM(net_premium),2) FROM core_ingestionrow WHERE batch_id=6 AND LOWER(plan_type) LIKE '%top%up%' GROUP BY product, plan_type"))
    print("    Fresh Multi Year rows:", all_("SELECT product, COUNT(*), ROUND(SUM(net_premium),2) FROM core_ingestionrow WHERE batch_id=6 AND LOWER(plan_type) LIKE '%multi%year%' GROUP BY product"))

    # --- top-up 8: Shriram = largest single blocked row ---
    print("\n[6] CLAIM (t8): Shriram on SME 1 row Rs 4,22,281.36 - the largest single blocked row in the book")
    print("    Shriram held rows:", all_("SELECT product, COUNT(*), ROUND(SUM(net_premium),2) FROM core_ingestionrow WHERE batch_id=6 AND status='HELD' AND insurer_raw LIKE '%hriram%' GROUP BY product"))
    print("    top-3 held rows by premium:", all_("SELECT insurer_raw, partner_raw, product, net_premium FROM core_ingestionrow WHERE batch_id=6 AND status='HELD' ORDER BY net_premium DESC LIMIT 3"))

    # --- top-up 7: consolidated split ---
    print("\n[7] CLAIM (t7): 96 consolidated policies, 77 motor, 19 non-motor")
    print("    policies from batch 6:", one("SELECT COUNT(*) FROM core_policy WHERE ingestion_batch_id=6")[0])
    print("    by product:", all_("SELECT product, COUNT(*) FROM core_policy WHERE ingestion_batch_id=6 GROUP BY product ORDER BY 2 DESC"))

    # --- s72/t7: ERROR rows + the row-311 header block ---
    print("\n[8] CLAIM (s72/t7): 9 ERROR rows, 7 of them missing policy_no; the file's 2nd header block staged from sheet row 311")
    for rowno, pol, reason in all_("SELECT source_row_number, policy_no, reason FROM core_ingestionrow WHERE batch_id=6 AND status='ERROR' ORDER BY source_row_number"):
        print(f"    row {rowno}: policy_no={pol!r} reason={reason[:90]!r}")

    # --- t8/t7: insurer master ---
    print("\n[9] CLAIM (t7/t8): insurer master 10 rows, still contains synthetic 'Acme Gen'")
    print("    insurers:", all_("SELECT canonical_name, is_active FROM core_insurer ORDER BY canonical_name"))

    # --- t8/t6: partner master claims ---
    print("\n[10] CLAIM (t8/t6): 80 partners; SIBL='BeyondSure Private Limited' TYPE_1 with slab assigned + 17 policies; ROTARY 0; no Tirupati partner")
    print("    partner count:", one("SELECT COUNT(*) FROM core_partner")[0])
    print("    SIBL:", all_("SELECT partner_code, name, partner_type FROM core_partner WHERE partner_code='SIBL'"))
    print("    SIBL slab assignments:", all_("SELECT a.effective_month, s.code FROM core_partnerslabassignment a JOIN core_partnerslab s ON s.id=a.slab_id JOIN core_partner p ON p.id=a.partner_id WHERE p.partner_code='SIBL'"))
    print("    SIBL policies:", one("SELECT COUNT(*) FROM core_policy WHERE partner_id=(SELECT id FROM core_partner WHERE partner_code='SIBL')")[0])
    print("    ROTARY:", all_("SELECT partner_code, name FROM core_partner WHERE partner_code='ROTARY'"))
    print("    ROTARY policies:", one("SELECT COUNT(*) FROM core_policy WHERE partner_id=(SELECT id FROM core_partner WHERE partner_code='ROTARY')")[0])
    print("    partners named like tirupati:", one("SELECT COUNT(*) FROM core_partner WHERE name LIKE '%irupati%'")[0])

    # --- t8: GST-registered with empty gstin + state_code ---
    print("\n[11] CLAIM (t8): local shows 9 GST-registered partners with empty gstin AND empty state_code (6 real + 3 seed fixtures)")
    print("    gst_registered total:", one("SELECT COUNT(*) FROM core_partner WHERE gst_registered=1")[0])
    rows = all_("SELECT name, partner_code FROM core_partner WHERE gst_registered=1 AND (gstin IS NULL OR gstin='') AND (state_code IS NULL OR state_code='') ORDER BY name")
    print(f"    empty gstin+state_code: {len(rows)}")
    for n, c in rows:
        print(f"      {n} [{c}]")

    # --- s72: slab assignment dating ---
    print("\n[12] CLAIM (s72): 75 of 76 PartnerSlabAssignment rows are effective 2026-07-01")
    print("    total assignments:", one("SELECT COUNT(*) FROM core_partnerslabassignment")[0])
    print("    by effective_month:", all_("SELECT effective_month, COUNT(*) FROM core_partnerslabassignment GROUP BY effective_month ORDER BY 1"))

    # --- s72: grid version dating ---
    print("\n[13] CLAIM (s72): 0 grid versions of ANY status effective before 2026-07-01; 8 ACTIVE versions")
    print("    versions by status:", all_("SELECT status, COUNT(*) FROM core_rategridversion GROUP BY status"))
    print("    versions effective before 2026-07-01:", one("SELECT COUNT(*) FROM core_rategridversion WHERE effective_month < '2026-07-01'")[0])
    print("    distinct effective months:", all_("SELECT DISTINCT effective_month FROM core_rategridversion"))

    # --- t7/t8: portability cells ---
    print("\n[14] CLAIM (t7/t8): portability cells in ACTIVE versions = 58 (29 per slab), ALL zero; non-zero portability ACTIVE = 0")
    print("    ACTIVE cell count (s62's 686):", one("SELECT COUNT(*) FROM core_rategridcell c JOIN core_rategridversion v ON v.id=c.version_id WHERE v.status='ACTIVE' AND c.is_archived=0")[0])
    print("    portability cells per slab:", all_("SELECT v.partner_slab_id, COUNT(*), SUM(CASE WHEN c.rate=0 THEN 1 ELSE 0 END) AS zeros FROM core_rategridcell c JOIN core_rategridversion v ON v.id=c.version_id WHERE v.status='ACTIVE' AND c.is_archived=0 AND c.key LIKE '%PORTABILITY%' GROUP BY v.partner_slab_id"))
    print("    non-zero portability cells (ACTIVE):", one("SELECT COUNT(*) FROM core_rategridcell c JOIN core_rategridversion v ON v.id=c.version_id WHERE v.status='ACTIVE' AND c.is_archived=0 AND c.key LIKE '%PORTABILITY%' AND c.rate<>0")[0])
    print("    zero cells across ACTIVE (all kinds):", one("SELECT COUNT(*) FROM core_rategridcell c JOIN core_rategridversion v ON v.id=c.version_id WHERE v.status='ACTIVE' AND c.is_archived=0 AND c.rate=0")[0])

    # --- t7: motor DRAFT cells ---
    print("\n[15] CLAIM (t7): motor grid loaded as DRAFT - 28 and 32 cells; only 2 cells per version are OD basis, rest NET")
    print("    motor DRAFT versions:", all_("SELECT v.id, v.partner_slab_id, COUNT(c.id), SUM(CASE WHEN c.basis='OD' THEN 1 ELSE 0 END) AS od FROM core_rategridversion v LEFT JOIN core_rategridcell c ON c.version_id=v.id AND c.is_archived=0 WHERE v.product='MOTOR' AND v.status='DRAFT' GROUP BY v.id"))
    print("    motor DRAFT basis mix:", all_("SELECT v.id, c.basis, COUNT(*) FROM core_rategridcell c JOIN core_rategridversion v ON v.id=c.version_id WHERE v.product='MOTOR' AND v.status='DRAFT' AND c.is_archived=0 GROUP BY v.id, c.basis"))

    # --- s72: the never-executed chain ---
    print("\n[16] CLAIM (s72): calc_run_executed audit rows = 0; CommissionRecords on real policies = 0; Documents = 0; CommissionHolds = 0")
    print("    calc_run_executed audit rows:", one("SELECT COUNT(*) FROM core_auditlog WHERE action='calc_run_executed'")[0])
    print("    commission records total:", one("SELECT COUNT(*) FROM core_commissionrecord")[0])
    print("    commission records on batch-6 policies:", one("SELECT COUNT(*) FROM core_commissionrecord r JOIN core_policy p ON p.id=r.policy_id WHERE p.ingestion_batch_id=6")[0])
    print("    documents:", one("SELECT COUNT(*) FROM core_document")[0])
    print("    commission holds:", one("SELECT COUNT(*) FROM core_commissionhold")[0])

    # --- t6: fixture round-trip left counts unchanged ---
    print("\n[17] CLAIM (t6): after the photo fixture round-trip, policies 107 and commission records 11; (s71) partners 80")
    print("    policies:", one("SELECT COUNT(*) FROM core_policy")[0])
    print("    commission records:", one("SELECT COUNT(*) FROM core_commissionrecord")[0])
    print("    record status distribution:", all_("SELECT status, COUNT(*) FROM core_commissionrecord GROUP BY status ORDER BY status"))

    # --- t8: DocumentConfig locally ---
    print("\n[18] CLAIM (t8): local HOME_STATE_CODE='27'; HSN_SAC_CODE and PAYMENT_TERMS have NO local DocumentConfig row")
    print("    document config rows:", all_("SELECT key, value, effective_month, is_archived FROM core_documentconfig ORDER BY key, effective_month"))

    # --- t7: membership tables (for the month-scope + travel/Care claims, code side checked separately) ---
    print("\n[19] CONTEXT: membership tables + entry counts (t7's alias claims ride these)")
    print("    tables:", all_("SELECT id, product, name, source_field, effective_month, is_archived FROM core_membershiptable ORDER BY id"))
    print("    entries per table:", all_("SELECT table_id, COUNT(*) FROM core_membershipentry GROUP BY table_id ORDER BY table_id"))

    con.close()
    print("\n== end of raw-SQL derivations ==")


if __name__ == "__main__":
    sys.exit(main())
