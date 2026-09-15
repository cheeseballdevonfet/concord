"""DOES CONCORD PAY WHAT FINANCE'S OWN SHEET PAYS? Record by record.

WHY (s109 follow-on 10). A formula that is right on test fixtures is worth
nothing to the client unless every figure it produces on THEIR data agrees
with the payout sheet finance built by hand - or the difference is named
and explained. The full-cycle comparison was run once, by hand, on
2026-08-26 when 58 records were priced; 168 are priced now and motor was
never compared. This makes the comparison a repeatable, read-only tool.

WHAT IT COMPARES. Finance's July master payout sheet carries, per policy,
its own referral rate, gross referral fee, GST, referral fee payable, TDS %,
TDS and net payable (the dotted column set 'Referal rates.' ...
'NET PAYABLE (INCL- OF GST).'; the undotted set is read when the dotted one
is blank). For every policy number on the sheet it finds Concord's
commission record (keyed on the NORMALISED policy number) and classifies:

  MATCH            priced by both; rate and every money figure agree
                   (her unrounded figures rounded ROUND_HALF_UP to paise,
                   D-06; a difference of at most 0.01 on a figure is
                   rounding composition and still a match)
  RATE_DIFFERS     priced by both at different rates
  MONEY_DIFFERS    same rate, a money figure differs by more than 0.01
  CONCORD_HOLDS    she priced it; Concord holds it (the hold reason shown)
  BOTH_PAY_ZERO    she pays nothing (rate or net 0) and Concord holds it -
                   neither pays; a hold here is a review, not a gap
  RATE_ONLY_MATCH  Concord priced it; she wrote the rate but left the money
                   columns blank - and the rates agree
  RATE_ONLY_DIFFERS  the same, and the rates differ
  SHEET_BLANK      Concord priced it; her rate and figures are all blank
  BOTH_UNPRICED    neither priced it
  NOT_IN_CONCORD   on her sheet, no Concord policy (e.g. held at staging)
  NOT_ON_SHEET     a Concord record for the cycle her sheet does not carry

READ-ONLY. It reads the sheet and the database and writes only --csv.
By default it copies the local database to a throwaway file first and
reads THAT (seam (c) discipline); --live reads DATABASE_URL / the local
file directly.

USAGE:
    .venv\\Scripts\\python scripts\\sheet_oracle.py --cycle 2026-07 --csv out.csv
    .venv\\Scripts\\python scripts\\sheet_oracle.py --cycle 2026-07 --show MONEY_DIFFERS
Exit 0 always (it is a measurement, not a gate); the summary is the result.
"""
import argparse
import csv
import os
import sqlite3
import sys
import tempfile
from collections import Counter, OrderedDict
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SHEET = (ROOT / 'client_data'
                 / 'Master payout July __to be shared for Tanish.xlsx')

MATCH = 'MATCH'
RATE_DIFFERS = 'RATE_DIFFERS'
MONEY_DIFFERS = 'MONEY_DIFFERS'
CONCORD_HOLDS = 'CONCORD_HOLDS'
BOTH_PAY_ZERO = 'BOTH_PAY_ZERO'
RATE_ONLY_MATCH = 'RATE_ONLY_MATCH'
RATE_ONLY_DIFFERS = 'RATE_ONLY_DIFFERS'
SHEET_BLANK = 'SHEET_BLANK'
BOTH_UNPRICED = 'BOTH_UNPRICED'
NOT_IN_CONCORD = 'NOT_IN_CONCORD'
NOT_ON_SHEET = 'NOT_ON_SHEET'
VERDICTS = (MATCH, RATE_DIFFERS, MONEY_DIFFERS, RATE_ONLY_MATCH,
            RATE_ONLY_DIFFERS, BOTH_PAY_ZERO, CONCORD_HOLDS, SHEET_BLANK,
            BOTH_UNPRICED, NOT_IN_CONCORD, NOT_ON_SHEET)

PAISE = Decimal('0.01')
TOLERANCE = Decimal('0.01')

# The two figure sets on finance's sheet, by header text. The dotted set is
# her final one; the undotted set is read only when the dotted one is blank.
DOTTED = OrderedDict([
    ('rate', 'Referal rates.'),
    ('gross', 'Gross Referral fee.'),
    ('gst', 'GST.'),
    ('fee', 'Referral fee Payable.'),
    ('tds_pct', 'TDS %.'),
    ('tds', 'TDS.'),
    ('net', 'NET PAYABLE (INCL- OF GST).'),
])
UNDOTTED_START = 'REFERRAL PAYOUT RATE ON NET PREMIUM'
UNDOTTED_KEYS = ('rate', 'gross', 'gst', 'fee', 'tds_pct', 'tds', 'net')


def _dec(value):
    if value is None:
        return None
    if isinstance(value, str):
        value = value.strip().replace(',', '')
        if value in ('', '-', 'NA', 'N/A'):
            return None
    try:
        return Decimal(str(value))
    except (InvalidOperation, ValueError):
        return None


def _paise(value):
    return None if value is None else value.quantize(PAISE, ROUND_HALF_UP)


def _rate_pct(value):
    """Her rate is a fraction (0.1); a value above 1 is already a percent."""
    if value is None:
        return None
    pct = value * 100 if value <= 1 else value
    return pct.quantize(Decimal('0.0001'), ROUND_HALF_UP)


def read_sheet(path):
    import openpyxl
    from core.normalize import normalize_policy_no
    wb = openpyxl.load_workbook(path, data_only=True, read_only=True)
    ws = wb.worksheets[0]
    rows = ws.iter_rows(values_only=True)
    header = [str(h).strip() if h is not None else '' for h in next(rows)]
    idx = {h: i for i, h in enumerate(header) if h}
    dotted = {k: idx[h] for k, h in DOTTED.items()}
    start = header.index(UNDOTTED_START)
    undotted = {k: start + n for n, k in enumerate(UNDOTTED_KEYS)}
    out = []
    for line, row in enumerate(rows, start=2):
        raw_no = row[idx['Policy No.']] if idx.get('Policy No.') is not None else None
        key = normalize_policy_no(raw_no)
        if not key:
            continue
        figs = {k: _dec(row[i]) for k, i in dotted.items()}
        used = 'dotted'
        if all(figs[k] is None for k in ('rate', 'gross', 'net')):
            figs = {k: _dec(row[i]) for k, i in undotted.items()}
            used = 'undotted' if any(v is not None for v in figs.values()) \
                else 'blank'
        out.append({
            'line': line, 'key': key, 'raw_no': raw_no,
            'segment': row[idx['Segment']],
            'partner': row[idx['Partner Name Cleaned']],
            'insurer': row[idx['Company Name']],
            'plan_type': row[idx['Plan Type']],
            'lead_status': row[idx['Lead Status']],
            'set': used, **figs,
        })
    return out


def _fresh_copy():
    """A consistent copy of the local sqlite database in a temp dir."""
    src = ROOT / 'backend' / 'db.sqlite3'
    tmp = Path(tempfile.mkdtemp(prefix='concord-oracle-')) / 'db.sqlite3'
    s = sqlite3.connect(str(src))
    d = sqlite3.connect(str(tmp))
    with d:
        s.backup(d)
    s.close()
    d.close()
    return tmp


def concord_records(cycle):
    from core import models
    from core.normalize import normalize_policy_no
    return {
        normalize_policy_no(r.policy.policy_no): r
        for r in (models.CommissionRecord.objects
                  .filter(policy__ingestion_batch__cycle_month=cycle)
                  .select_related('policy', 'policy__partner'))
    }


def classify(sheet_row, record):
    from core import models
    priced_statuses = set(models.MONEY_REQUIRED_STATUSES)
    her_priced = sheet_row is not None and (
        sheet_row['net'] is not None or sheet_row['gross'] is not None)
    her_rate_only = (sheet_row is not None and not her_priced
                     and sheet_row['rate'] is not None)
    we_priced = (record is not None and record.status in priced_statuses
                 and record.net_payable is not None)
    if record is None:
        return NOT_IN_CONCORD, {}
    if sheet_row is None:
        return NOT_ON_SHEET, {}
    her_zero = sheet_row is not None and (
        (sheet_row['net'] is not None and sheet_row['net'] == 0)
        or (sheet_row['net'] is None and sheet_row['rate'] is not None
            and sheet_row['rate'] == 0))
    if not we_priced and her_zero:
        return BOTH_PAY_ZERO, {}
    if not her_priced and not we_priced:
        return (CONCORD_HOLDS if her_rate_only else BOTH_UNPRICED), {}
    if her_priced and not we_priced:
        return CONCORD_HOLDS, {}
    her_rate = _rate_pct(sheet_row['rate'])
    our_rate = (record.rate_used.quantize(Decimal('0.0001'), ROUND_HALF_UP)
                if record.rate_used is not None else None)
    if we_priced and not her_priced:
        if her_rate is None:
            return SHEET_BLANK, {}
        if her_rate == our_rate:
            return RATE_ONLY_MATCH, {}
        return RATE_ONLY_DIFFERS, {'rate': (her_rate, our_rate)}
    deltas = {}
    if her_rate is not None and our_rate is not None and her_rate != our_rate:
        deltas['rate'] = (her_rate, our_rate)
    for key, ours in (('gross', record.gross_referral),
                      ('gst', record.gst_amount),
                      ('fee', record.final_referral),
                      ('tds', record.tds_amount),
                      ('net', record.net_payable)):
        hers = _paise(sheet_row[key])
        if hers is None or ours is None:
            continue
        if abs(hers - ours) > TOLERANCE:
            deltas[key] = (hers, ours)
    if 'rate' in deltas:
        return RATE_DIFFERS, deltas
    if deltas:
        return MONEY_DIFFERS, deltas
    return MATCH, {}


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument('--sheet', default=str(DEFAULT_SHEET))
    ap.add_argument('--cycle', required=True, help='YYYY-MM')
    ap.add_argument('--csv', help='Write every row here (keep it OUTSIDE the repo).')
    ap.add_argument('--show', action='append', default=[],
                    help='Print the rows of this verdict (repeatable).')
    ap.add_argument('--live', action='store_true',
                    help='Read DATABASE_URL / the local file directly, no copy.')
    opts = ap.parse_args()

    if not opts.live and not os.environ.get('DATABASE_URL'):
        copy = _fresh_copy()
        os.environ['DATABASE_URL'] = 'sqlite:///' + copy.as_posix()
        os.environ.setdefault('CONCORD_SECRET_KEY', 'sheet-oracle-throwaway')
        print('DB      : fresh copy of backend/db.sqlite3 -> %s' % copy)
    else:
        os.environ.setdefault('CONCORD_SECRET_KEY', 'sheet-oracle-throwaway')
        print('DB      : %s' % ('DATABASE_URL' if os.environ.get('DATABASE_URL')
                                 else 'backend/db.sqlite3 (live file)'))
    sys.path.insert(0, str(ROOT / 'backend'))
    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'concord.settings')
    import django
    django.setup()
    from datetime import date

    year, month = (int(p) for p in opts.cycle.split('-'))
    cycle = date(year, month, 1)
    sheet = read_sheet(opts.sheet)
    records = concord_records(cycle)
    print('SHEET   : %s (%d policy rows)' % (Path(opts.sheet).name, len(sheet)))
    print('CONCORD : %d commission records for %s' % (len(records), opts.cycle))

    results = []
    seen = set()
    for row in sheet:
        rec = records.get(row['key'])
        verdict, deltas = classify(row, rec)
        seen.add(row['key'])
        results.append((verdict, row, rec, deltas))
    for key, rec in records.items():
        if key not in seen:
            results.append((NOT_ON_SHEET, None, rec, {}))

    counts = Counter(v for v, _, _, _ in results)
    print('')
    for v in VERDICTS:
        print('  %-15s %4d' % (v, counts.get(v, 0)))
    priced_both = counts[MATCH] + counts[RATE_DIFFERS] + counts[MONEY_DIFFERS]
    print('')
    print('PRICED BY BOTH: %d; MATCH %d (%s)' % (
        priced_both, counts[MATCH],
        ('%.1f%%' % (100.0 * counts[MATCH] / priced_both)) if priced_both
        else 'n/a'))
    rate_only = counts[RATE_ONLY_MATCH] + counts[RATE_ONLY_DIFFERS]
    print('RATE ONLY (her money blank): %d; rate agrees %d'
          % (rate_only, counts[RATE_ONLY_MATCH]))
    her_net = sum((_paise(r['net']) or Decimal('0')) for v, r, rec, _ in results
                  if v in (MATCH, RATE_DIFFERS, MONEY_DIFFERS))
    our_net = sum((rec.net_payable or Decimal('0')) for v, r, rec, _ in results
                  if v in (MATCH, RATE_DIFFERS, MONEY_DIFFERS))
    print('NET ON THOSE  : sheet %s | concord %s | difference %s'
          % (her_net, our_net, our_net - her_net))

    for v, row, rec, deltas in results:
        if v not in opts.show:
            continue
        pol = row['raw_no'] if row else rec.policy.policy_no
        who = (row['partner'] if row else rec.policy.partner.name
               if rec.policy.partner_id else '')
        detail = '; '.join('%s sheet %s vs concord %s' % (k, a, b)
                           for k, (a, b) in deltas.items())
        hold = ''
        if rec is not None and rec.status not in ('CALCULATED', 'APPROVED'):
            hold = '[%s %s] %s' % (rec.status, rec.hold_category or '',
                                   (rec.hold_reason or '')[:160])
        print('%-15s %-28s %-30s %s %s' % (v, pol, str(who)[:30], detail, hold))

    if opts.csv:
        with open(opts.csv, 'w', newline='', encoding='utf-8') as fh:
            w = csv.writer(fh)
            w.writerow(['verdict', 'sheet_line', 'policy_no', 'partner',
                        'insurer', 'segment', 'sheet_set', 'concord_status',
                        'hold_category', 'hold_reason', 'sheet_rate_pct',
                        'concord_rate', 'sheet_net', 'concord_net', 'deltas'])
            for v, row, rec, deltas in results:
                w.writerow([
                    v, row['line'] if row else '',
                    row['raw_no'] if row else rec.policy.policy_no,
                    row['partner'] if row else (rec.policy.partner.name
                                                if rec.policy.partner_id else ''),
                    row['insurer'] if row else rec.policy.insurer,
                    row['segment'] if row else rec.policy.product,
                    row['set'] if row else '',
                    rec.status if rec else '', rec.hold_category if rec else '',
                    (rec.hold_reason or '') if rec else '',
                    _rate_pct(row['rate']) if row else '',
                    rec.rate_used if rec else '',
                    _paise(row['net']) if row else '',
                    rec.net_payable if rec else '',
                    '; '.join('%s %s->%s' % (k, a, b)
                              for k, (a, b) in deltas.items())])
        print('CSV     : %s' % opts.csv)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
