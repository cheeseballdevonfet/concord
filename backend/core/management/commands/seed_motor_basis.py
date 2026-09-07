"""seed_motor_basis - load the finance-1.3 motor OD/TP basis matrix as
versioned, audited MotorBasisRule config rows (S-2, pre-bless groundwork).

Idempotent: an existing active cell for the same key+month is skipped.
This is CONFIG (the basis RULE finance pinned in writing 2026-07-11,
approved 2026-07-13), not a rate grid and not commission data; the engine
does not read it - motor stays platform-held until the bless sprint.

Run: .venv\\Scripts\\python backend\\manage.py seed_motor_basis
     [--month YYYY-MM-01]
"""
from datetime import date

from django.core.management.base import BaseCommand, CommandError

from core import db_target, motor_basis

DEFAULT_MONTH = date(2026, 7, 1)


class Command(BaseCommand):
    help = ('Load the finance-1.3 motor OD/TP basis matrix (versioned, '
            'audited config).')

    def add_arguments(self, parser):
        parser.add_argument(
            '--month', default=DEFAULT_MONTH.isoformat(),
            help='Effective month (first of month), default %s.'
                 % DEFAULT_MONTH.isoformat())

    def handle(self, *args, **options):
        # AUD-P6-006 (s107 follow-on 51): say WHICH database before
        # anything else, dry-run included - a dry-run against the
        # wrong one is still wrong.
        db_target.print_banner(self.stdout.write)
        try:
            month = date.fromisoformat(options['month'])
        except ValueError as exc:
            raise CommandError('bad --month: %s' % exc)
        try:
            created, skipped = motor_basis.load_motor_basis_matrix(month)
        except ValueError as exc:   # mid-month refusal, surfaced loudly
            raise CommandError(str(exc))
        self.stdout.write(self.style.SUCCESS(
            'motor basis matrix @%s: %d cells created, %d already active'
            % (month, created, skipped)))
