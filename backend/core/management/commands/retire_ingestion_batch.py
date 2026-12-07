"""retire_ingestion_batch - delete ONE ingestion batch and the policies it
created (W-6, BUILDABLE-NOW sprint).

WHY IT EXISTS. A batch uploaded to try the platform out is stamped with a
cycle_month like any other, and every payout surface scopes on cycle_month
ALONE (calc_runs.scope_for_cycle / payouts.scope_for_cycle). A test upload
sitting on the real July cycle therefore gets real CommissionRecords in the
first real run, appears on the Master Payout sheet, can be signed by four
humans, and lands inside a partner's frozen payout document. Worse: ingestion
de-dups against EXISTING Policy rows globally by dedup_key, so if the real
book contains the same policies they come back DUPLICATE and the test-parsed
rows stand IN PLACE OF the real ones.

There is no other route. The API exposes upload / list / detail / consolidate
/ revalidate only and the detail view is GET-only; `bootstrap_users` never
grants is_staff, so /admin/ is unreachable on the hosted instance. A guarded
DB act is the only way, and this is it - authored calmly, with tests, rather
than typed under deadline pressure.

DRY-RUN IS THE DEFAULT. --apply additionally requires --confirm-filename
matching the batch's stored filename EXACTLY, so a mistyped pk cannot
proceed.

ABORT-WHOLE BELTS (any hit = LOUD CommandError, NOTHING written - the
retire_dev_fixtures / map_grid_names precedent). They are
batch_retire.blockers - the same list the Closure screen shows. Since
UPLOAD-WITHDRAW-2 (2026-12-07) a payout the calculation made and nobody has
acted on goes WITH its policy; any act of a person on the policies (a
payout sent for approval or on a payout advice, an approval, a released
hold, a cancellation, a fact Finance confirmed) or a statement check
refuses. See core.batch_retire for the full list and why.

Running this against real data is a seam-(c) act. Nothing here computes money
(engine.py is never imported - seam (a)) and nothing is dispatched (seam (b)).

Run:
  .venv\\Scripts\\python backend\\manage.py retire_ingestion_batch 6
  .venv\\Scripts\\python backend\\manage.py retire_ingestion_batch 6 \\
      --apply --confirm-filename "concord testing data june.xlsx" \\
      --actor tanish.ahire
"""
from django.core.management.base import BaseCommand, CommandError

from core import batch_retire, db_target, models

# UPLOAD-WITHDRAW-1: the belts, the delete and the audit row live in
# core.batch_retire - ONE body for this command and the Closure screen.
AUDIT_ACTION = batch_retire.AUDIT_ACTION


_blockers = batch_retire.blockers


class Command(BaseCommand):
    help = ('Delete one ingestion batch and the policies it created. '
            'DRY-RUN by default; --apply requires --confirm-filename.')

    def add_arguments(self, parser):
        parser.add_argument('batch', help='IngestionBatch primary key.')
        parser.add_argument(
            '--apply', action='store_true',
            help='Actually delete. Requires --confirm-filename.')
        parser.add_argument(
            '--confirm-filename', default='',
            help="The batch's stored original filename, EXACTLY. A wrong pk "
                 'cannot proceed past this.')
        parser.add_argument('--actor', default='',
                            help='Username to attribute the audit row to.')

    def handle(self, *args, **opts):
        # PAY-8: say WHICH database before anything else, dry-run
        # included - a dry-run against the wrong one is still wrong.
        db_target.print_banner(self.stdout.write)
        try:
            batch = models.IngestionBatch.objects.get(pk=opts['batch'])
        except (models.IngestionBatch.DoesNotExist, ValueError,
                TypeError) as exc:
            raise CommandError('No ingestion batch %r.' % opts['batch']) \
                from exc

        policies = list(models.Policy.objects.filter(ingestion_batch=batch)
                        .order_by('policy_no', 'pk'))
        counts = batch.counts()

        self.stdout.write('INGESTION BATCH %s' % batch.pk)
        self.stdout.write('  filename : %s' % (batch.original_filename
                                               or '(not recorded)'))
        self.stdout.write('  cycle    : %s' % batch.cycle_month)
        self.stdout.write('  status   : %s' % batch.status)
        self.stdout.write('  template : %s'
                          % (batch.source_template.name
                             if batch.source_template_id else '(none)'))
        self.stdout.write('  staged   : %d rows (%s)'
                          % (counts['total'],
                             ', '.join('%s %d' % (s, counts[s])
                                       for s in models.IngestionRowStatus.values
                                       if counts[s])))
        self.stdout.write('  policies : %d' % len(policies))
        for policy in policies:
            self.stdout.write('    - %s  %s  %s  %s'
                              % (policy.policy_no, policy.product,
                                 policy.partner.name, policy.net_premium))

        blockers = _blockers(policies)

        if not opts['apply']:
            self.stdout.write('')
            self.stdout.write('DRY RUN - nothing written.')
            if blockers:
                self.stdout.write(self.style.WARNING(
                    'It would REFUSE for %d reason(s):' % len(blockers)))
                for b in blockers:
                    self.stdout.write('  ! %s' % b)
            else:
                self.stdout.write(
                    'No blockers. Re-run with --apply --confirm-filename '
                    '"%s" to delete the %d policy/policies, their %d '
                    'calculated payout(s) and the batch (its %d staged '
                    'row(s) cascade).'
                    % (batch.original_filename, len(policies),
                       batch_retire.records_of(policies).count(),
                       counts['total']))
            return

        confirm = opts['confirm_filename']
        if not confirm:
            raise CommandError(
                '--apply requires --confirm-filename "%s". Naming the file '
                'is the guard against a mistyped pk.'
                % batch.original_filename)
        if confirm != batch.original_filename:
            raise CommandError(
                '--confirm-filename %r does not match batch %s, whose stored '
                'filename is %r. Refusing - check the pk.'
                % (confirm, batch.pk, batch.original_filename))

        if blockers:
            raise CommandError(
                'REFUSED, nothing written - %d blocker(s):\n  ! %s'
                % (len(blockers), '\n  ! '.join(blockers)))

        actor = None
        if opts['actor']:
            actor = models.User.objects.filter(
                username=opts['actor']).first()
            if actor is None:
                raise CommandError('--actor %r: no such user.'
                                   % opts['actor'])

        try:
            before = batch_retire.retire(batch, actor=actor)
        except batch_retire.RetireRefused as exc:
            raise CommandError(str(exc)) from exc

        self.stdout.write('')
        self.stdout.write(self.style.SUCCESS(
            'DELETED batch %s: %d policy/policies, %d calculated '
            'payout(s) and %d staged row(s).'
            % (before['batch_id'], before['policies'], before['payouts'],
               before['staged_rows'])))
        remaining = models.Policy.objects.filter(
            ingestion_batch__cycle_month=batch.cycle_month).count()
        self.stdout.write('Policies remaining on cycle %s: %d'
                          % (batch.cycle_month, remaining))
        self.stdout.write('Take a backup now (scripts/db_backup.py) - this '
                          'is not undoable.')
