"""Phase H probe H2: the honest coverage table, per product line.

Audit phase H of docs/SPRINT_SYSTEM_AUDIT_PLAN.md. H2 demands: by product
line - rows in the book, rows consolidated, rows that price, and rupees;
plus what each remaining blocker would unlock if resolved.

Sources:
  - REAL DB, read-only (file:...?mode=ro): the staging/consolidation state
    of the June book (batches 6 and 7, both cycle 2026-06-01, the same
    client file ingested twice).
  - A throwaway BYTE-COPY of db.sqlite3 on which the production
    run_calc_cycle --apply is executed (self-contained re-run of the H1
    probe) so "rows that price" is OBSERVED, never estimated. The real db
    md5 is printed before and after.

Rupee rule (plan 1.3): every premium sum is derived twice - SQL SUM() and a
Python-Decimal loop over the same rows; a mismatch is itself a finding.

Usage:
  .venv\\Scripts\\python docs/audit-2026-08/probes/phaseH_h2_coverage.py [scratch_dir]
"""
import hashlib
import io
import os
import re
import shutil
import sqlite3
import sys
from collections import Counter, defaultdict
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
REAL_DB = ROOT / "backend" / "db.sqlite3"
REAL_CYCLE = "2026-06-01"
PRODUCTS = ("HEALTH", "LIFE", "MOTOR", "SME", "TRAVEL")

# exact-prefix gate classification for the run's hold reasons; must
# PARTITION the hold set (asserted below - a reason matching none or two is
# a probe bug surfaced loudly, not absorbed)
GATES = (
    ("motor platform gate", "Motor is platform-held"),
    ("slab dating [VERSION]", "[VERSION] partner "),
    ("transaction vocabulary", "Unrecognised transaction/plan type"),
    ("TDS config dating", "No TDS %"),
    ("grid membership [DIMENSION]", "[DIMENSION]"),
    ("missing policy date", "No policy issue/start date"),
)


def md5(path):
    h = hashlib.md5()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def asc(s):
    return str(s).encode("ascii", "backslashreplace").decode()


def norm_pno(pno):
    """Phase-C-style normalisation: uppercase alphanumerics only."""
    return re.sub(r"[^A-Za-z0-9]", "", str(pno or "")).upper()


def dual_sum(cur, sql, params=()):
    """SQL SUM vs Python-Decimal loop over the same predicate."""
    row_sql = cur.execute(sql.replace("__AGG__", "coalesce(sum(x), 0)"),
                          params).fetchone()[0]
    total = Decimal("0")
    for (v,) in cur.execute(sql.replace("__AGG__", "x"), params):
        if v is not None:
            total += Decimal(str(v))
    sql_d = Decimal(str(row_sql)).quantize(Decimal("0.01"))
    py_d = total.quantize(Decimal("0.01"))
    flag = "" if sql_d == py_d else "  *** ROUTES DISAGREE ***"
    return sql_d, py_d, flag


def gate_of(reason):
    hits = [name for name, prefix in GATES if (reason or "").startswith(prefix)]
    assert len(hits) == 1, "unclassifiable reason: %r" % reason
    return hits[0]


def main():
    scratch = Path(sys.argv[1]) if len(sys.argv) > 1 else \
        Path(os.environ.get("TEMP", ".")) / "phaseH_h2"
    scratch.mkdir(parents=True, exist_ok=True)
    copy = scratch / "db_copy.sqlite3"
    shutil.copyfile(REAL_DB, copy)
    before = md5(REAL_DB)
    print("real db md5 (before): %s" % before)

    # -- the observed run on the copy (self-contained; mirrors phaseH_h1) --
    sys.path.insert(0, str(ROOT / "backend"))
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "concord.settings")
    import django
    django.setup()
    from django.conf import settings
    settings.DATABASES["default"]["NAME"] = str(copy)
    from django.core.management import call_command
    out = io.StringIO()
    call_command("run_calc_cycle", cycle=REAL_CYCLE, apply=True,
                 actor="finance",
                 note="audit phase H coverage - THROWAWAY BYTE-COPY",
                 stdout=out)
    print("apply on copy: %s"
          % [l for l in out.getvalue().splitlines() if "computed" in l])

    ro = sqlite3.connect(r"file:%s?mode=ro" % REAL_DB.as_posix(), uri=True)
    rc = ro.cursor()
    cp = sqlite3.connect(r"file:%s?mode=ro" % copy.as_posix(), uri=True)
    cc = cp.cursor()

    print("\n" + "=" * 72)
    print("H2-A  THE BOOK (batch 7 staging = the newest full ingest of the")
    print("      one real file; 383 source rows) - by product")
    print("=" * 72)
    for prod in PRODUCTS + (None,):
        pred = "and product = ?" if prod else ""
        params = (prod,) if prod else ()
        n = rc.execute("select count(*) from core_ingestionrow "
                       "where batch_id = 7 %s" % pred, params).fetchone()[0]
        s, p, flag = dual_sum(
            rc, "select net_premium as x from core_ingestionrow "
                "where batch_id = 7 %s __AGG__" % ""
                if False else
                "select __AGG__ from (select net_premium as x from "
                "core_ingestionrow where batch_id = 7 %s)" % pred, params)
        print("  %-8s rows=%3d  premium SQL=%12s PY=%12s%s"
              % (prod or "TOTAL", n, s, p, flag))
    print("\n  batch 7 staging status:")
    for st, n in rc.execute("select status, count(*) from core_ingestionrow "
                            "where batch_id = 7 group by 1 order by 1"):
        print("    %-14s %d" % (st, n))
    print("  batch 6 staging status (the FIRST ingest of the same file):")
    for st, n in rc.execute("select status, count(*) from core_ingestionrow "
                            "where batch_id = 6 group by 1 order by 1"):
        print("    %-14s %d" % (st, n))

    print("\n" + "=" * 72)
    print("H2-B  CONSOLIDATED (the union both batches put into Policy,")
    print("      cycle %s) - by product" % REAL_CYCLE)
    print("=" * 72)
    for prod in PRODUCTS + (None,):
        pred = "and p.product = ?" if prod else ""
        params = (prod,) if prod else ()
        n = rc.execute(
            "select count(*) from core_policy p join core_ingestionbatch b "
            "on b.id = p.ingestion_batch_id where b.cycle_month = '%s' %s"
            % (REAL_CYCLE, pred), params).fetchone()[0]
        s, p2, flag = dual_sum(
            rc, "select __AGG__ from (select p.net_premium as x from "
                "core_policy p join core_ingestionbatch b on "
                "b.id = p.ingestion_batch_id where b.cycle_month = '%s' %s)"
                % (REAL_CYCLE, pred), params)
        print("  %-8s rows=%3d  premium SQL=%12s PY=%12s%s"
              % (prod or "TOTAL", n, s, p2, flag))

    print("\n  double-consolidated pairs (normalised policy_no seen twice "
          "in the cycle):")
    seen = defaultdict(list)
    for pid, pno, prod, prem, batch, pn in rc.execute(
            "select p.id, p.policy_no, p.product, p.net_premium, "
            "p.ingestion_batch_id, p.partner_id from core_policy p join "
            "core_ingestionbatch b on b.id = p.ingestion_batch_id "
            "where b.cycle_month = '%s'" % REAL_CYCLE):
        seen[norm_pno(pno)].append((pid, pno, prod, prem, batch, pn))
    pairs = {k: v for k, v in seen.items() if len(v) > 1}
    dbl = Decimal("0")
    n_single = 0
    for k, v in sorted(pairs.items()):
        prem = min(Decimal(str(r[3])) for r in v)  # min-basis copy premium
        dbl += prem
        copies = "; ".join("id %s b%s prem %s partner %s"
                           % (r[0], r[4], r[3], r[5]) for r in v)
        batches = sorted({r[4] for r in v})
        tag = ("SINGLE-INGEST b%s" % batches[0] if len(batches) == 1
               else "CROSS-BATCH")
        if len(batches) == 1:
            n_single += 1
        print("    %-18s x%d product=%s [%s] %s"
              % (asc(k), len(v), v[0][2], copies, tag))
    print("  pairs=%d (%d single-ingest, %d cross-batch), min-basis "
          "one-copy premium double-counted=%s (phase-C AUD-C3-001 said "
          "7 pairs / Rs 131,417.73 on its copy-choice basis)"
          % (len(pairs), n_single, len(pairs) - n_single, dbl))

    print("\n" + "=" * 72)
    print("H2-C  WHAT PRICES (observed on the copy) - the gate x product")
    print("      matrix of the 210 records the production run wrote")
    print("=" * 72)
    mat = defaultdict(Counter)
    prem_at = defaultdict(Decimal)
    n_calc = 0
    for prod, status, reason, prem in cc.execute(
            "select p.product, r.status, r.hold_reason, p.net_premium "
            "from core_commissionrecord r join core_policy p on "
            "p.id = r.policy_id join core_ingestionbatch b on "
            "b.id = p.ingestion_batch_id where b.cycle_month = '%s'"
            % REAL_CYCLE):
        if status == "HOLD":
            g = gate_of(reason)
            mat[g][prod] += 1
            prem_at[g] += Decimal(str(prem)) if prem is not None else Decimal(0)
        else:
            n_calc += 1
            mat["PRICES (status=%s)" % status][prod] += 1
    print("  rows that PRICE: %d" % n_calc)
    hdr = "  %-28s" + " %7s" * len(PRODUCTS) + " %7s  %s"
    print(hdr % (("gate",) + PRODUCTS + ("total", "premium held at gate")))
    for g in [g for g, _ in GATES] + [k for k in mat if k.startswith("PRICES")]:
        row = mat.get(g, Counter())
        print(hdr % ((g,) + tuple(row.get(p, 0) for p in PRODUCTS)
                     + (sum(row.values()), prem_at.get(g, Decimal(0)))))

    print("\n  the double-consolidated pairs AFTER the run (both copies "
          "now carry a HOLD record):")
    for k, v in sorted(pairs.items()):
        ids = tuple(r[0] for r in v)
        sts = [s for (s,) in cc.execute(
            "select status from core_commissionrecord where policy_id in "
            "(%s)" % ",".join("?" * len(ids)), ids)]
        print("    %-18s policy_ids=%s record statuses=%s"
              % (asc(k), ids, sts))

    print("\n" + "=" * 72)
    print("H2-D  THE BLOCKER CHAIN - what each unlock exposes next")
    print("=" * 72)
    print("  (a) slab dating: earliest slab effective_month per partner "
          "holding at the slab gate:")
    for em, n in cc.execute(
            "select (select min(effective_month) from "
            "core_partnerslabassignment a where a.partner_id = p.partner_id)"
            " em, count(distinct p.partner_id) from core_commissionrecord r "
            "join core_policy p on p.id = r.policy_id join "
            "core_ingestionbatch b on b.id = p.ingestion_batch_id "
            "where b.cycle_month = '%s' and r.hold_reason like "
            "'[VERSION] partner %%' group by 1" % REAL_CYCLE):
        print("      earliest slab %s : %d partner(s)" % (em, n))
    print("  (b) grid versions in force: distinct effective_month of "
          "non-DRAFT versions:")
    for em, st, n in rc.execute(
            "select effective_month, status, count(*) from "
            "core_rategridversion where status != 'DRAFT' group by 1,2"):
        print("      %s %s x%d" % (em, st, n))
    print("      => a slab backdate ALONE moves those rows to the grid "
          "version gate (no version predates 2026-07-01)")
    print("  (c) the ONLY rows that cleared both dating gates carry "
          "issue_date >= 2026-07-01:")
    for r in cc.execute(
            "select p.id, p.policy_no, p.product, p.issue_date, "
            "p.partner_id from core_commissionrecord cr join core_policy p "
            "on p.id = cr.policy_id join core_ingestionbatch b on "
            "b.id = p.ingestion_batch_id where b.cycle_month = '%s' and "
            "cr.hold_reason like '[DIMENSION]%%'" % REAL_CYCLE):
        print("      %s" % (tuple(asc(x) for x in r),))
    print("  (d) issue-date span of the cycle (each policy dates its own "
          "gates):")
    for r in rc.execute(
            "select min(issue_date), max(issue_date) from core_policy p "
            "join core_ingestionbatch b on b.id = p.ingestion_batch_id "
            "where b.cycle_month = '%s'" % REAL_CYCLE):
        print("      %s -> %s" % r)
    print("  (e) LOCAL grid-membership mapping state (the s78/s81 mapping "
          "acts):")
    for tbl, n in rc.execute(
            "select t.name, count(e.id) from core_membershiptable t left "
            "join core_membershipentry e on e.table_id = t.id "
            "group by 1 order by 1"):
        print("      table %-28s entries=%d" % (asc(tbl), n))
    for act, n in rc.execute(
            "select action, count(*) from core_auditlog where action like "
            "'%membership%' group by 1"):
        print("      audit %-28s x%d" % (act, n))

    print("\n" + "=" * 72)
    print("H2-E  NEVER-CONSOLIDATED REMAINDER of the book (batch 7 view)")
    print("=" * 72)
    for st in ("HELD", "ERROR", "DUPLICATE"):
        n = rc.execute("select count(*) from core_ingestionrow where "
                       "batch_id = 7 and status = ?", (st,)).fetchone()[0]
        s, p2, flag = dual_sum(
            rc, "select __AGG__ from (select net_premium as x from "
                "core_ingestionrow where batch_id = 7 and status = ?)",
            (st,))
        print("  %-10s rows=%3d premium SQL=%12s PY=%12s%s"
              % (st, n, s, p2, flag))
    print("  HELD reasons (top, verbatim truncated):")
    for reason, n in rc.execute(
            "select reason, count(*) from core_ingestionrow where "
            "batch_id = 7 and status = 'HELD' group by 1 order by 2 desc "
            "limit 8"):
        print("    %4d  %s" % (n, asc(reason)[:120]))

    after = md5(REAL_DB)
    print("\nreal db md5 (after):  %s" % after)
    print("REAL DB UNTOUCHED: %s" % ("YES" if after == before else
                                     "*** NO - STOP ***"))


if __name__ == "__main__":
    main()
