"""Phase C probe C2: staged -> Policy consolidation accounting.

For batches 6 and 7 (the June file staged twice): which staged rows became
policies, which did not and under which NAMED rule, the batch-6 -> batch-7
movement matrix, duplicate accounting (whose policy each DUPLICATE row
points at), the HELD-reason breakdown, and field-by-field promotion
fidelity (every consolidated staging row vs the Policy it became).

READ-ONLY: sqlite mode=ro; writes nothing.

Usage:  .venv\\Scripts\\python docs/audit-2026-08/probes/phaseC_c2_consolidation.py
"""
import json
import re
import sqlite3
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
DB = "file:%s?mode=ro" % (ROOT / "backend" / "db.sqlite3").as_posix()

# Fields copied verbatim from IngestionRow to Policy by
# ingestion.consolidate_batch (probe's own list, cross-checked vs the code).
COPY_FIELDS = ['policy_no', 'product', 'segment', 'plan_type', 'net_premium',
               'sum_insured', 'issue_date', 'vehicle_type', 'ppt',
               'od_amount', 'tp_amount', 'gst_amount', 'customer_name',
               'login_date', 'ncb', 'pt', 'lead_status', 'remark',
               'product_attributes']


def reason_class(status, reason):
    if status in ('CONSOLIDATED', 'VALID'):
        return status
    if status == 'ERROR':
        if 'longer than 15 digits' in reason:
            return 'ERROR: policy_no precision lost (>15-digit number)'
        m = re.match(r'Missing/invalid required field\(s\): (.*)\.$', reason)
        if m:
            head = m.group(1).split(' (')[0]
            return 'ERROR: missing/invalid %s' % head
        return 'ERROR: other'
    if status == 'HELD':
        if reason.startswith('Unresolved insurer'):
            return 'HELD: unresolved insurer'
        if reason.startswith('Unresolved partner'):
            return 'HELD: unresolved partner'
        if 'Identity conflict' in reason:
            return 'HELD: identity conflict'
        return 'HELD: other'
    if status == 'DUPLICATE':
        if 'in this batch' in reason:
            return 'DUPLICATE: of a row in this batch'
        if 'existing policy' in reason:
            return 'DUPLICATE: of an existing policy'
        return 'DUPLICATE: other'
    return status


def main():
    con = sqlite3.connect(DB, uri=True)
    con.row_factory = sqlite3.Row
    cur = con.cursor()

    for batch_id in (6, 7):
        print('== batch %d: exclusion accounting ==' % batch_id)
        classes = {}
        for r in cur.execute(
                "SELECT status, reason FROM core_ingestionrow "
                "WHERE batch_id=?", (batch_id,)):
            c = reason_class(r['status'], r['reason'])
            classes[c] = classes.get(c, 0) + 1
        total = 0
        for c in sorted(classes):
            print('   %-55s %d' % (c, classes[c]))
            total += classes[c]
        print('   total staged: %d' % total)

    print('\n== batch 6 -> batch 7 movement matrix (per source row) ==')
    b6 = {r['source_row_number']: r for r in cur.execute(
        "SELECT source_row_number, status FROM core_ingestionrow "
        "WHERE batch_id=6")}
    b7 = {r['source_row_number']: r for r in cur.execute(
        "SELECT source_row_number, status FROM core_ingestionrow "
        "WHERE batch_id=7")}
    matrix = {}
    for n in sorted(set(b6) | set(b7)):
        key = '%s -> %s' % (b6[n]['status'] if n in b6 else '-',
                            b7[n]['status'] if n in b7 else '-')
        matrix[key] = matrix.get(key, 0) + 1
    for k in sorted(matrix):
        print('   %-30s %d' % (k, matrix[k]))

    print('\n== duplicate accounting (batch 7) ==')
    dup_rows = list(cur.execute(
        "SELECT source_row_number, dedup_key, reason FROM core_ingestionrow "
        "WHERE batch_id=7 AND status='DUPLICATE' ORDER BY source_row_number"))
    of_existing = of_batch = unmatched = 0
    for r in dup_rows:
        if 'in this batch' in r['reason']:
            of_batch += 1
            print('   in-file duplicate: row %d key=%r'
                  % (r['source_row_number'], r['dedup_key']))
            continue
        pol = cur.execute(
            "SELECT id, ingestion_batch_id FROM core_policy WHERE dedup_key=?",
            (r['dedup_key'],)).fetchone()
        if pol is None:
            unmatched += 1
            print('   UNMATCHED duplicate: row %d key=%r'
                  % (r['source_row_number'], r['dedup_key']))
        else:
            of_existing += 1
            if pol['ingestion_batch_id'] != 6:
                print('   duplicate row %d points at a policy from batch %s'
                      % (r['source_row_number'], pol['ingestion_batch_id']))
    print('   duplicates of existing policies: %d (expected 96, all batch 6)'
          % of_existing)
    print('   in-file duplicates: %d; unmatched: %d' % (of_batch, unmatched))
    b6dup = list(cur.execute(
        "SELECT source_row_number, reason FROM core_ingestionrow "
        "WHERE batch_id=6 AND status='DUPLICATE'"))
    for r in b6dup:
        print('   batch-6 duplicate: row %d (%s)'
              % (r['source_row_number'], r['reason'][:60]))

    print('\n== HELD reason names (batch 7) ==')
    held_names = {}
    for r in cur.execute(
            "SELECT reason FROM core_ingestionrow WHERE batch_id=7 "
            "AND status='HELD'"):
        m = re.search(r"Unresolved (insurer|partner) '([^']*)'", r['reason'])
        key = ('%s: %s' % (m.group(1), m.group(2))) if m \
            else r['reason'][:70]
        held_names[key] = held_names.get(key, 0) + 1
    for k in sorted(held_names, key=lambda k: (-held_names[k], k)):
        print('   %-55s %d' % (k, held_names[k]))
    print('   held total: %d' % sum(held_names.values()))

    print('\n== promotion fidelity: staged row vs the Policy it became ==')
    for batch_id in (6, 7):
        rows = list(cur.execute(
            "SELECT * FROM core_ingestionrow WHERE batch_id=? "
            "AND status='CONSOLIDATED'", (batch_id,)))
        n_null_policy = 0
        mismatches = 0
        checked = 0
        for r in rows:
            if r['policy_id'] is None:
                n_null_policy += 1
                continue
            p = cur.execute("SELECT * FROM core_policy WHERE id=?",
                            (r['policy_id'],)).fetchone()
            checked += 1
            for f in COPY_FIELDS:
                rv, pv = r[f], p[f]
                if f == 'product_attributes':
                    rv = json.loads(rv or '{}')
                    pv = json.loads(pv or '{}')
                elif f in ('net_premium', 'sum_insured', 'od_amount',
                           'tp_amount', 'gst_amount'):
                    rv = None if rv is None else Decimal(str(rv))
                    pv = None if pv is None else Decimal(str(pv))
                if rv != pv:
                    mismatches += 1
                    print('   batch %d row %d field %s: staged=%r policy=%r'
                          % (batch_id, r['source_row_number'], f, rv, pv))
            # provenance / identity fields
            if p['partner_id'] != r['resolved_partner_id']:
                mismatches += 1
                print('   batch %d row %d: partner_id %s != resolved %s'
                      % (batch_id, r['source_row_number'], p['partner_id'],
                         r['resolved_partner_id']))
            if p['insurer_ref_id'] != r['resolved_insurer_id']:
                mismatches += 1
                print('   batch %d row %d: insurer_ref %s != resolved %s'
                      % (batch_id, r['source_row_number'],
                         p['insurer_ref_id'], r['resolved_insurer_id']))
            canon = cur.execute(
                "SELECT canonical_name FROM core_insurer WHERE id=?",
                (r['resolved_insurer_id'],)).fetchone()
            if canon and p['insurer'] != canon['canonical_name']:
                mismatches += 1
                print('   batch %d row %d: insurer string %r != canonical %r'
                      % (batch_id, r['source_row_number'], p['insurer'],
                         canon['canonical_name']))
            if p['dedup_key'] != r['dedup_key']:
                mismatches += 1
                print('   batch %d row %d: dedup_key differs'
                      % (batch_id, r['source_row_number']))
            if p['ingestion_batch_id'] != batch_id:
                mismatches += 1
                print('   batch %d row %d: policy batch %s'
                      % (batch_id, r['source_row_number'],
                         p['ingestion_batch_id']))
        print('   batch %d: %d consolidated rows checked, %d with NULL '
              'policy link, %d mismatches'
              % (batch_id, checked, n_null_policy, mismatches))

    print('\n== global counts ==')
    for r in cur.execute(
            "SELECT b.id, b.cycle_month, COUNT(p.id) FROM "
            "core_ingestionbatch b LEFT JOIN core_policy p "
            "ON p.ingestion_batch_id=b.id GROUP BY b.id"):
        print('   batch %s cycle %s -> %d policies' % tuple(r))
    n = cur.execute("SELECT COUNT(*) FROM core_policy").fetchone()[0]
    d = cur.execute(
        "SELECT COUNT(DISTINCT dedup_key) FROM core_policy").fetchone()[0]
    print('   policies total: %d; distinct dedup_keys: %d' % (n, d))
    stray = cur.execute(
        "SELECT COUNT(*) FROM core_ingestionrow WHERE status='VALID' "
        "AND batch_id IN (6,7)").fetchone()[0]
    print('   VALID rows remaining in batches 6/7: %d' % stray)
    con.close()


if __name__ == '__main__':
    main()
