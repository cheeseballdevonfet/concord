"""DR-3: stage + classify a vendor payload JSON file (STAGING ONLY).

Reads a local file (there is NO live fetch - the paginated real
/api/vendors/list pull is a separate seam-(c) act with its own sign-off),
stages it as a VendorSyncBatch and
prints the per-status classification. The Partner master is NEVER written by
this command: the commit is a separate, Finance/Admin-gated, audited act done
from the review surface (POST /api/vendors/sync/<id>/commit/) - seam (c)
discipline when the payload is real.

Usage:
  manage.py sync_vendors --file core/testdata/vendor_payload_sample.json
"""
import json
import os

from django.core.management.base import BaseCommand, CommandError

from core import db_target, models, vendor_sync


class Command(BaseCommand):
    help = ('DR-3: stage + classify a vendor payload JSON file into a '
            'VendorSyncBatch (staging only - commit is a separate, '
            'role-gated act from the review surface).')

    def add_arguments(self, parser):
        parser.add_argument('--file', required=True,
                            help='Path to the vendor payload JSON file.')
        parser.add_argument('--label', default='',
                            help='Source label (default: file:<basename>).')

    def handle(self, *args, **options):
        # AUD-P6-006 (s107 follow-on 51): say WHICH database before
        # anything else, dry-run included - a dry-run against the
        # wrong one is still wrong.
        db_target.print_banner(self.stdout.write)
        path = options['file']
        try:
            with open(path, 'r', encoding='utf-8') as f:
                payload = json.load(f)
        except OSError as exc:
            raise CommandError('Cannot read %s: %s' % (path, exc))
        except ValueError as exc:
            raise CommandError('%s is not valid JSON: %s' % (path, exc))

        basename = os.path.basename(path)
        label = options['label'] or ('file:%s' % basename)
        batch = vendor_sync.stage_payload(payload, source_label=label,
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
            'Partner master untouched. Review + commit (Finance/Admin) via '
            'the API: POST /api/vendors/sync/%s/commit/' % batch.pk))
