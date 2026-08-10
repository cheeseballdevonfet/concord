"""Phase F probe F1 - LOCAL sqlite vs the HOSTED dumpdata snapshot, field by field.

USAGE (read-only by construction - the sqlite side opens mode=ro, the hosted
side is a dumpdata JSON file, never a live connection):

    python docs/audit-2026-08/probes/phaseF_f1_local_vs_hosted.py \
        --local <path-to-sqlite-copy> --dump <path-to-hosted-dumpdata.json>

PROVENANCE DISCIPLINE (rule 1.4): the dump file is NOT the live hosted DB.
It is the hosted database AS OF the moment the dump was taken (the file's
own mtime + the WORKLOG record of the act that took it). Every number this
probe prints about "hosted" carries that as-of; drift after the dump is
invisible here and needs a fresh dump (runbook act-0 pattern) to rule out.

Prints counts, tuples and set-diffs only. GSTIN values are MASKED to
first-2/last-2; no password hash, session key or token is ever read.
"""
import argparse
import json
import sqlite3
import sys
from collections import Counter
from decimal import Decimal
from pathlib import Path

# core.normalize is a pure module (no Django) - imported for section I's
# name-resolution re-derivation only.
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'backend'))
from core.normalize import normalize_name  # noqa: E402


def mask_gstin(g):
    if not g:
        return g
    g = str(g)
    return g[:2] + '*' * max(0, len(g) - 4) + g[-2:] if len(g) >= 6 else '**'


def load_dump(path):
    with open(path, encoding='utf-8') as fh:
        data = json.load(fh)
    by_model = {}
    for obj in data:
        by_model.setdefault(obj['model'], []).append(obj)
    return by_model


def local_counts(con):
    rows = con.execute(
        "select name from sqlite_master where type='table' and name like 'core_%'"
        " or name in ('auth_user','django_admin_log')").fetchall()
    out = {}
    for (t,) in rows:
        out[t] = con.execute('select count(*) from "%s"' % t).fetchone()[0]
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--local', required=True)
    ap.add_argument('--dump', required=True)
    args = ap.parse_args()

    con = sqlite3.connect('file:%s?mode=ro' % args.local.replace('\\', '/'),
                          uri=True)
    dump = load_dump(args.dump)

    print('== A. whole-DB shape: rows per model, hosted(dump) vs local ==')
    hosted_counts = {m: len(v) for m, v in sorted(dump.items())}
    # dumpdata model label 'core.partner' -> local table 'core_partner'
    lc = local_counts(con)
    seen_tables = set()
    for model, hn in sorted(hosted_counts.items()):
        table = model.replace('.', '_')
        ln = lc.get(table)
        seen_tables.add(table)
        marker = '' if ln == hn else '   <-- DIFFERS'
        print('  %-38s hosted=%-6s local=%-6s%s' % (model, hn, ln, marker))
    for table, ln in sorted(lc.items()):
        if table not in seen_tables and ln:
            print('  %-38s hosted=ABSENT local=%-6s   <-- LOCAL-ONLY ROWS'
                  % (table, ln))

    def dump_fields(model):
        return [o['fields'] for o in dump.get(model, [])]

    print()
    print('== B. USERS (username, role, is_active) ==')
    h_users = sorted((f['username'], f.get('role'), f['is_active'])
                     for f in dump_fields('core.user'))
    l_users = sorted(con.execute(
        'select username, role, is_active from core_user').fetchall())
    print('  hosted:', h_users)
    print('  local :', [(u, r, bool(a)) for u, r, a in l_users])

    print()
    print('== C. PARTNERS: name-set diff + per-field disagreement on shared names ==')
    h_p = {f['name']: f for f in dump_fields('core.partner')}
    l_p = {}
    cur = con.execute('select name, partner_type, gst_registered, tds_basis,'
                      ' state_code, gstin, partner_code from core_partner')
    cols = [d[0] for d in cur.description]
    for row in cur.fetchall():
        l_p[row[0]] = dict(zip(cols, row))
    only_h = sorted(set(h_p) - set(l_p))
    only_l = sorted(set(l_p) - set(h_p))
    print('  hosted partners=%d local partners=%d shared=%d'
          % (len(h_p), len(l_p), len(set(h_p) & set(l_p))))
    print('  hosted-only (%d): %s' % (len(only_h), only_h))
    print('  local-only  (%d): %s' % (len(only_l), only_l))
    diffs = []
    for name in sorted(set(h_p) & set(l_p)):
        h, l = h_p[name], l_p[name]
        for field in ('partner_type', 'gst_registered', 'tds_basis',
                      'state_code', 'partner_code'):
            hv, lv = h.get(field), l.get(field)
            if field == 'gst_registered':
                lv = bool(lv)
            if hv != lv:
                diffs.append((name, field, hv, lv))
        if (h.get('gstin') or '') != (l.get('gstin') or ''):
            diffs.append((name, 'gstin', mask_gstin(h.get('gstin')),
                          mask_gstin(l.get('gstin'))))
    print('  per-field disagreements on shared names: %d' % len(diffs))
    for d in diffs:
        print('    %s | %s: hosted=%r local=%r' % d)

    print()
    print('== D. INSURERS + ALIASES ==')
    h_i = sorted(f['canonical_name'] for f in dump_fields('core.insurer'))
    l_i = sorted(r[0] for r in con.execute(
        'select canonical_name from core_insurer'))
    print('  hosted insurers (%d): %s' % (len(h_i), h_i))
    print('  local  insurers (%d): %s' % (len(l_i), l_i))
    print('  hosted-only: %s' % sorted(set(h_i) - set(l_i)))
    print('  local-only : %s' % sorted(set(l_i) - set(h_i)))
    # provenance of hosted-only canonical rows: creation stamp + the audit
    # actor, from the dump itself
    h_users = {o['pk']: o['fields']['username']
               for o in dump.get('core.user', [])}
    h_ins_pk = {o['fields']['canonical_name']: o['pk']
                for o in dump.get('core.insurer', [])}
    created_actor = {}
    for o in dump.get('core.auditlog', []):
        f = o['fields']
        if f.get('action') == 'insurer_created':
            created_actor[str(f.get('entity_id'))] = h_users.get(f.get('actor'))
    for name in sorted(set(h_i) - set(l_i)):
        pk = h_ins_pk[name]
        created = next(o['fields'].get('created_at')
                       for o in dump['core.insurer'] if o['pk'] == pk)
        print('    hosted-only %r: pk=%s created_at=%s audit_actor=%s'
              % (name, pk, created, created_actor.get(str(pk))))
    for model, table in (
            ('core.insureralias', 'core_insureralias'),
            ('core.partneralias', 'core_partneralias')):
        h_a = sorted(f['raw_name'] for f in dump_fields(model))
        l_a = sorted(r[0] for r in con.execute(
            'select raw_name from %s' % table))
        print('  %s: hosted=%d local=%d | hosted-only=%s | local-only=%s'
              % (model, len(h_a), len(l_a),
                 sorted(set(h_a) - set(l_a)), sorted(set(l_a) - set(h_a))))

    print()
    print('== E. GRID VERSIONS / DIMENSIONS / MEMBERSHIP / RULES ==')
    def version_tuples(fields_list):
        return sorted((f.get('product'), f.get('partner_slab'), f.get('status'),
                       str(f.get('effective_month')), f.get('source_ref'))
                      for f in fields_list)
    h_v = version_tuples(dump_fields('core.rategridversion'))
    l_cur = con.execute('select product, partner_slab_id, status,'
                        ' effective_month, source_ref from core_rategridversion')
    l_v = sorted((p, k, s, str(e), sr) for p, k, s, e, sr in l_cur.fetchall())
    print('  hosted versions=%d local versions=%d' % (len(h_v), len(l_v)))
    print('  hosted-only versions: %s' % [t for t in h_v if t not in l_v])
    print('  local-only  versions: %s' % [t for t in l_v if t not in h_v])
    h_dim = sorted((f.get('product'), f.get('name'), f.get('match_kind'))
                   for f in dump_fields('core.ratedimension'))
    l_dim = sorted(con.execute(
        'select product, name, match_kind from core_ratedimension').fetchall())
    print('  dimension catalog: hosted=%d local=%d' % (len(h_dim), len(l_dim)))
    print('    hosted-only dims: %s' % [t for t in h_dim if t not in l_dim])
    print('    local-only  dims: %s' % [t for t in l_dim if t not in h_dim])
    h_tab = {o['pk']: '%s/%s/%s' % (o['fields'].get('product'),
                                    o['fields'].get('name'),
                                    o['fields'].get('effective_month'))
             for o in dump.get('core.membershiptable', [])}
    h_mem_pairs = {(h_tab.get(o['fields'].get('table')),
                    o['fields'].get('source_key'),
                    o['fields'].get('member_value'))
                   for o in dump.get('core.membershipentry', [])}
    l_mem_pairs = {(t, sk, mv) for t, sk, mv in con.execute(
        "select mt.product || '/' || mt.name || '/' || mt.effective_month,"
        ' me.source_key, me.member_value from core_membershipentry me'
        ' join core_membershiptable mt on mt.id = me.table_id')}
    print('  membership entries (table, source_key, member): hosted=%d '
          'local=%d (diff=%+d)'
          % (len(h_mem_pairs), len(l_mem_pairs),
             len(l_mem_pairs) - len(h_mem_pairs)))
    print('    local-only pairs : %s' % sorted(l_mem_pairs - h_mem_pairs))
    print('    hosted-only pairs: %s' % sorted(h_mem_pairs - l_mem_pairs))
    h_cells = len(dump.get('core.rategridcell', []))
    l_cells = con.execute('select count(*) from core_rategridcell').fetchone()[0]
    print('  grid cells: hosted=%d local=%d' % (h_cells, l_cells))

    print()
    print('== E2. ACTIVE-VERSION CELL PARITY (the money-state check) ==')
    # A version is identified by its (product, partner_slab, status,
    # effective_month, source_ref) tuple; cells compare as sorted
    # (coords_json, rate, basis) sets per ACTIVE version.
    h_ver = {o['pk']: o['fields'] for o in dump.get('core.rategridversion', [])}
    h_active = {pk: f for pk, f in h_ver.items() if f.get('status') == 'ACTIVE'}
    l_active = {row[0]: row[1:] for row in con.execute(
        'select id, product, partner_slab_id, effective_month, source_ref'
        " from core_rategridversion where status='ACTIVE'")}
    print('  ACTIVE versions: hosted=%d local=%d'
          % (len(h_active), len(l_active)))
    # Canonical comparison: key_signature is the flattened sorted coord
    # string RENDERED IDENTICALLY by both sides; rate compares as a
    # normalised Decimal VALUE (the dump prints trailing zeros).
    def l_cellset(vid):
        rows = con.execute(
            'select key_signature, rate, basis, is_archived'
            ' from core_rategridcell where version_id=?', (vid,)).fetchall()
        return sorted((ks, str(Decimal(str(r)).normalize()), b, bool(a))
                      for ks, r, b, a in rows)
    h_cells_by_ver = {}
    for o in dump.get('core.rategridcell', []):
        f = o['fields']
        h_cells_by_ver.setdefault(f.get('version'), []).append(
            (f.get('key_signature'),
             str(Decimal(str(f.get('rate'))).normalize()),
             f.get('basis'), bool(f.get('is_archived'))))
    matches = mismatches = 0
    for h_pk, hf in sorted(h_active.items()):
        key = (hf['product'], hf.get('partner_slab'),
               str(hf['effective_month']), hf.get('source_ref'))
        l_match = [vid for vid, (p, s, e, sr) in l_active.items()
                   if (p, s, str(e), sr) == key]
        if not l_match:
            print('  ACTIVE hosted version %s has NO local ACTIVE twin' % (key,))
            mismatches += 1
            continue
        h_set = sorted(h_cells_by_ver.get(h_pk, []))
        l_set = l_cellset(l_match[0])
        if h_set == l_set:
            matches += 1
        else:
            mismatches += 1
            only_h = [t for t in h_set if t not in l_set]
            only_l = [t for t in l_set if t not in h_set]
            print('  CELL MISMATCH %s: hosted=%d local=%d cells;'
                  ' hosted-only=%s local-only=%s'
                  % (key, len(h_set), len(l_set), only_h[:4], only_l[:4]))
    for vid, (p, s, e, sr) in sorted(l_active.items()):
        key = (p, s, str(e), sr)
        if not any((hf['product'], hf.get('partner_slab'), str(hf['effective_month']),
                    hf.get('source_ref')) == key for hf in h_active.values()):
            print('  ACTIVE local version %s has NO hosted ACTIVE twin' % (key,))
            mismatches += 1
    print('  ACTIVE version cell parity: %d identical, %d mismatched'
          % (matches, mismatches))
    h_by_status = Counter(h_ver.get(o['fields'].get('version'), {}).get('status')
                          for o in dump.get('core.rategridcell', []))
    l_by_status = dict(con.execute(
        'select v.status, count(*) from core_rategridcell c'
        ' join core_rategridversion v on v.id = c.version_id'
        ' group by v.status'))
    print('  cells by version status: hosted=%s local=%s'
          % (dict(h_by_status), l_by_status))

    print()
    print('== F. SLAB ASSIGNMENTS (field-level on shared partners) ==')
    h_partner_name = {o['pk']: o['fields']['name']
                      for o in dump.get('core.partner', [])}
    h_slabs = sorted((h_partner_name.get(f.get('partner')),
                      f.get('slab'), str(f.get('effective_month')))
                     for f in dump_fields('core.partnerslabassignment'))
    l_slabs = sorted((n, s, str(e)) for n, s, e in con.execute(
        'select p.name, a.slab_id, a.effective_month'
        ' from core_partnerslabassignment a'
        ' join core_partner p on p.id = a.partner_id'))
    print('  hosted=%d local=%d' % (len(h_slabs), len(l_slabs)))
    print('  hosted-only assignments: %s'
          % [t for t in h_slabs if t not in l_slabs])
    print('  local-only  assignments: %s'
          % [t for t in l_slabs if t not in h_slabs])
    h_slab_rows = sorted((o['pk'], o['fields'].get('code'))
                         for o in dump.get('core.partnerslab', []))
    l_slab_rows = sorted(con.execute('select id, code from core_partnerslab'))
    print('  slab catalogue: hosted=%s local=%s'
          % (h_slab_rows, [tuple(r) for r in l_slab_rows]))

    print()
    print('== G. CONFIG ROWS (calc / recon / document) ==')
    for model, table in (
            ('core.calcconfig', 'core_calcconfig'),
            ('core.reconconfig', 'core_reconconfig'),
            ('core.documentconfig', 'core_documentconfig')):
        cols_row = con.execute('select * from %s limit 1' % table)
        names = [d[0] for d in cols_row.description]
        sel = [c for c in ('key', 'qualifier', 'value', 'effective_month',
                           'is_archived') if c in names]
        h_rows = sorted(tuple(str(f.get(c, '')) for c in sel)
                        for f in dump_fields(model))
        l_rows = sorted(tuple(str(bool(v)) if sel[i] == 'is_archived'
                              else str(v)
                              for i, v in enumerate(row))
                        for row in con.execute(
                            'select %s from %s' % (', '.join(sel), table)))
        print('  %s (%s): hosted=%d local=%d' % (model, sel, len(h_rows),
                                                 len(l_rows)))
        print('    hosted rows: %s' % h_rows)
        print('    local  rows: %s' % l_rows)

    print()
    print('== H. INGESTION BATCHES + POLICIES + MONEY-BEARING TABLES ==')
    h_b = sorted((o['pk'], f.get('cycle_month'), f.get('status'),
                  f.get('original_filename'))
                 for o, f in ((o, o['fields'])
                              for o in dump.get('core.ingestionbatch', [])))
    l_b = sorted(con.execute(
        'select id, cycle_month, status, original_filename'
        ' from core_ingestionbatch').fetchall())
    print('  hosted batches: %s' % h_b)
    print('  local  batches: %s' % [(i, str(c), s, f) for i, c, s, f in l_b])
    h_rows_status = Counter(f.get('status')
                            for f in dump_fields('core.ingestionrow'))
    l_rows_status = dict(con.execute(
        'select status, count(*) from core_ingestionrow group by status'))
    print('  ingestion rows by status: hosted=%s local=%s'
          % (dict(h_rows_status), l_rows_status))
    for model, table in (('core.policy', 'core_policy'),
                         ('core.commissionrecord', 'core_commissionrecord'),
                         ('core.commissionhold', 'core_commissionhold'),
                         ('core.payoutbatch', 'core_payoutbatch'),
                         ('core.document', 'core_document'),
                         ('core.motorbasisrule', 'core_motorbasisrule'),
                         ('core.reconconfig', 'core_reconconfig'),
                         ('core.auditlog', 'core_auditlog')):
        hn = len(dump.get(model, []))
        ln = con.execute('select count(*) from %s' % table).fetchone()[0]
        print('  %-28s hosted=%-6d local=%-6d' % (model, hn, ln))
    h_pol_cycle = Counter(
        (f.get('product'),) for f in dump_fields('core.policy'))
    print('  hosted policies by product: %s'
          % {k[0]: v for k, v in sorted(h_pol_cycle.items())})

    print()
    print('== I. HOSTED BATCH-6 NAME RESOLUTION vs the dump masters ==')
    ins_keys = {o['fields']['normalized_key']
                for o in dump.get('core.insurer', [])}
    alias_keys = {o['fields']['normalized_key']
                  for o in dump.get('core.insureralias', [])}
    held_raw = Counter(o['fields'].get('insurer_raw') or ''
                       for o in dump.get('core.ingestionrow', [])
                       if o['fields'].get('status') == 'HELD')
    unresolved = {r: n for r, n in held_raw.items()
                  if r and normalize_name(r) not in ins_keys | alias_keys}
    print('  HELD rows: distinct insurer_raw=%d; UNRESOLVED vs the dump '
          'master = %d spellings / %d rows'
          % (len(held_raw), len(unresolved), sum(unresolved.values())))

    con.close()
    print()
    print('PROBE DONE. Hosted side = the dump file AS OF its capture moment;')
    print('drift since then requires a fresh dump to rule out.')


if __name__ == '__main__':
    main()
