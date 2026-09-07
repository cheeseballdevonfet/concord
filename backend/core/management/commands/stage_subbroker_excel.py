"""s63 partner-load S-1: stage the sub-broker list Excel (STAGING ONLY).

Reads the native sub-broker Excel READ-ONLY, maps the sheet's vocabulary
IN-PLATFORM (reviewable, tested code - never an ad-hoc conversion script)
onto the /api/vendors/list payload contract, and stages it through
vendor_sync.stage_payload. The Partner master is NEVER written by this
command: the commit is the separate, Finance/Admin-gated, audited act from
the review surface (POST /api/vendors/sync/<id>/commit/) - seam (c)
discipline when the sheet is real.

Vocabulary (finance 2026-08-03 answer mail, verified 72/72 on the real
sheet):
  - Partner Type: 'Regular' -> TYPE_1, 'SAAS' -> TYPE_2 (the s24-pinned,
    finance-confirmed mapping - restated in the BLESS sign-off package).
  - GST Registered: 'GST Registered' -> true, 'Non-GST' -> false.
  - Status for TDS: passes through stripped ('Organisation'/'Individual'
    uppercase into TdsBasis at vendor_sync parse). The real header carries
    TRAILING SPACES - headers are matched STRIPPED.
An unrecognised token passes through VERBATIM so stage_payload stages that
row as an ERROR NAMING the offending value - never guessed, never coerced
(NO SILENT WRONG PAYOUT).

Deliberately UNREAD: PAN / CIN / bank / address / mobile / agreement-date
and the human contact Name/First/Last columns (no Partner-model home;
sensitive) - they are NOT copied into the staging payload, so they never
reach VendorRow.raw either.

The sheet has NO State column: a GST-registered partner's state rides the
GSTIN's statutory two-digit prefix (vendor_sync decodes it downstream; an
out-of-range prefix is NOTED on the row, never guessed).

Usage:
  manage.py stage_subbroker_excel --file "client_data/Sub_Brokers_....xlsx"
"""
import os

import openpyxl
from django.core.management.base import BaseCommand, CommandError

from core import db_target, models, vendor_sync
from core.ingestion import _cell_str

# Sheet header (STRIPPED) -> payload key. Single reference for the columns
# this command reads; every other column is deliberately unread (see module
# docstring - sensitive fields must not enter the staging payload).
HEADER_TO_KEY = {
    'Organization Name': 'organization_name',
    'Short Code': 'short_code',
    'Email ID of Partner': 'email',
    'Sales Manager': 'sales_manager',
    'GSTIN': 'gstin',
    'GST Registered': 'gst_registered',
    'Status for TDS': 'tds_basis',
    'Partner Type': 'type',
}

# The sheet's binary vocabularies -> the payload contract. EXACT stripped
# tokens only: anything else passes through verbatim and stages as an ERROR
# row naming the offending value (vendor_sync._parse_item's discipline).
PARTNER_TYPE_TOKENS = {
    'Regular': models.PartnerType.TYPE_1.value,
    'SAAS': models.PartnerType.TYPE_2.value,
}
GST_TOKENS = {
    'GST Registered': True,
    'Non-GST': False,
}


class Command(BaseCommand):
    help = ('s63 partner-load S-1: stage + classify the sub-broker list '
            'Excel into a VendorSyncBatch (staging only - commit is a '
            'separate, role-gated act from the review surface).')

    def add_arguments(self, parser):
        parser.add_argument('--file', required=True,
                            help='Path to the sub-broker list .xlsx file.')
        parser.add_argument('--label', default='',
                            help='Source label (default: file:<basename>).')

    def handle(self, *args, **options):
        # AUD-P6-006 (s107 follow-on 51): say WHICH database before
        # anything else, dry-run included - a dry-run against the
        # wrong one is still wrong.
        db_target.print_banner(self.stdout.write)
        path = options['file']
        try:
            wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
        except OSError as exc:
            raise CommandError('Cannot read %s: %s' % (path, exc))
        try:
            ws = wb[wb.sheetnames[0]]
            rows = ws.iter_rows(values_only=True)
            try:
                header = next(rows)
            except StopIteration:
                raise CommandError('%s: the first sheet is empty.' % path)

            # Headers matched STRIPPED (the real 'Status for TDS  ' carries
            # trailing spaces). A missing required column is a LOUD refusal,
            # never a partial parse.
            col_for = {}
            for i, cell in enumerate(header):
                name = _cell_str(cell).strip()
                if name in HEADER_TO_KEY and name not in col_for:
                    col_for[name] = i
            missing = [h for h in HEADER_TO_KEY if h not in col_for]
            if missing:
                raise CommandError(
                    '%s: required column(s) not found: %s (headers are '
                    'matched stripped).' % (path, ', '.join(sorted(missing))))

            items = []
            for raw_row in rows:
                if raw_row is None:
                    continue
                cells = {h: _cell_str(raw_row[i]).strip()
                         if i < len(raw_row) else ''
                         for h, i in col_for.items()}
                if not any(cells.values()):
                    continue  # fully-empty row
                item = {
                    'organization_name': cells['Organization Name'],
                    'short_code': cells['Short Code'],
                    'email': cells['Email ID of Partner'],
                    'sales_manager': cells['Sales Manager'],
                    'gstin': cells['GSTIN'],
                    # Vocabulary maps: a recognised token maps; anything
                    # else passes through VERBATIM -> an ERROR row naming
                    # it at stage (never guessed into a member).
                    'type': PARTNER_TYPE_TOKENS.get(
                        cells['Partner Type'], cells['Partner Type']),
                    'gst_registered': GST_TOKENS.get(
                        cells['GST Registered'], cells['GST Registered']),
                    'tds_basis': cells['Status for TDS'],
                }
                # A blank GST cell stays "not supplied" (tri-state), never
                # a coerced false.
                if item['gst_registered'] == '':
                    item['gst_registered'] = None
                items.append(item)
        finally:
            wb.close()

        basename = os.path.basename(path)
        label = options['label'] or ('file:%s' % basename)
        batch = vendor_sync.stage_payload({'response': items},
                                          source_label=label,
                                          filename=basename)
        if batch.status == models.VendorSyncBatchStatus.FAILED:
            raise CommandError('Batch %s FAILED: %s' % (batch.pk, batch.notes))

        counts = batch.counts()
        self.stdout.write('Staged batch %s (%s): %s rows'
                          % (batch.pk, label, counts['total']))
        for status in models.VendorRowStatus.values:
            if counts[status]:
                self.stdout.write('  %-10s %s' % (status, counts[status]))
        for row in batch.rows.exclude(reason=''):
            self.stdout.write('  row %s [%s]: %s'
                              % (row.source_index, row.status, row.reason))
        self.stdout.write(self.style.SUCCESS(
            'Partner master untouched. Review on /vendor-sync; commit '
            '(Finance/Admin) via POST /api/vendors/sync/%s/commit/'
            % batch.pk))
