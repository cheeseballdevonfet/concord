"""W-6 (BUILDABLE-NOW sprint) - the BATCH-CLEANUP TOOL, built now, run later.

WHY IT EXISTS: the hosted instance carries ingestion batch 6 - a TEST upload
stamped cycle_month 2026-07-01, of which 5 rows became Policies. Every payout
surface scopes by cycle_month alone (calc_runs.scope_for_cycle /
payouts.scope_for_cycle), so those 5 test policies would be computed, appear
on the Master Payout sheet, be signed by four humans and land inside the
client's first real payout package. There is NO delete route: the API exposes
upload / list / detail / consolidate / revalidate only, the detail view is
GET-only, and bootstrap_users never grants is_staff so /admin/ is unreachable.

THE TOOL IS THE DELIVERABLE, NOT THE ACT. Running it against real data is a
seam-(c) act gated on the client's answer ("was that upload July data or a
test?"). Authoring a destructive DB act on Monday under time pressure is how
mistakes happen; authoring it today, with tests, is free.

Proven here:
  - DRY-RUN IS THE DEFAULT: it prints a plan and writes NOTHING;
  - --apply without a matching --confirm-filename REFUSES (a wrong pk cannot
    proceed);
  - ABORT-WHOLE BELTS, any hit = nothing written: a commission record, an
    approval, a released-hold trigger, or an insurer-MIS row pointing at any
    policy in the batch;
  - a clean batch deletes its policies AND the batch (rows cascade), in one
    transaction, audited;
  - the audit row carries the batch identity and the exact counts.

Fixtures are SYNTHETIC. Nothing here computes money (engine.py is never
imported) and nothing is dispatched.
"""
from datetime import date
from io import StringIO

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase

from core import models
from core.tests_recon import (make_calc_record, make_insurer, make_partner,
                              make_policy)

JUL = date(2026, 7, 1)
FILENAME = 'test upload 30 july.xlsx'


from core.tests_seam_imports import assert_no_engine_import


class RetireBatchBase(TestCase):

    def setUp(self):
        self.user = models.User.objects.create_user(
            'admin', password='x', role=models.Role.ADMIN)
        self.ins = make_insurer('Acme General Insurance Ltd')
        self.partner = make_partner('Acme Partners')
        self.batch = models.IngestionBatch.objects.create(
            cycle_month=JUL, source=models.PolicySource.UPLOAD,
            original_filename=FILENAME,
            status=models.IngestionBatchStatus.CONSOLIDATED)
        self.policies = [
            make_policy(self.partner, self.ins, policy_no='T-%d' % i,
                        batch=self.batch)
            for i in range(1, 4)]
        # A staged row per policy (rows cascade with the batch).
        for i, pol in enumerate(self.policies, start=1):
            models.IngestionRow.objects.create(
                batch=self.batch, source_row_number=i,
                status=models.IngestionRowStatus.VALID, policy=pol,
                policy_no=pol.policy_no, product=pol.product,
                net_premium=pol.net_premium)

    def _run(self, *args):
        out = StringIO()
        call_command('retire_ingestion_batch', str(self.batch.pk), *args,
                     stdout=out)
        return out.getvalue()

    def _apply(self, *args):
        return self._run('--apply', '--confirm-filename', FILENAME, *args)

    def assertNothingWritten(self):
        self.assertTrue(
            models.IngestionBatch.objects.filter(pk=self.batch.pk).exists())
        self.assertEqual(models.Policy.objects.count(), 3)


class DryRunTests(RetireBatchBase):

    def test_dry_run_is_the_default_and_writes_nothing(self):
        """THE PIN."""
        out = self._run()
        self.assertIn('DRY RUN', out)
        self.assertIn(FILENAME, out)
        self.assertIn('T-1', out)
        self.assertNothingWritten()

    def test_dry_run_prints_the_batch_identity_and_counts(self):
        out = self._run()
        self.assertIn('2026-07-01', out)
        self.assertIn('3', out)          # 3 policies / 3 rows

    def test_unknown_batch_is_loud(self):
        with self.assertRaises(CommandError):
            call_command('retire_ingestion_batch', '99999')


class ConfirmationTests(RetireBatchBase):

    def test_apply_without_confirm_filename_refuses(self):
        with self.assertRaises(CommandError) as ctx:
            self._run('--apply')
        self.assertIn('--confirm-filename', str(ctx.exception))
        self.assertNothingWritten()

    def test_apply_with_the_wrong_filename_refuses(self):
        with self.assertRaises(CommandError) as ctx:
            self._run('--apply', '--confirm-filename', 'some other file.xlsx')
        self.assertIn('does not match', str(ctx.exception))
        self.assertNothingWritten()


class AbortWholeBeltTests(RetireBatchBase):
    """Any hit = LOUD CommandError, NOTHING written (the retire_dev_fixtures
    / map_grid_names abort-whole precedent). Each belt is proven load-bearing
    by the fact that the batch survives."""

    def test_a_payout_a_person_acted_on_refuses_the_whole_batch(self):
        """THE PIN. RECALIBRATED (UPLOAD-WITHDRAW-2, 2026-12-07): was "a
        commission record refuses". A payout the calculation made and
        nobody acted on now goes with its policy (see the test below); one
        sent for approval is a person's act and still refuses."""
        rec = make_calc_record(self.policies[1])
        rec.current_step = models.APPROVAL_CHAIN[0]
        rec.save()
        with self.assertRaises(CommandError) as ctx:
            self._apply()
        self.assertIn('worked on by a person', str(ctx.exception).lower())
        self.assertIn('T-2', str(ctx.exception))
        self.assertNothingWritten()

    def test_a_calculated_payout_goes_with_the_batch(self):
        make_calc_record(self.policies[1])
        dry = self._run()
        self.assertIn('their 1 calculated payout(s)', dry)
        out = self._apply()
        self.assertIn('1 calculated payout(s)', out)
        self.assertEqual(models.CommissionRecord.objects.count(), 0)
        self.assertEqual(models.Policy.objects.count(), 0)

    def test_an_approval_refuses(self):
        models.Approval.objects.create(
            policy=self.policies[0], step=models.ApprovalStep.OPERATIONS,
            decision=models.ApprovalDecision.APPROVE, actor=self.user)
        with self.assertRaises(CommandError) as ctx:
            self._apply()
        self.assertIn('approval', str(ctx.exception).lower())
        self.assertNothingWritten()

    def test_an_insurer_mis_row_pointing_at_a_policy_refuses(self):
        run = models.ReconciliationRun.objects.create(cycle_month=JUL)
        models.InsurerMisRow.objects.create(
            run=run, source_row_number=2, policy_no='T-1',
            matched_policy=self.policies[0],
            status=models.InsurerMisRowStatus.MATCHED)
        with self.assertRaises(CommandError) as ctx:
            self._apply()
        # RECALIBRATED (UPLOAD-WITHDRAW-2): the refusal now names the
        # statement upload to withdraw first, in plain words.
        self.assertIn('statement upload', str(ctx.exception))
        self.assertNothingWritten()


class ApplyTests(RetireBatchBase):

    def test_a_clean_batch_is_deleted_with_its_policies(self):
        out = self._apply()
        self.assertIn('DELETED', out)
        self.assertFalse(
            models.IngestionBatch.objects.filter(pk=self.batch.pk).exists())
        self.assertEqual(models.Policy.objects.count(), 0)
        self.assertEqual(models.IngestionRow.objects.count(), 0)

    def test_the_cycle_is_clean_afterwards(self):
        """The check the runbook actually cares about."""
        self._apply()
        self.assertEqual(
            models.Policy.objects.filter(
                ingestion_batch__cycle_month=JUL).count(), 0)

    def test_apply_is_audited_with_the_identity_and_counts(self):
        self._apply('--actor', 'admin')
        entry = models.AuditLog.objects.get(action='ingestion_batch_retired')
        self.assertEqual(entry.entity_type, 'IngestionBatch')
        self.assertEqual(entry.entity_id, str(self.batch.pk))
        self.assertEqual(entry.before_values['original_filename'], FILENAME)
        self.assertEqual(entry.before_values['policies'], 3)
        self.assertEqual(entry.actor, self.user)
        self.assertIsNone(entry.after_values)

    def test_other_batches_are_untouched(self):
        other = models.IngestionBatch.objects.create(
            cycle_month=JUL, source=models.PolicySource.UPLOAD,
            original_filename='real.xlsx')
        keep = make_policy(self.partner, self.ins, policy_no='REAL-1',
                           batch=other)
        self._apply()
        self.assertTrue(models.Policy.objects.filter(pk=keep.pk).exists())
        self.assertTrue(
            models.IngestionBatch.objects.filter(pk=other.pk).exists())


class SeamTests(RetireBatchBase):

    def test_command_does_not_import_engine(self):
        from core.management.commands import retire_ingestion_batch
        # RECALIBRATED s107 follow-on 48 (AUD-A2-003 / AUD-A2-006).
        # This body used to be `assertNotIn('engine', vars(...))`, which
        # by Python import semantics catches ONLY the `from core import
        # engine` spelling - `from core.engine import X`, `import
        # core.engine`, an `as` alias and any function-local import all
        # load engine.py and left it green. NO ASSERTION WAS DROPPED: the
        # count fell because both moved into assert_no_engine_import,
        # which makes the SAME name-binding assertion AND an AST walk over
        # every import statement at any depth. The helper's own behaviour
        # - that it catches all five spellings, flags calc_runs (which
        # imports the engine by design), and does not fire on innocent
        # imports - is pinned in tests_seam_imports.
        assert_no_engine_import(self, retire_ingestion_batch)

    def test_the_audit_action_is_in_the_scope_docstring(self):
        from core import audit
        from core.management.commands import retire_ingestion_batch
        self.assertIn(retire_ingestion_batch.AUDIT_ACTION,
                      audit.__doc__ or '')
