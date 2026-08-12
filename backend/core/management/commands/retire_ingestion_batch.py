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
retire_dev_fixtures / map_grid_names precedent). It refuses when ANY policy
in the batch:
  - carries a CommissionRecord (money has been computed on it);
  - carries an Approval (a human has signed something about it);
  - is a CommissionHold release trigger (it is evidence for a released hold);
  - is referenced by an insurer-MIS row (that FK is SET_NULL, so deleting
    would SILENTLY orphan a reconciliation reference rather than fail).
The first three are also PROTECTed by the database; the belts exist so the
operator gets a sentence naming the policy instead of an IntegrityError.

Running this against real data is a seam-(c) act. Nothing here computes money
(engine.py is never imported - seam (a)) and nothing is dispatched (seam (b)).

Run:
  .venv\\Scripts\\python backend\\manage.py retire_ingestion_batch 6
  .venv\\Scripts\\python backend\\manage.py retire_ingestion_batch 6 \\
      --apply --confirm-filename "concord testing data june.xlsx" \\
      --actor tanish.ahire
"""
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from core import db_target, models

AUDIT_ACTION = 'ingestion_batch_retired'


def _blockers(policies):
    """Every reason this batch must not be deleted, as operator sentences.
    Collected in FULL (not first-hit) so one run tells the whole story."""
    ids = [p.pk for p in policies]
    found = []

    computed = list(models.CommissionRecord.objects
                    .filter(policy_id__in=ids)
                    .select_related('policy')[:5])
    if computed:
        found.append(
            'commission record(s) exist on %s - money has been computed on '
            'these policies; deleting them would destroy a figure someone '
            'may already have seen or signed.'
            % ', '.join(r.policy.policy_no for r in computed))

    approvals = list(models.Approval.objects
                     .filter(policy_id__in=ids)
                     .select_related('policy')[:5])
    if approvals:
        found.append(
            'approval decision(s) recorded on %s - a human has signed '
            'something about these policies.'
            % ', '.join(a.policy.policy_no for a in approvals))

    triggers = list(models.CommissionHold.objects
                    .filter(released_trigger_id__in=ids)
                    .select_related('released_trigger')[:5])
    if triggers:
        found.append(
            'payout hold(s) were released on the evidence of %s - that '
            'evidence must not disappear.'
            % ', '.join(h.released_trigger.policy_no for h in triggers))

    mis_rows = list(models.InsurerMisRow.objects
                    .filter(matched_policy_id__in=ids)
                    .select_related('matched_policy')[:5])
    if mis_rows:
        found.append(
            'insurer MIS row(s) are matched to %s - that FK is SET_NULL, so '
            'deleting would SILENTLY orphan a reconciliation reference '
            'rather than fail.'
            % ', '.join(r.matched_policy.policy_no for r in mis_rows))

    return found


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
                    '"%s" to delete the %d policy/policies and the batch '
                    '(its %d staged row(s) cascade).'
                    % (batch.original_filename, len(policies),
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

        before = {
            'batch_id': batch.pk,
            'original_filename': batch.original_filename,
            'cycle_month': str(batch.cycle_month),
            'status': batch.status,
            'template': (batch.source_template.name
                         if batch.source_template_id else None),
            'staged_rows': counts['total'],
            'policies': len(policies),
            'policy_numbers': [p.policy_no for p in policies],
        }

        with transaction.atomic():
            # Policies FIRST: Policy.ingestion_batch is PROTECT, so the
            # batch cannot go while they reference it. Staged rows point at
            # the policies with SET_NULL and cascade with the batch.
            for policy in policies:
                policy.delete()
            batch.delete()
            models.AuditLog.objects.create(
                actor=actor, action=AUDIT_ACTION,
                entity_type='IngestionBatch', entity_id=str(before['batch_id']),
                before_values=before, after_values=None)

        self.stdout.write('')
        self.stdout.write(self.style.SUCCESS(
            'DELETED batch %s: %d policy/policies and %d staged row(s).'
            % (before['batch_id'], before['policies'],
               before['staged_rows'])))
        remaining = models.Policy.objects.filter(
            ingestion_batch__cycle_month=batch.cycle_month).count()
        self.stdout.write('Policies remaining on cycle %s: %d'
                          % (batch.cycle_month, remaining))
        self.stdout.write('Take a backup now (scripts/db_backup.py) - this '
                          'is not undoable.')
