"""Phase C probe C5c: the insurer master vs client sources.

The C5 mandate names the insurer master explicitly. There is no client
artifact that enumerates insurers WITH commercial fields (the closure
file carries spellings, the grid books carry rate-row labels, the API and
sub-broker lists are partners-only) - so this probe establishes coverage
and provenance instead: every master row's origin (seed vs s78 audited
create), the closure file's coverage, the synthetic 'Acme Gen' row's
inertness on real data, and which master rows no June row uses.

READ-ONLY: sqlite mode=ro; writes nothing.

Usage:  .venv\\Scripts\\python docs/audit-2026-08/probes/phaseC_c5c_insurers.py
"""
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
DB = "file:%s?mode=ro" % (ROOT / "backend" / "db.sqlite3").as_posix()


def main():
    con = sqlite3.connect(DB, uri=True)
    con.row_factory = sqlite3.Row
    cur = con.cursor()

    print("[1] insurer master provenance")
    rows = list(cur.execute(
        "SELECT i.id, i.canonical_name, i.is_active, "
        "(SELECT COUNT(*) FROM core_insureralias a WHERE a.insurer_id=i.id)"
        " aliases, "
        "(SELECT COUNT(*) FROM core_policy p WHERE p.insurer_ref_id=i.id) "
        "policies, "
        "(SELECT COUNT(*) FROM core_ingestionrow r WHERE "
        "r.resolved_insurer_id=i.id AND r.batch_id=7) june_rows, "
        "(SELECT MAX(substr(l.timestamp,1,10)) FROM core_auditlog l WHERE "
        "l.action='insurer_created' AND l.entity_type='Insurer' AND "
        "l.entity_id=CAST(i.id AS TEXT)) created_audit "
        "FROM core_insurer i ORDER BY i.id"))
    for r in rows:
        origin = ('audited create %s' % r['created_audit']
                  if r['created_audit'] else 'seed (pre-audit-trail)')
        print("   %2d %-50s aliases=%2d policies=%3d june_rows=%3d  %s"
              % (r['id'], r['canonical_name'], r['aliases'], r['policies'],
                 r['june_rows'], origin))

    print("\n[2] 'Acme Gen' (the synthetic row) inertness on real data")
    for r in cur.execute(
            "SELECT r.batch_id, r.source_row_number, r.status, "
            "b.original_filename FROM core_ingestionrow r JOIN "
            "core_ingestionbatch b ON b.id=r.batch_id WHERE "
            "r.resolved_insurer_id=(SELECT id FROM core_insurer WHERE "
            "canonical_name='Acme Gen')"):
        print("   staged row: batch %s row %s %s (%s)"
              % (r['batch_id'], r['source_row_number'], r['status'],
                 r['original_filename']))
    n_pol = cur.execute(
        "SELECT COUNT(*) FROM core_policy WHERE insurer_ref_id="
        "(SELECT id FROM core_insurer WHERE canonical_name='Acme Gen')"
    ).fetchone()[0]
    print("   policies riding Acme Gen: %d" % n_pol)

    print("\n[3] master rows with NO June-book row")
    for r in rows:
        if r['june_rows'] == 0:
            print("   %s" % r['canonical_name'])

    print("\n[4] client sources that could field-compare insurers: NONE")
    print("   - the closure file carries insurer SPELLINGS only (col AA)")
    print("   - the grid books carry rate-row labels only")
    print("   - the partner API / sub-broker lists carry no insurer data")
    print("   (coverage fact, not a probe assertion: verified by the C4 "
          "census - every closure spelling resolves - and the C5 source "
          "inventory)")
    con.close()


if __name__ == '__main__':
    main()
