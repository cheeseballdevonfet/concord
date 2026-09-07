"""grid_activate - the explicit DRAFT -> ACTIVE activation act (BLESS
step 5; seam (c) - run ONLY under an explicit session sign-off).

Activates DRAFT RateGridVersions for one effective month via the audited
grid_loader.activate_version (archive-then-activate, one transaction,
exactly one ACTIVE per product+slab+month). MOTOR needs --include-motor:
the flag predates the s107 motor release (it guarded the D-2 deferral) and
is KEPT as a deliberate second key - activating motor remains a
sign-off-worthy act even now that the engine prices it
(scripts/motor_activate.py is the s107 act's own runbook).

Run: .venv\\Scripts\\python backend\\manage.py grid_activate --month 2026-07-01
"""
from datetime import date

from django.core.management.base import BaseCommand, CommandError

from core import db_target, grid_loader, models


class Command(BaseCommand):
    help = ('Activate DRAFT grid versions for a month (audited, '
            'archive-then-activate). Motor refused without '
            '--include-motor (D-2).')

    def add_arguments(self, parser):
        parser.add_argument('--month', required=True,
                            help='Effective month, YYYY-MM-DD (day 1).')
        parser.add_argument('--include-motor', action='store_true',
                            help='Also activate MOTOR (D-2-held; NOT '
                                 'used in the BLESS sprint).')

    def handle(self, *args, **options):
        # AUD-P6-006 (s107 follow-on 51): say WHICH database before
        # anything else, dry-run included - a dry-run against the
        # wrong one is still wrong.
        db_target.print_banner(self.stdout.write)
        try:
            month = date.fromisoformat(options['month'])
        except ValueError:
            raise CommandError('--month must be YYYY-MM-DD')
        drafts = (models.RateGridVersion.objects
                  .filter(effective_month=month,
                          status=models.GridVersionStatus.DRAFT)
                  .order_by('product', 'partner_slab__code'))
        if not options['include_motor']:
            drafts = drafts.exclude(product=models.ProductLine.MOTOR)
        if not drafts:
            raise CommandError('no DRAFT versions to activate for %s'
                               % month)
        for version in drafts:
            grid_loader.activate_version(version)
            self.stdout.write(self.style.SUCCESS(
                'ACTIVATED %s/%s@%s -> version %s (%d cells)'
                % (version.product, version.partner_slab.code,
                   version.effective_month, version.pk,
                   version.cells.count())))
        held = (models.RateGridVersion.objects
                .filter(effective_month=month,
                        status=models.GridVersionStatus.DRAFT))
        for version in held:
            self.stdout.write(self.style.WARNING(
                'LEFT DRAFT %s/%s@%s (version %s) - %s'
                % (version.product, version.partner_slab.code,
                   version.effective_month, version.pk,
                   'motor needs --include-motor (deliberate '
                   'second key, s107)' if version.product ==
                   models.ProductLine.MOTOR else 'not selected')))
