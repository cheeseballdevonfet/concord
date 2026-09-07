"""ingest_workbook - local CLI to run an M1 ingestion (Sprint 2).

Creates an IngestionBatch, parses + stages the given workbook against a named
SourceTemplate, prints the validation counts, and (with --consolidate)
promotes the VALID rows to Policy records.

Run:
  .venv\\Scripts\\python backend\\manage.py ingest_workbook <path.xlsx> \\
      --template "Customer Report Export" --cycle 2026-05 [--consolidate]

Note: operating on REAL client data is sign-off seam (c). This command is
tooling; it commits nothing to git. Use it on sample/test files unless the
real-data path is explicitly authorised for the session.
"""
from datetime import datetime

from django.core.management.base import BaseCommand, CommandError

from core import db_target, ingestion, models


class Command(BaseCommand):
    help = 'Ingest an Excel workbook into a Business-Closure batch (M1).'

    def add_arguments(self, parser):
        parser.add_argument('path')
        parser.add_argument('--template', required=True,
                            help='SourceTemplate.name to parse with.')
        parser.add_argument('--cycle', required=True,
                            help='Payout cycle month YYYY-MM.')
        parser.add_argument('--consolidate', action='store_true',
                            help='Promote VALID rows to Policy after staging.')

    def handle(self, *args, **opts):
        # AUD-P6-006 (s107 follow-on 51): say WHICH database before
        # anything else, dry-run included - a dry-run against the
        # wrong one is still wrong.
        db_target.print_banner(self.stdout.write)
        try:
            template = models.SourceTemplate.objects.get(name=opts['template'])
        except models.SourceTemplate.DoesNotExist:
            raise CommandError('No SourceTemplate named %r (seed one or run '
                               'seed_reference_data).' % opts['template'])
        try:
            cycle = datetime.strptime(opts['cycle'] + '-01', '%Y-%m-%d').date()
        except ValueError:
            raise CommandError('--cycle must be YYYY-MM (e.g. 2026-05).')

        batch = models.IngestionBatch.objects.create(
            cycle_month=cycle, source=template.source,
            source_template=template, original_filename=opts['path'])
        try:
            with open(opts['path'], 'rb') as fh:
                ingestion.ingest_workbook(batch, fh)
        except Exception as exc:
            raise CommandError('Ingestion failed: %s' % exc)

        counts = batch.counts()
        self.stdout.write('Batch %d staged: %s' % (batch.pk, counts))
        if opts['consolidate']:
            n = ingestion.consolidate_batch(batch)
            self.stdout.write(self.style.SUCCESS(
                'Consolidated %d policies. Final: %s' % (n, batch.counts())))
        else:
            self.stdout.write('Staged only (pass --consolidate to promote '
                              'VALID rows to policies).')
