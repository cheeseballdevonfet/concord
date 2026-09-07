"""Set one versioned, audited outbound-DOCUMENT config value (2026-07-22).

The only write path for DocumentConfig today - there is no screen yet, and no
value can be invented, so this exists for the moment finance supplies one:

    manage.py set_document_config --key HOME_STATE_CODE --value 27 \
        --effective 2026-07-01 --note "confirmed by Deepak, mail 22 Jul"

Append-only + audited via document_config.append_config (a later effective
month supersedes at resolve time; no row is mutated). Validation is LOUD at
entry - an unknown key or a non-statutory state code exits non-zero and writes
nothing, so a typo can never reach a partner-facing document.

Touches NO money path (seam (a)) and dispatches nothing (seam (b)): these
values decide only what an outbound document PRINTS.
"""
from datetime import date

from django.core.management.base import BaseCommand, CommandError

from core import db_target, document_config, models


class Command(BaseCommand):
    help = 'Append a versioned, audited outbound-document config value.'

    def add_arguments(self, parser):
        parser.add_argument(
            '--key', required=True,
            choices=list(models.DocumentConfigKey.values),
            help='Which document value to set.')
        parser.add_argument(
            '--value', required=True,
            help='The value (e.g. a GST state code such as 27 for '
                 'Maharashtra, an HSN/SAC, or a payment-terms line).')
        parser.add_argument(
            '--effective', required=True,
            help='First day of the month it takes effect (YYYY-MM-DD).')
        parser.add_argument('--note', default='', help='Provenance note.')

    def handle(self, *args, **options):
        # AUD-P6-006 (s107 follow-on 51): say WHICH database before
        # anything else, dry-run included - a dry-run against the
        # wrong one is still wrong.
        db_target.print_banner(self.stdout.write)
        try:
            parts = [int(p) for p in options['effective'].split('-')]
            effective = date(*parts)
        except (TypeError, ValueError):
            raise CommandError(
                'Could not read --effective %r; expected YYYY-MM-DD.'
                % options['effective'])
        if effective.day != 1:
            raise CommandError(
                '--effective must be the FIRST day of a month (got %s) - '
                'document config is effective-dated by month, like the calc '
                'and recon config.' % effective)
        try:
            row = document_config.append_config(
                key=options['key'], value=options['value'],
                effective_month=effective, note=options['note'])
        except ValueError as exc:
            raise CommandError(str(exc))
        self.stdout.write(self.style.SUCCESS(
            'Set %s = %r effective %s (row %d, audited).'
            % (row.key, row.value, row.effective_month, row.pk)))
