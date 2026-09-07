"""s64 RUN-SITE S-4: run the commission calculation for a cycle
(DRY-RUN by default).

The operator twin of the Master Payout screen's Run-calculation action.
Same service, same guards, same audit row - this exists so a run can be
driven from a shell (and so the dry-run classification can be inspected
line by line before anything is computed).

DRY-RUN calls the ENGINE ZERO TIMES: it classifies the cycle's policies
from record state alone and prints who would be recomputed and who is
protected (approved / rejected / mid-approval / already batched /
verified-reconciled). Only --apply computes.

SEAM: a run over REAL policies produces REAL figures - a gated act
(docs/SPRINT_RUN_SITE_PLAN.md section 4). This command is the mechanism;
the sign-off is the permission.

Usage:
  manage.py run_calc_cycle --cycle 2026-07-01
  manage.py run_calc_cycle --cycle 2026-07-01 --apply --actor finance \
      --note "sign-off ref"
"""
from datetime import date

from django.core.management.base import BaseCommand, CommandError

from core import calc_runs, db_target, models


class Command(BaseCommand):
    help = ('s64 RUN-SITE: compute a cycle\'s commission records via the '
            'blessed engine (dry-run unless --apply).')

    def add_arguments(self, parser):
        parser.add_argument('--cycle', required=True,
                            help='First-of-month cycle date, e.g. '
                                 '2026-07-01.')
        parser.add_argument('--apply', action='store_true',
                            help='Actually compute (default: dry-run, the '
                                 'engine is never called).')
        parser.add_argument('--actor', default='',
                            help='Username to attribute the audit row to.')
        parser.add_argument('--note', default='',
                            help='Provenance / sign-off reference recorded '
                                 'on the run audit row.')

    def handle(self, *args, **options):
        # AUD-P6-006 (s107 follow-on 51): say WHICH database before
        # anything else, dry-run included - a dry-run against the
        # wrong one is still wrong.
        db_target.print_banner(self.stdout.write)
        try:
            cycle = date.fromisoformat(options['cycle'])
        except ValueError:
            raise CommandError('--cycle %r is not a date (YYYY-MM-DD).'
                               % options['cycle'])
        if cycle.day != 1:
            raise CommandError('--cycle must be the FIRST day of the month '
                               '(got %s).' % cycle)

        actor = None
        if options['actor']:
            actor = models.User.objects.filter(
                username=options['actor']).first()
            if actor is None:
                raise CommandError('--actor %r: no such user.'
                                   % options['actor'])

        if not options['apply']:
            summary, would_run = calc_runs.preview(cycle)
            self.stdout.write('DRY-RUN: cycle %s, %d policies in scope'
                              % (summary.cycle, summary.scope))
            for reason in calc_runs.SKIP_REASONS:
                count = summary.skipped.get(reason, 0)
                if count:
                    self.stdout.write(
                        '  PROTECTED  %-15s %d (never touched by a run)'
                        % (reason, count))
            if summary.recon_stale:
                self.stdout.write(self.style.WARNING(
                    '  %d record(s) carry UNMATCHED reconciliation items - '
                    'recomputing them supersedes those items; re-run '
                    'reconciliation afterwards.' % summary.recon_stale))
            self.stdout.write(self.style.SUCCESS(
                'Dry-run: %d would be computed, %d protected. The engine '
                'was NOT called; nothing written.'
                % (len(would_run), summary.skipped_total)))
            return

        summary = calc_runs.run_cycle(cycle, actor=actor,
                                     note=options['note'][:200])
        self.stdout.write('APPLIED: cycle %s, %d policies in scope'
                          % (summary.cycle, summary.scope))
        self.stdout.write(
            '  computed %d (%d calculated, %d on hold)'
            % (summary.computed, summary.calculated, summary.held))
        self.stdout.write(
            '  new %d, newly held %d, newly calculated %d, unchanged %d'
            % (summary.created, summary.to_hold, summary.to_calculated,
               summary.unchanged))
        for reason in calc_runs.SKIP_REASONS:
            count = summary.skipped.get(reason, 0)
            if count:
                self.stdout.write('  PROTECTED  %-15s %d' % (reason, count))
        if summary.recon_stale:
            self.stdout.write(self.style.WARNING(
                '  %d recomputed record(s) had UNMATCHED reconciliation '
                'items - RE-RUN RECONCILIATION for this cycle.'
                % summary.recon_stale))
        if summary.held:
            self.stdout.write(self.style.WARNING(
                '  %d record(s) are on HOLD with a reason - review them on '
                'the Master Payout sheet; none is payable.' % summary.held))
        self.stdout.write(self.style.SUCCESS(
            'Run recorded (audited as %s).'
            % calc_runs.CALC_RUN_AUDIT_ACTION))
