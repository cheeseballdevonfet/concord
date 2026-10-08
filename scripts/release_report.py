r"""RELEASE REPORT - who meets the 50% release test, as of one month.
READ-ONLY: it measures and prints; it releases nothing and writes nothing
to the database.

THE RULE IT MEASURES (D-81, finance 2026-10-07): the 50% held on a
renewal-only partner is released when the partner's FRESH health business
is 30% of its TOTAL health business by net premium - over the quarter, or
over the financial year so far, whichever is met first. A fresh policy
counts only at a sum insured of 5,00,000 or more (D-77); a portability case
and a Top Up count as fresh (D-36, D-78). One source: core.partner_period.

WHAT IT SHOWS, per partner with health business in the year so far: total
and fresh premium for the quarter and for the year so far, each share, the
verdict and which period met it, and the money currently held for it.

The release ACT (paying the held half) is Finance's, on the Renewal holds
screen (core.hold_release). This prints the same measurement for every
partner and releases nothing.

USAGE:
    .venv\Scripts\python scripts\release_report.py --month 2026-07
    .venv\Scripts\python scripts\release_report.py --month 2026-07 --xlsx "<path>.xlsx"
    .\scripts\hosted_read.ps1 -Act release_report.py -ActArgs '--month','2026-07'
"""
import argparse
import os
import sys
from datetime import date

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'backend'))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'concord.settings')
if os.environ.get('DATABASE_URL') and not os.environ.get(
        'CONCORD_SECRET_KEY'):
    os.environ['CONCORD_SECRET_KEY'] = 'release-report-throwaway'

import django                                              # noqa: E402
django.setup()

from core import db_target, models, partner_period, payout_holds  # noqa: E402

HEAD = ('Partner', 'Quarter total', 'Quarter fresh', 'Quarter %',
        'Year total', 'Year fresh', 'Year %', 'Fresh under 5 lakh (year)',
        'Verdict', 'Met by', 'Held now (quarter)', 'Held now (year)')


def say(msg=''):
    print(msg, flush=True)


def _pct(value):
    return '' if value is None else '%s%%' % value


def rows_for(month):
    ytd = partner_period.year_to_date(month)
    partner_ids = sorted(set(
        models.Policy.objects.filter(
            product=payout_holds.HOLD_PRODUCT,
            ingestion_batch__cycle_month__in=list(ytd.months))
        .values_list('partner_id', flat=True)))
    names = dict(models.Partner.objects.filter(pk__in=partner_ids)
                 .values_list('pk', 'name'))
    out = []
    for pid in partner_ids:
        r = partner_period.assess_release(pid, month)
        verdict = {True: 'MEETS 30%', False: 'does not meet 30%',
                   None: 'cannot be tested'}[r.qualifies]
        met = {partner_period.PERIOD_QUARTER: 'the quarter',
               partner_period.PERIOD_YEAR_TO_DATE: 'the year so far',
               '': ''}[r.met_by]
        out.append((names.get(pid, '?'), r.quarter.total_premium,
                    r.quarter.fresh_premium,
                    _pct(r.quarter.ratio_by_premium), r.year.total_premium,
                    r.year.fresh_premium, _pct(r.year.ratio_by_premium),
                    r.year.below_floor_count, verdict, met,
                    r.quarter.held_amount, r.year.held_amount))
    out.sort(key=lambda row: (row[8] != 'MEETS 30%', row[0].lower()))
    return out


def main():
    ap = argparse.ArgumentParser(description='50% release report (read-only)')
    ap.add_argument('--month', required=True, help='YYYY-MM')
    ap.add_argument('--xlsx', default='', help='also write this workbook')
    opts = ap.parse_args()
    year, mon = (int(x) for x in opts.month.split('-'))
    month = date(year, mon, 1)

    db_target.print_banner(say)
    quarter = partner_period.quarter_of(month)
    ytd = partner_period.year_to_date(month)
    say('RELEASE REPORT as of %s - READ-ONLY' % month.strftime('%B %Y'))
    say('rule: fresh >= %s%% of total net premium, over %s or %s, whichever '
        'first; fresh counted at sum insured >= %s; health only'
        % (partner_period.CLIENT_THRESHOLD_PCT, quarter.label, ytd.label,
           partner_period.FRESH_SUM_INSURED_FLOOR))
    rows = rows_for(month)
    say('')
    say('%-40s %12s %12s %8s %12s %12s %8s  %-20s %-16s %10s'
        % ('partner', 'Q total', 'Q fresh', 'Q %', 'Y total', 'Y fresh',
           'Y %', 'verdict', 'met by', 'held (Y)'))
    for row in rows:
        say('%-40s %12s %12s %8s %12s %12s %8s  %-20s %-16s %10s'
            % (row[0][:40], row[1], row[2], row[3], row[4], row[5], row[6],
               row[8], row[9], row[11]))
    meets = sum(1 for r in rows if r[8] == 'MEETS 30%')
    say('')
    say('%d partner(s) with health business; %d meet the 30%%, %d do not, '
        '%d cannot be tested. Held money shown is what is HELD today.'
        % (len(rows), meets,
           sum(1 for r in rows if r[8] == 'does not meet 30%'),
           sum(1 for r in rows if r[8] == 'cannot be tested')))
    if opts.xlsx:
        import openpyxl
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = 'Release test'
        ws.append(['50% release test as of %s - fresh >= %s%% of total net '
                   'premium over %s or %s, whichever first; fresh counted at '
                   'sum insured >= %s; health only. A measurement: nothing '
                   'is released by this sheet.'
                   % (month.strftime('%B %Y'),
                      partner_period.CLIENT_THRESHOLD_PCT, quarter.label,
                      ytd.label, partner_period.FRESH_SUM_INSURED_FLOOR)])
        ws.append(list(HEAD))
        for row in rows:
            ws.append([float(c) if hasattr(c, 'quantize') else c
                       for c in row])
        os.makedirs(os.path.dirname(os.path.abspath(opts.xlsx)), exist_ok=True)
        wb.save(opts.xlsx)
        say('wrote %s' % opts.xlsx)
    return 0


if __name__ == '__main__':
    sys.exit(main())
