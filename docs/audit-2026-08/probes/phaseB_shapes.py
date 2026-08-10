"""Phase B probe 0: READ-ONLY shapes inventory for the money-path audit.

Audit phase B of docs/SPRINT_SYSTEM_AUDIT_PLAN.md. Establishes the D2 grid /
config / rule-data shapes phase B's probes run against, so no later probe
guesses a shape from memory.

READ-ONLY: the database is opened with sqlite URI mode=ro (this script
cannot write); the client workbook is opened openpyxl read_only.

Usage:  .venv\\Scripts\\python docs/audit-2026-08/probes/phaseB_shapes.py
"""
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
DB = ROOT / "backend" / "db.sqlite3"


def main():
    con = sqlite3.connect(f"file:{DB.as_posix()}?mode=ro", uri=True)
    cur = con.cursor()

    print("== grid versions ==")
    for row in cur.execute(
        "SELECT id, product, partner_slab_id, effective_month, status, source_ref, note "
            "FROM core_rategridversion ORDER BY id"):
        print(row)

    print("\n== partner slabs ==")
    for row in cur.execute(
            "SELECT id, code, label, slab_pct, is_active FROM core_partnerslab ORDER BY id"):
        print(row)

    print("\n== cells per version/status ==")
    for row in cur.execute(
        "SELECT version_id, is_archived, COUNT(*), SUM(CASE WHEN rate=0 THEN 1 ELSE 0 END) "
            "FROM core_rategridcell GROUP BY version_id, is_archived ORDER BY version_id"):
        print(row)

    print("\n== calcconfig rows ==")
    for row in cur.execute(
        "SELECT id, key, qualifier, value, effective_month, is_archived "
            "FROM core_calcconfig ORDER BY key, qualifier, effective_month"):
        print(row)

    print("\n== reconconfig/documentconfig ==")
    for row in cur.execute(
            "SELECT key, value, effective_month, is_archived FROM core_reconconfig ORDER BY key"):
        print(("recon",) + row)
    for row in cur.execute(
            "SELECT key, value, effective_month, is_archived FROM core_documentconfig ORDER BY key"):
        print(("doc",) + row)

    print("\n== commission-record / hold / document counts ==")
    for t in ("core_commissionrecord", "core_commissionhold", "core_document",
              "core_payoutbatch"):
        n = cur.execute("SELECT COUNT(*) FROM %s" % t).fetchone()[0]
        print(t, n)

    print("\n== rate rules / band schemes / membership tables ==")
    for row in cur.execute(
        "SELECT product, code, outcome_type, priority, effective_month, is_archived "
            "FROM core_raterule ORDER BY product, code, effective_month"):
        print(("rule",) + row)
    for row in cur.execute(
        "SELECT product, dimension_name, effective_month, is_archived "
            "FROM core_bandscheme ORDER BY product, dimension_name, effective_month"):
        print(("band",) + row)
    for row in cur.execute(
        "SELECT id, product, name, effective_month, is_archived "
            "FROM core_membershiptable ORDER BY product, name, effective_month"):
        print(("mtable",) + row)

    print("\n== rate dimensions ==")
    for row in cur.execute(
        "SELECT product, name, match_kind, source_ref, is_required, is_active, "
            "specificity_weight, group_specificity_weight "
            "FROM core_ratedimension ORDER BY product, ordering, name"):
        print(row)

    con.close()

    print("\n== June Master Payout V2 sheet inventory (read_only) ==")
    import openpyxl
    wb = openpyxl.load_workbook(
        ROOT / "client_data" / "June Master Payout _V2_after red delete.xlsx",
        read_only=True, data_only=True)
    for ws in wb.worksheets:
        print(repr(ws.title), ws.max_row, ws.max_column, ws.sheet_state)
    wb.close()


if __name__ == "__main__":
    main()
