"""escalate_aged_holds - the RECON-SLA hold-aging sweep (DR-1).

STAGES one RECON_HOLD_AGED notification per OPEN payout hold that has been open
longer than the configured SLA (recon_config.HOLD_SLA_DAYS, default 7 days) and
has not yet been escalated - the reviewer-recommended first-escalation SLA. It
is the periodic sweep a future scheduler runs; locally it is run by hand (no
Celery/cron - Windows-native). Idempotent: a hold is escalated at most once
(first-escalation semantics; a reminder cadence is a documented follow-up).

STAGED only - no dispatch path exists (seam (b)); no money touched (seam (a)).

Run: .venv\\Scripts\\python backend\\manage.py escalate_aged_holds
"""
from django.core.management.base import BaseCommand
from django.utils import timezone

from core import db_target, recon, recon_config


class Command(BaseCommand):
    help = ('Escalate (STAGE a notification for) OPEN payout holds aged past '
            'the configured SLA. Idempotent; STAGED-only (seam b).')

    def handle(self, *args, **options):
        # AUD-P6-006 (s107 follow-on 51): say WHICH database before
        # anything else, dry-run included - a dry-run against the
        # wrong one is still wrong.
        db_target.print_banner(self.stdout.write)
        staged = recon.escalate_aged_holds()
        sla_days = recon_config.hold_sla_days(timezone.now().date())
        self.stdout.write(self.style.SUCCESS(
            'aged-hold escalation: %d newly staged (SLA %d days).'
            % (staged, sla_days)))
