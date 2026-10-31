r"""product_list_export - the insurer and product list for IT, as an Excel.

READ-ONLY. It reads insurer names and rate-grid labels, never a rate, a policy
or a partner, and it writes only the one file named by --out. The list itself
is core/product_list.py. Tanish's go: chat, 2026-10-31 ("Items 2, 3, 4").

Nothing leaves the machine by this script: the file goes to IT only when
Tanish sends it (seam (b)).

USAGE (hosted is the one to send; local can lag it):
    .\scripts\hosted_read.ps1 -Act product_list_export.py -ActArgs '--out','client_data\outbox\Concord product list.xlsx'
    .venv\Scripts\python scripts\product_list_export.py --out <path>
"""
import argparse
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'backend'))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'concord.settings')

import django                                              # noqa: E402
django.setup()

from core import db_target, product_list                   # noqa: E402


def main():
    ap = argparse.ArgumentParser(description='the insurer and product list')
    ap.add_argument('--out', required=True)
    opts = ap.parse_args()

    db_target.print_banner(print)
    path = opts.out if os.path.isabs(opts.out) else os.path.join(ROOT, opts.out)
    book = product_list.build_workbook()
    book.save(path)
    insurers = book['Insurers']
    unmatched = sum(1 for row in insurers.iter_rows(min_row=2, values_only=True)
                    if row[6] == 'No')
    print('insurers: %d (%d not in the insurer list); products: %d'
          % (insurers.max_row - 1, unmatched, book['Products'].max_row - 1))
    print('wrote %s' % path)
    return 0


if __name__ == '__main__':
    sys.exit(main())
