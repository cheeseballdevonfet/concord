"""Regenerate the REAL back-half golden anchors from the source workbook.

PROVENANCE + REPRODUCIBILITY tool (not a gate). It reads the real
`Online data Workings/Master Payout Sheet Format.xlsx` READ-ONLY (seam (c)),
pulls the single-policy (Sheet4 pivot count==1) rows, and prints DE-IDENTIFIED
amount tuples - no partner / customer / policy identity. The printed block is
what lives, hand-curated, in backend/core/golden_commission_cases.py
(REAL_BACKHALF_ANCHORS).

Guarantees:
  - the 24 MB workbook is NEVER read into an agent's context - openpyxl
    read_only streams rows and only tiny numeric tuples are printed;
  - the raw workbook stays gitignored; only the sanitized numbers are
    committed (the fixture), the raw file remains the truth;
  - on a clone/CI without the workbook (or without openpyxl) this exits 0
    with a notice - it is dev tooling, never a build blocker.

Run:  .venv\\Scripts\\python scripts\\extract_goldens.py
"""
import os
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SHEET = os.path.join(REPO, 'Online data Workings',
                     'Master Payout Sheet Format.xlsx')
PIVOT = 'Sheet4'   # 'May Commission 2026' partner-level pivot


def main():
    if not os.path.exists(SHEET):
        print('[skip] source workbook not present locally: %s' % SHEET)
        print('       (expected on a clone/CI - this tool is dev-only).')
        return 0
    try:
        from openpyxl import load_workbook
    except ImportError:
        print('[skip] openpyxl not installed (pip install -r '
              'backend/requirements-dev.txt).')
        return 0

    wb = load_workbook(SHEET, read_only=True, data_only=True)
    ws = wb[PIVOT]
    # cols: 0 partner(REDACTED), 1 count, 2 gross, 3 gst, 4 payable,
    #       5 tds, 6 netpay
    print('# Regenerated REAL_BACKHALF_ANCHORS candidates (count==1 rows).')
    print('# De-identified: amounts only, no partner/customer/policy.')
    n = 0
    for row in ws.iter_rows(min_row=4, values_only=True):
        cnt, gross, gst, pay, tds, netpay = (
            row[1], row[2], row[3], row[4], row[5], row[6])
        if cnt != 1 or not isinstance(gross, (int, float)) or gross == 0:
            continue
        gst = gst or 0
        gst_registered = abs(gst) > 0
        tds_pct = round((tds / gross) * 100, 2) if tds else 0
        print('  dict(gross_referral=Decimal(%r), gst_registered=%s,' % (
            ('%.4f' % gross), gst_registered))
        print('       gst_pct=%s, tds_pct=Decimal(%r),' % (
            'Decimal(\'18\')' if gst_registered else 'None',
            ('%.0f' % round(tds_pct))))
        print('       real_gst=Decimal(%r), real_tds=Decimal(%r), '
              'real_net=Decimal(%r)),' % (
                  '%.4f' % gst, '%.4f' % (tds or 0), '%.4f' % (netpay or 0)))
        n += 1
    wb.close()
    print('# %d single-policy anchor(s) found.' % n)
    return 0


if __name__ == '__main__':
    sys.exit(main())
