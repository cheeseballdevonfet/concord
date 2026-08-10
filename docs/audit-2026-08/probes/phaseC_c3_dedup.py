"""Phase C probe C3: de-duplication - how the key is built, what slips it.

Adjudicates the two OPEN records (AUD-G1-006 the B6894857 identical pair;
AUD-B3-002 the backtick-B4002618 pair), enumerates the decoration class,
scans for same-number pairs, verifies all 97 batch-7 DUPLICATE verdicts
content-match their target policy, and proves the classification mechanism
on constructed cases (identical / sub-paise / one-paisa / cross-partner /
respelled-customer / decorated-number).

RUNS ENTIRELY ON A BYTE-IDENTICAL SCRATCH COPY of backend/db.sqlite3 in
%TEMP% - the real DB is opened for the copy only. Section [5] is a
DECLARED SIMULATION (rule 1.2): it creates a 'Tirupati' partner IN THE
SCRATCH COPY ONLY (production refuses this via inhouse_entities) to
observe what staging de-dup would do the day such rows resolve.

Usage:  .venv\\Scripts\\python docs/audit-2026-08/probes/phaseC_c3_dedup.py [scratch_dir]
"""
import hashlib
import json
import os
import shutil
import sqlite3
import sys
from datetime import date
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
REAL_DB = ROOT / "backend" / "db.sqlite3"


def md5(path):
    h = hashlib.md5()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def q2(v):
    return None if v is None else Decimal(str(v)).quantize(Decimal("0.01"))


def main():
    scratch = Path(sys.argv[1]) if len(sys.argv) > 1 else \
        Path(os.environ.get("TEMP", ".")) / "phaseC_c3"
    scratch.mkdir(parents=True, exist_ok=True)
    copy = scratch / "db_copy.sqlite3"
    shutil.copyfile(REAL_DB, copy)
    print("real db md5: %s" % md5(REAL_DB))
    print("copy    md5: %s (all reads/sim writes hit the copy)" % md5(copy))

    sys.path.insert(0, str(ROOT / "backend"))
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "concord.settings")
    import django
    django.setup()
    from django.conf import settings
    settings.DATABASES["default"]["NAME"] = str(copy)

    from core import ingestion, normalize
    from core.models import IngestionRow, Partner, Policy

    con = sqlite3.connect("file:%s?mode=ro" % copy.as_posix(), uri=True)
    con.row_factory = sqlite3.Row
    cur = con.cursor()

    print("\n[1] AUD-G1-006 pair: rows 132/133 (B6894857), batch 7")
    pair = list(cur.execute(
        "SELECT * FROM core_ingestionrow WHERE batch_id=7 AND "
        "source_row_number IN (132,133) ORDER BY source_row_number"))
    fields = ['policy_no', 'product', 'segment', 'plan_type', 'insurer_raw',
              'partner_raw', 'net_premium', 'sum_insured', 'issue_date',
              'vehicle_type', 'ppt', 'od_amount', 'tp_amount', 'gst_amount',
              'customer_name', 'login_date', 'ncb', 'pt', 'lead_status',
              'remark', 'product_attributes', 'status', 'reason',
              'dedup_key']
    diffs = []
    for f in fields:
        a, b = pair[0][f], pair[1][f]
        if a != b:
            diffs.append((f, a, b))
    for r in pair:
        print("   row %d: no=%r product=%s prem=%s date=%s partner=%r"
              % (r['source_row_number'], r['policy_no'], r['product'],
                 r['net_premium'], r['issue_date'], r['partner_raw']))
    print("   parsed-field diffs: %s" % (diffs or "NONE - byte-identical"))
    ra = json.loads(pair[0]['raw'])
    rb = json.loads(pair[1]['raw'])
    print("   raw col-B (labelled 'insurer'=customer): %r vs %r"
          % (ra.get('insurer'), rb.get('insurer')))
    rawdiff = {k: (ra.get(k), rb.get(k))
               for k in set(ra) | set(rb) if ra.get(k) != rb.get(k)}
    print("   raw-cell diffs: %s" % (rawdiff or "NONE"))
    print("   statuses: %s / %s" % (pair[0]['status'], pair[1]['status']))

    print("\n[2] AUD-B3-002: the decoration (backtick) class")
    deco = list(cur.execute(
        "SELECT source_row_number, policy_no FROM core_ingestionrow "
        "WHERE batch_id=7 AND policy_no != '' AND "
        "substr(policy_no,1,1) NOT GLOB '[A-Za-z0-9]' "
        "ORDER BY source_row_number"))
    print("   staged rows with a non-alphanumeric leading char: %d" % len(deco))
    plain_index = {}
    for r in cur.execute(
            "SELECT source_row_number, policy_no FROM core_ingestionrow "
            "WHERE batch_id=7 AND policy_no != ''"):
        plain_index.setdefault(r['policy_no'].upper(), []).append(
            r['source_row_number'])
    for r in deco:
        stripped = r['policy_no'].lstrip('`\'" .-_').upper()
        twins = plain_index.get(stripped, [])
        print("   row %d %r -> undecorated twin rows: %s"
              % (r['source_row_number'], r['policy_no'], twins or "none"))
        for n in [r['source_row_number']] + twins:
            d = cur.execute(
                "SELECT source_row_number, policy_no, insurer_raw, "
                "partner_raw, net_premium, issue_date, status, raw "
                "FROM core_ingestionrow WHERE batch_id=7 AND "
                "source_row_number=?", (n,)).fetchone()
            print("     row %d: no=%r insurer=%r partner=%r prem=%s "
                  "date=%s status=%s customer=%r"
                  % (d['source_row_number'], d['policy_no'],
                     d['insurer_raw'], d['partner_raw'], d['net_premium'],
                     d['issue_date'], d['status'],
                     json.loads(d['raw']).get('insurer')))
    # partner attribution of the decorated block
    print("   decorated rows by partner_raw:")
    for r in cur.execute(
            "SELECT partner_raw, COUNT(*) n FROM core_ingestionrow WHERE "
            "batch_id=7 AND policy_no != '' AND substr(policy_no,1,1) NOT "
            "GLOB '[A-Za-z0-9]' GROUP BY partner_raw ORDER BY n DESC"):
        print("     %-45s %d" % (r['partner_raw'], r['n']))
    # which of the class are consolidated policies?
    for r in cur.execute(
            "SELECT id, policy_no, product, issue_date, net_premium, "
            "partner_id, insurer, ingestion_batch_id FROM core_policy WHERE "
            "substr(policy_no,1,1) NOT GLOB '[A-Za-z0-9]'"):
        print("   POLICY %s %r %s date=%s prem=%s partner=%s batch=%s"
              % (r['id'], r['policy_no'], r['product'], r['issue_date'],
                 r['net_premium'], r['partner_id'],
                 r['ingestion_batch_id']))

    print("\n[3] same-number pairs across the 221 policies")
    groups = {}
    for r in cur.execute(
            "SELECT id, policy_no, insurer, issue_date, customer_name, "
            "net_premium, partner_id FROM core_policy"):
        key = (r['insurer'].lower(),
               normalize.normalize_policy_no(r['policy_no']))
        groups.setdefault(key, []).append(r)
    multi = {k: v for k, v in groups.items() if len(v) > 1}
    print("   (insurer, normalised policy_no) groups with >1 policy: %d"
          % len(multi))
    for k, v in sorted(multi.items()):
        for r in v:
            print("     %r: id=%s date=%s cust=%r prem=%s partner=%s"
                  % (k[1], r['id'], r['issue_date'], r['customer_name'],
                     r['net_premium'], r['partner_id']))
    # near-miss: same normalised number ACROSS insurers
    by_no = {}
    for r in cur.execute("SELECT id, policy_no, insurer FROM core_policy"):
        by_no.setdefault(
            normalize.normalize_policy_no(r['policy_no']), set()).add(
            r['insurer'])
    cross = {k: v for k, v in by_no.items() if len(v) > 1}
    print("   same normalised number under DIFFERENT insurers: %d %s"
          % (len(cross), sorted(cross) if cross else ""))

    print("\n[3b] batch-6 in-file duplicate pair 221/251: raw customers")
    p6 = list(cur.execute(
        "SELECT source_row_number, raw FROM core_ingestionrow WHERE "
        "batch_id=6 AND source_row_number IN (221,251) "
        "ORDER BY source_row_number"))
    for r in p6:
        print("   row %d raw col-B customer: %r"
              % (r['source_row_number'], json.loads(r['raw']).get('insurer')))

    print("\n[4] batch-7 DUPLICATE verdicts: content really identical?")
    money = ('net_premium', 'sum_insured', 'od_amount', 'tp_amount',
             'gst_amount')
    plain = ('product', 'segment', 'plan_type', 'vehicle_type', 'ppt',
             'customer_name', 'login_date', 'ncb', 'pt', 'lead_status',
             'remark')
    bad = ok = 0
    dup_rows_all = list(cur.execute(
        "SELECT * FROM core_ingestionrow WHERE batch_id=7 AND "
        "status='DUPLICATE'"))
    for r in dup_rows_all:
        p = cur.execute("SELECT p.*, i.canonical_name FROM core_policy p "
                        "LEFT JOIN core_insurer i ON i.id=p.insurer_ref_id "
                        "WHERE p.dedup_key=?", (r['dedup_key'],)).fetchone()
        if p is None:
            bad += 1
            print("   row %d: NO policy behind its dedup_key"
                  % r['source_row_number'])
            continue
        mism = [f for f in money if q2(r[f]) != q2(p[f])]
        mism += [f for f in plain if (r[f] or '') != (p[f] or '')]
        if json.loads(r['product_attributes'] or '{}') != \
                json.loads(p['product_attributes'] or '{}'):
            mism.append('product_attributes')
        if r['resolved_partner_id'] != p['partner_id']:
            mism.append('partner')
        if mism:
            bad += 1
            print("   row %d vs policy %s: DIFFERS on %s"
                  % (r['source_row_number'], p['id'], mism))
        else:
            ok += 1
    print("   identical: %d; differing: %d (a differing one would mean a "
          "conflict mislabelled DUPLICATE)" % (ok, bad))

    print("\n[4b] decorated/undecorated PAIR STATES + double-created money")
    pair_rows = []
    for r in deco:
        stripped = r['policy_no'].lstrip('`\'" .-_').upper()
        for n in plain_index.get(stripped, []):
            pair_rows.append((r['source_row_number'], n))
    double_prem = Decimal('0')
    n_double = 0
    for deco_n, plain_n in pair_rows:
        a = cur.execute(
            "SELECT policy_no, status, net_premium, issue_date, partner_raw "
            "FROM core_ingestionrow WHERE batch_id=7 AND source_row_number=?",
            (deco_n,)).fetchone()
        b = cur.execute(
            "SELECT policy_no, status, net_premium, issue_date, partner_raw "
            "FROM core_ingestionrow WHERE batch_id=7 AND source_row_number=?",
            (plain_n,)).fetchone()
        # a copy is LIVE if its dedup identity exists as a Policy
        live_a = cur.execute(
            "SELECT COUNT(*) FROM core_policy WHERE policy_no=?",
            (a['policy_no'],)).fetchone()[0]
        live_b = cur.execute(
            "SELECT COUNT(*) FROM core_policy WHERE policy_no=?",
            (b['policy_no'],)).fetchone()[0]
        state = ('BOTH-CONSOLIDATED' if live_a and live_b else
                 'one live, one not' if live_a or live_b else 'neither live')
        print("   %r(%s,%s) x %r(%s,%s): %s"
              % (a['policy_no'], a['partner_raw'][:20], a['net_premium'],
                 b['policy_no'], b['partner_raw'][:20], b['net_premium'],
                 state))
        if live_a and live_b:
            n_double += 1
            double_prem += q2(a['net_premium'])
    print("   pairs with BOTH copies live as policies: %d; duplicated "
          "premium (backtick copy): %s" % (n_double, double_prem))
    print("   worst ACTIVE cell rate per product (money ceiling basis):")
    for r in cur.execute(
            "SELECT v.product, MAX(CAST(c.rate AS REAL)) FROM "
            "core_rategridcell c JOIN core_rategridversion v ON "
            "v.id=c.version_id WHERE v.status='ACTIVE' AND c.is_archived=0 "
            "GROUP BY v.product"):
        print("     %s %s" % tuple(r))

    print("\n[4c] fuzzy sweep: same insurer+customer+premium, different "
          "policy number (batch 7)")
    fuzzy = {}
    for r in cur.execute(
            "SELECT source_row_number, policy_no, insurer_raw, net_premium, "
            "issue_date, partner_raw, resolved_insurer_id, raw "
            "FROM core_ingestionrow WHERE batch_id=7 AND policy_no != '' "
            "AND status != 'ERROR'"):
        cust = ' '.join(str(json.loads(r['raw']).get('insurer')
                            or '').split()).lower()
        if not cust:
            continue
        key = (r['resolved_insurer_id'], cust, str(q2(r['net_premium'])))
        fuzzy.setdefault(key, []).append(r)
    hits = 0
    for key, v in sorted(fuzzy.items(), key=lambda kv: kv[0][1]):
        nos = {x['policy_no'].lstrip('`\'" .-_').upper() for x in v}
        if len(v) > 1 and len(nos) > 1:
            hits += 1
            for x in v:
                print("   row %d %r %r prem=%s date=%s partner=%r"
                      % (x['source_row_number'], x['policy_no'],
                         key[1], x['net_premium'], x['issue_date'],
                         x['partner_raw'][:24]))
    print("   groups with SAME insurer+customer+premium but DIFFERENT "
          "numbers: %d" % hits)

    print("\n[5] mechanism tests (in-memory; classification only, no writes)")
    partner = Partner.objects.filter(name='Sundar Associates').first() or \
        Partner.objects.first()
    print("   using resolvable partner %r + insurer 'Care Insurance "
          "Limited' alias (both real master reads)" % partner.name)

    def mk(**over):
        f = dict(policy_no='AUDIT-C3-XYZ', product='HEALTH', segment='',
                 plan_type='Fresh', insurer_raw='Care Insurance Limited',
                 partner_raw=partner.name,
                 net_premium=Decimal('1000.00'), sum_insured=None,
                 issue_date=date(2026, 6, 15), vehicle_type='', ppt=None,
                 od_amount=None, tp_amount=None, gst_amount=None,
                 customer_name='AUDIT PROBE CUSTOMER', login_date=None,
                 ncb='', pt=None, lead_status='', remark='',
                 product_attributes={})
        f.update(over)
        return f

    def factory(status, reason='', **kw):
        return dict(status=status, reason=reason, **kw)

    def classify(fields, seen):
        out = ingestion._resolve_and_dedup(fields, seen, factory)
        if out['status'] == 'VALID':
            seen[out['dedup_key']] = (
                len(seen) + 1,
                ingestion._content_sig(out['resolved_partner'].pk, fields))
        return out['status'], out['reason'][:70]

    seen = {}
    print("   a) first copy:            %s %s" % classify(mk(), seen))
    print("   b) identical second copy: %s %s" % classify(mk(), seen))
    seen = {}
    classify(mk(net_premium=Decimal('1000.004')), seen)
    print("   c) sub-paise 1000.004 then 1000.00: %s %s"
          % classify(mk(net_premium=Decimal('1000.00')), seen))
    seen = {}
    classify(mk(), seen)
    print("   d) one-paisa 1000.01 after 1000.00: %s %s"
          % classify(mk(net_premium=Decimal('1000.01')), seen))
    other = Partner.objects.exclude(pk=partner.pk).first()
    seen = {}
    classify(mk(), seen)
    print("   e) same identity, partner %r:       %s %s"
          % ((other.name,) + classify(mk(partner_raw=other.name), seen)))
    seen = {}
    classify(mk(), seen)
    st, _ = classify(mk(customer_name='AUDIT  PROBE   CUSTOMER'), seen)
    print("   f) customer respelled ws-only:      %s (same key)" % st)
    seen = {}
    classify(mk(), seen)
    st, _ = classify(mk(customer_name='AUDIT PROBE CUSTOMER JR'), seen)
    print("   g) customer respelled (new token):  %s (DISTINCT key - the "
          "documented slip)" % st)
    seen = {}
    classify(mk(), seen)
    st, _ = classify(mk(policy_no='`AUDIT-C3-XYZ'), seen)
    print("   h) backtick-decorated number:       %s (DISTINCT key - the "
          "observed B4002618 slip)" % st)
    seen = {}
    classify(mk(issue_date=date(2026, 6, 16)), seen)
    st, _ = classify(mk(), seen)
    print("   i) same number, date +1 day:        %s (DISTINCT key - "
          "renewal by design)" % st)

    print("\n[6] SIMULATION (declared, scratch copy ONLY): Tirupati becomes "
          "resolvable; re-classify rows 132/133")
    print("   production refuses this create (inhouse_entities); the "
          "scratch insert below exists only to observe the de-dup step.")
    tir = Partner.objects.create(
        name='Tirupati', partner_type='TYPE_1', gst_registered=False,
        tds_basis='INDIVIDUAL')
    r132 = IngestionRow.objects.get(batch_id=7, source_row_number=132)
    r133 = IngestionRow.objects.get(batch_id=7, source_row_number=133)
    seen = {}
    s1 = classify(ingestion._staged_fields(r132), seen)
    s2 = classify(ingestion._staged_fields(r133), seen)
    print("   row 132 -> %s %s" % s1)
    print("   row 133 -> %s %s" % s2)
    print("   (VALID + DUPLICATE = the pair collapses to ONE policy; no "
          "double-consolidate, no double pay)")
    tir.delete()
    con.close()


if __name__ == '__main__':
    main()
