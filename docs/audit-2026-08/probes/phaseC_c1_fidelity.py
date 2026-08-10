"""Phase C probe C1: file -> staged-row fidelity, re-parsed INDEPENDENTLY.

Re-parses client_data/'concord testing data june.xlsx' with openpyxl
directly (none of core.ingestion's parsing code is imported) and compares
every parsed field of every row against the staged IngestionRows of batch 7
(the live June staging) and batch 6, read over sqlite mode=ro. Also
compares the staged `raw` provenance JSON against the file's own cells,
checks the DB SourceTemplate against the probe's own copy of the tracked
map, and proves the row-count arithmetic (sheet rows vs staged rows vs the
repeated header block).

READ-ONLY: opens the workbook read_only and the DB with mode=ro; writes
nothing anywhere.

Usage:  .venv\\Scripts\\python docs/audit-2026-08/probes/phaseC_c1_fidelity.py
"""
import hashlib
import json
import sqlite3
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path

import openpyxl

ROOT = Path(__file__).resolve().parents[3]
XLSX = ROOT / "client_data" / "concord testing data june.xlsx"
DB = "file:%s?mode=ro" % (ROOT / "backend" / "db.sqlite3").as_posix()

# The tracked map (a deliberate COPY of source_templates.HYBRID_HEADERS so
# this probe stands alone; step 5 cross-checks it against the DB template).
MAP = {
    'policy_no': 'policy_no', 'product': 'Segment', 'plan_type': 'Plan Type',
    'insurer': 'Company Names', 'partner': 'partner',
    'net_premium': 'net_premium', 'sum_insured': 'Sum Assured',
    'issue_date': 'Policy Issue Date', 'vehicle_type': 'Vehicle Type',
    'ppt': 'PPT', 'type_of_policy': 'Type Of Policy',
    'plan_sub_type': 'Plan Sub Type', 'plan_name': 'Plan Name',
    'od_amount': 'OD', 'tp_amount': 'TP', 'gst_amount': 'GST',
    'login_date': 'Login Date', 'ncb': 'NCB', 'pt': 'PT',
    'lead_status': 'Lead Status', 'vehicle_no': 'Vehicle No',
    'vehicle_make_model': 'Vehicle Make/Model', 'fuel_type': 'Fuel Type',
}
ATTR_FIELDS = ('type_of_policy', 'plan_sub_type', 'plan_name', 'vehicle_no',
               'vehicle_make_model', 'fuel_type')

# Independent product mapping (ProductLine values + the three finance
# overrides, re-typed here from the finance record, not imported).
PRODUCTS = {'health': 'HEALTH', 'motor': 'MOTOR', 'life': 'LIFE',
            'sme': 'SME', 'travel': 'TRAVEL',
            'health-travel': 'TRAVEL', 'health - travel': 'TRAVEL',
            'health-pa': 'TRAVEL'}

DATE_FMTS = ('%Y-%m-%d', '%d-%m-%Y', '%d/%m/%Y', '%d.%m.%Y',
             '%Y-%m-%d %H:%M:%S', '%Y/%m/%d')


def norm_ws(s):
    return ' '.join(str(s).split())


def cell_str(v):
    if v is None:
        return ''
    if isinstance(v, bool):
        return str(v)
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    return str(v)


def dec(v):
    if v is None or isinstance(v, bool):
        return None
    if isinstance(v, (int, float, Decimal)):
        try:
            return Decimal(str(v))
        except (InvalidOperation, ValueError):
            return None
    s = str(v).strip().replace(',', '').replace('INR', '')
    s = s.replace(chr(0x20b9), '').strip()
    if not s:
        return None
    try:
        return Decimal(s)
    except (InvalidOperation, ValueError):
        return None


def as_date(v):
    if v is None or v == '':
        return None
    if isinstance(v, datetime):
        return v.date()
    if isinstance(v, date):
        return v
    for f in DATE_FMTS:
        try:
            return datetime.strptime(str(v).strip(), f).date()
        except ValueError:
            continue
    return None


def as_int(v):
    d = dec(v)
    if d is None or d < 0 or d != d.to_integral_value():
        return None
    return int(d)


def parse_row(r, idx):
    """Independent parse of one sheet row -> canonical field dict."""

    def g(canon):
        i = idx.get(MAP[canon])
        return r[i] if i is not None and i < len(r) else None

    attrs = {}
    for k in ATTR_FIELDS:
        v = cell_str(g(k)).strip()
        if v:
            attrs[k] = v
    seg = norm_ws(cell_str(g('product')).strip()).lower()
    return dict(
        policy_no=cell_str(g('policy_no')).strip(),
        product=PRODUCTS.get(seg, ''),
        segment='', plan_type=cell_str(g('plan_type')).strip(),
        insurer_raw=cell_str(g('insurer')).strip(),
        partner_raw=cell_str(g('partner')).strip(),
        net_premium=dec(g('net_premium')),
        sum_insured=dec(g('sum_insured')),
        issue_date=as_date(g('issue_date')),
        vehicle_type=norm_ws(cell_str(g('vehicle_type')).strip()).upper(),
        ppt=as_int(g('ppt')),
        od_amount=dec(g('od_amount')), tp_amount=dec(g('tp_amount')),
        gst_amount=dec(g('gst_amount')),
        customer_name='',                      # deliberately unmapped (PII)
        login_date=as_date(g('login_date')),
        ncb=cell_str(g('ncb')).strip()[:50], pt=as_int(g('pt')),
        lead_status=cell_str(g('lead_status')).strip()[:100],
        remark='', product_attributes=attrs)


def main():
    print('== C1: independent file re-parse vs staged rows ==')
    md5 = hashlib.md5(XLSX.read_bytes()).hexdigest()
    print('file md5: %s (pin 455ba104337bd797d5261c0db39617b6, match=%s)'
          % (md5, md5 == '455ba104337bd797d5261c0db39617b6'))

    wb = openpyxl.load_workbook(XLSX, read_only=True, data_only=True)
    ws = wb.worksheets[0]
    print('sheets: %s; using %r' % (wb.sheetnames, ws.title))
    rows = list(ws.iter_rows(values_only=True))
    wb.close()
    print('total sheet rows: %d' % len(rows))

    header_raw = list(rows[0])
    header = [('' if c is None else str(c).strip()) for c in header_raw]
    nbsp = [repr(c) for c in header_raw
            if isinstance(c, str) and c != c.strip()]
    print('headers needing strip (repr): %s' % nbsp)
    idx = {}
    dupes = []
    for i, lbl in enumerate(header):
        if not lbl:
            continue
        if lbl in idx:
            dupes.append(lbl)
        else:
            idx[lbl] = i
    print('duplicate header labels: %s' % (sorted(set(dupes)) or 'none'))
    missing = [c for c, lbl in MAP.items() if lbl not in idx]
    print('mapped labels missing from header: %s' % (missing or 'none'))

    # The repeated header block: a row beyond row 1 whose cells are header
    # LABELS. The second block re-spells them ('Policy No.', 'Customer
    # Name', 'Company Name'), so match on those spellings anywhere in the
    # row rather than assuming column A repeats 'policy_no' (in this file
    # column A is 'Segment' in BOTH blocks).
    LABELS = {'policy_no', 'Policy No.', 'Customer Name', 'Company Name',
              'Company Names', 'Partner Name'}
    second_headers = [n for n, r in enumerate(rows[1:], start=2)
                      if r and sum(1 for c in r
                                   if cell_str(c).strip() in LABELS) >= 2]
    print('repeated header block at sheet row(s): %s' % second_headers)
    for n in second_headers:
        r = rows[n - 1]
        print('  row %d col B=%r col AA=%r' % (n, r[1], r[26]))

    empties = [n for n, r in enumerate(rows[1:], start=2)
               if all(c is None or str(c).strip() == '' for c in r)]
    data_rows = {}
    for n, r in enumerate(rows[1:], start=2):
        if n in empties:
            continue
        data_rows[n] = r
    print('non-empty rows after header: %d; fully-empty skipped: %d (%s)'
          % (len(data_rows), len(empties), empties or '-'))

    con = sqlite3.connect(DB, uri=True)
    con.row_factory = sqlite3.Row
    cur = con.cursor()

    # DB template vs the probe's copy of the tracked map.
    print('\n== SourceTemplate check ==')
    for t in cur.execute(
            "SELECT st.id, st.name, st.sheet_name, st.header_row_index, "
            "st.column_map FROM core_sourcetemplate st JOIN "
            "core_ingestionbatch b ON b.source_template_id=st.id "
            "WHERE b.id IN (6,7) GROUP BY st.id"):
        cmap = json.loads(t['column_map'])
        print('template %d %r sheet=%r hdr_idx=%d map==probe-copy: %s'
              % (t['id'], t['name'], t['sheet_name'],
                 t['header_row_index'], cmap == MAP))
        if cmap != MAP:
            for k in sorted(set(cmap) | set(MAP)):
                if cmap.get(k) != MAP.get(k):
                    print('   DIFF %r: db=%r probe=%r'
                          % (k, cmap.get(k), MAP.get(k)))

    fieldnames = ['policy_no', 'product', 'segment', 'plan_type',
                  'insurer_raw', 'partner_raw', 'net_premium', 'sum_insured',
                  'issue_date', 'vehicle_type', 'ppt', 'od_amount',
                  'tp_amount', 'gst_amount', 'customer_name', 'login_date',
                  'ncb', 'pt', 'lead_status', 'remark', 'product_attributes']

    for batch_id in (7, 6):
        print('\n== batch %d: staged vs independent parse ==' % batch_id)
        staged = {}
        for row in cur.execute(
                "SELECT * FROM core_ingestionrow WHERE batch_id=? "
                "ORDER BY source_row_number", (batch_id,)):
            staged[row['source_row_number']] = row
        print('staged rows: %d' % len(staged))
        only_file = sorted(set(data_rows) - set(staged))
        only_db = sorted(set(staged) - set(data_rows))
        print('rows only in file: %s; only in staging: %s'
              % (only_file or 'none', only_db or 'none'))

        mism = {f: 0 for f in fieldnames}
        raw_mism = 0
        examples = []
        for n in sorted(set(data_rows) & set(staged)):
            mine = parse_row(data_rows[n], idx)
            db = staged[n]
            for f in fieldnames:
                dv = db[f] if f != 'product_attributes' else json.loads(
                    db['product_attributes'] or '{}')
                mv = mine[f]
                if f in ('net_premium', 'sum_insured', 'od_amount',
                         'tp_amount', 'gst_amount'):
                    dvd = None if dv is None else Decimal(str(dv))
                    same = (dvd is None and mv is None) or (
                        dvd is not None and mv is not None and dvd == mv)
                elif f in ('issue_date', 'login_date'):
                    same = (str(dv or '') == (mv.isoformat() if mv else ''))
                elif f in ('ppt', 'pt'):
                    same = (dv is None and mv is None) or dv == mv
                else:
                    same = (dv or ('' if f != 'product_attributes' else {})) \
                        == mv
                if not same:
                    mism[f] += 1
                    if len(examples) < 25:
                        examples.append((n, f, dv, mv))
            # raw provenance: every stripped header label's cell survives
            raw = json.loads(db['raw'])
            r = data_rows[n]
            for i, lbl in enumerate(header):
                if not lbl or i >= len(r):
                    continue
                v = r[i]
                want = ('' if v is None else
                        v.isoformat() if isinstance(v, (datetime, date))
                        else v if isinstance(v, (str, bool, int, float))
                        else str(v))
                if raw.get(lbl) != want:
                    raw_mism += 1
                    if len(examples) < 25:
                        examples.append((n, 'raw:' + lbl, raw.get(lbl), want))
        total_m = sum(mism.values())
        print('field mismatches: %d across %d fields; raw-JSON '
              'mismatches: %d' % (total_m, sum(1 for v in mism.values()
                                               if v), raw_mism))
        for f, c in mism.items():
            if c:
                print('   %-18s %d' % (f, c))
        for e in examples:
            print('   row %s %s: db=%r mine=%r' % e)

        counts = {}
        for row in cur.execute(
                "SELECT status, COUNT(*) n FROM core_ingestionrow "
                "WHERE batch_id=? GROUP BY status", (batch_id,)):
            counts[row['status']] = row['n']
        print('status counts: %s' % counts)

    # batch 6 vs batch 7 parse identity (same file staged twice).
    print('\n== batch 6 vs batch 7: parsed fields identical? ==')
    b6 = {r['source_row_number']: r for r in cur.execute(
        "SELECT * FROM core_ingestionrow WHERE batch_id=6")}
    b7 = {r['source_row_number']: r for r in cur.execute(
        "SELECT * FROM core_ingestionrow WHERE batch_id=7")}
    print('same row numbers: %s' % (sorted(b6) == sorted(b7)))
    diff = 0
    for n in sorted(set(b6) & set(b7)):
        for f in fieldnames:
            if (b6[n][f] if f != 'product_attributes'
                    else json.loads(b6[n]['product_attributes'] or '{}')) != \
               (b7[n][f] if f != 'product_attributes'
                    else json.loads(b7[n]['product_attributes'] or '{}')):
                diff += 1
                if diff <= 10:
                    print('   row %d field %s: b6=%r b7=%r'
                          % (n, f, b6[n][f], b7[n][f]))
    print('parsed-field differences b6 vs b7: %d' % diff)
    con.close()


if __name__ == '__main__':
    main()
