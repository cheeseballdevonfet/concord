"""PAYOUT-UNLINK-1: a record can leave a GENERATED payout batch.

THE DEAD END THIS OPENS, found by the PREM-FIX-1 refuters (s107 follow-on
46). A record linked to a batch is SKIPPED by the calculation run
(calc_runs.classify -> SKIP_BATCHED), and premium_corrections refuses to
move a base the run would skip - correctly, because a corrected base with
stale figures beside it is worse than a wrong base with honest ones. So a
footed record whose BASE was wrong had no route at all:

  correct it   -> refused, it is batched
  re-generate  -> re-links it and re-foots the SAME stale figures
  withdraw     -> STAGED -> GENERATED only; it unlinks nothing
  unlink       -> did not exist

The test that matters here is the last one: the whole sequence, end to end,
which could not be written before this act existed.
"""
from datetime import date
from decimal import Decimal
from unittest import mock

from core import calc_runs, invoices, models, premium_corrections
from core.tests_invoices import InvoicesTestBase

JUL = date(2026, 7, 1)

# The reconcile-before-generate gate is ON by default (RECONGATE-1). This
# module is about BATCH MEMBERSHIP, not the gate, and its fixtures never
# reconcile - the same reason and the same patch tests_invoices uses. The
# gate itself is tested UNMOCKED in tests_recon_scope; this narrows nothing
# there.
_RECON_GATE_OFF = mock.patch.object(
    invoices, 'REQUIRE_RECONCILED_TO_GENERATE', False)


def setUpModule():
    _RECON_GATE_OFF.start()


def tearDownModule():
    _RECON_GATE_OFF.stop()


class UnlinkGuardTests(InvoicesTestBase):
    """Every refusal, and each one names a way out that exists (FM-13)."""

    def setUp(self):
        super().setUp()
        self.fin = models.User.objects.create_user(
            'unlinkfin', password='x', role=models.Role.FINANCE)
        invoices.generate_batch(JUL, self.org.id, actor=self.fin)
        self.batch = models.PayoutBatch.objects.get(
            partner=self.org, month=JUL)
        self.member = models.CommissionRecord.objects.filter(
            payout_batch=self.batch).first()
        self.assertIsNotNone(self.member, 'the fixture must foot a member')

    def test_it_unlinks_a_member_of_a_generated_batch(self):
        self.assertEqual(self.batch.status,
                         models.PayoutBatchStatus.GENERATED)
        invoices.unlink_member(JUL, self.org.id, self.member.pk,
                               'the premium on the policy is wrong',
                               actor=self.fin)
        self.member.refresh_from_db()
        self.assertIsNone(self.member.payout_batch_id)

    def test_the_unlink_is_audited_with_the_reason_as_given(self):
        invoices.unlink_member(JUL, self.org.id, self.member.pk,
                               '  net premium is 12760 not 12446.44  ',
                               actor=self.fin)
        row = models.AuditLog.objects.get(
            action='payout_batch_member_unlinked')
        self.assertEqual(row.actor, self.fin)
        self.assertEqual(row.before_values['record_id'], self.member.pk)
        self.assertEqual(row.before_values['payout_batch_id'], self.batch.pk)
        self.assertIsNone(row.after_values['payout_batch_id'])
        self.assertEqual(row.after_values['reason'],
                         'net premium is 12760 not 12446.44')
        # The row says the batch is now footed on a member it does not have.
        self.assertTrue(row.after_values['batch_now_drifts'])

    def test_a_reason_is_required_and_nothing_is_written_without_one(self):
        for empty in ('', '   ', None):
            with self.assertRaises(ValueError) as ctx:
                invoices.unlink_member(JUL, self.org.id, self.member.pk,
                                       empty, actor=self.fin)
            self.assertIn('reason is required', str(ctx.exception))
        self.member.refresh_from_db()
        self.assertEqual(self.member.payout_batch_id, self.batch.pk)
        self.assertFalse(models.AuditLog.objects.filter(
            action='payout_batch_member_unlinked').exists())

    def test_a_record_that_is_not_a_member_is_refused(self):
        other = models.CommissionRecord.objects.filter(
            payout_batch__isnull=True).first()
        if other is None:
            self.skipTest('no non-member record in this fixture')
        with self.assertRaises(ValueError) as ctx:
            invoices.unlink_member(JUL, self.org.id, other.pk, 'why',
                                   actor=self.fin)
        self.assertIn('not a member', str(ctx.exception))

    def test_a_STAGED_batch_is_refused_and_told_to_withdraw(self):
        """The way out exists and is named: withdraw is a status act."""
        self.batch.status = models.PayoutBatchStatus.STAGED
        self.batch.save(update_fields=['status'])
        with self.assertRaises(ValueError) as ctx:
            invoices.unlink_member(JUL, self.org.id, self.member.pk, 'why',
                                   actor=self.fin)
        said = str(ctx.exception)
        self.assertIn('Withdraw', said)
        self.member.refresh_from_db()
        self.assertEqual(self.member.payout_batch_id, self.batch.pk)
        # And unlink_block says the same thing, so no screen offers a
        # button the server would refuse.
        self.assertIn('Withdraw', invoices.unlink_block(self.batch))

    def test_a_SENT_batch_is_told_the_truth_instead_of_a_button(self):
        """No route exists from here, and saying so is better than offering
        an act that would be refused."""
        self.batch.status = models.PayoutBatchStatus.SENT
        self.batch.save(update_fields=['status'])
        with self.assertRaises(ValueError) as ctx:
            invoices.unlink_member(JUL, self.org.id, self.member.pk, 'why',
                                   actor=self.fin)
        said = str(ctx.exception)
        self.assertIn('no route from here', said)
        self.assertIn('finance decision', said)
        self.assertNotIn('Withdraw', said)
        self.assertIn('finance decision', invoices.unlink_block(self.batch))

    def test_unlink_block_is_silent_on_a_batch_that_may_be_unlinked(self):
        self.assertIsNone(invoices.unlink_block(self.batch))


class UnlinkMakesTheBatchLoudlyWrongTests(InvoicesTestBase):
    """It deliberately does NOT re-foot. The batch's own drift check is
    what surfaces the gap, and staging refuses until a re-generate."""

    def setUp(self):
        super().setUp()
        self.fin = models.User.objects.create_user(
            'unlinkfin2', password='x', role=models.Role.FINANCE)
        invoices.generate_batch(JUL, self.org.id, actor=self.fin)
        self.batch = models.PayoutBatch.objects.get(
            partner=self.org, month=JUL)
        self.member = models.CommissionRecord.objects.filter(
            payout_batch=self.batch).first()

    def _drift(self):
        records = invoices._partner_records(JUL, self.org.id)
        payable, _held = invoices._split(records)
        try:
            plan = invoices._hold_plan(JUL, records, payable)
        except ValueError:
            plan = None
        self.batch.refresh_from_db()
        return invoices.batch_drift(self.batch, payable, plan)

    def test_the_batch_does_not_drift_before_the_unlink(self):
        self.assertIsNone(self._drift())

    def test_it_drifts_after_the_unlink_rather_than_being_re_footed(self):
        """A silent re-foot is the hazard this module refuses everywhere
        else; making the batch LOUDLY wrong is the honest alternative."""
        before_net = self.batch.total_net_payable
        invoices.unlink_member(JUL, self.org.id, self.member.pk, 'wrong base',
                               actor=self.fin)
        self.batch.refresh_from_db()
        self.assertEqual(self.batch.total_net_payable, before_net,
                         'the totals must NOT be silently re-footed')
        self.assertIsNotNone(self._drift(),
                             'the batch must be loudly out of step')

    def test_staging_refuses_a_batch_with_an_unlinked_member(self):
        invoices.unlink_member(JUL, self.org.id, self.member.pk, 'wrong base',
                               actor=self.fin)
        with self.assertRaises(ValueError):
            invoices.stage_batch(JUL, self.org.id, actor=self.fin)


class TheDeadEndIsOpenTests(InvoicesTestBase):
    """THE POINT OF THE WHOLE ACT: the sequence end to end. None of this
    could be written before, because step one did not exist."""

    def setUp(self):
        super().setUp()
        self.fin = models.User.objects.create_user(
            'unlinkfin3', password='x', role=models.Role.FINANCE)
        invoices.generate_batch(JUL, self.org.id, actor=self.fin)
        self.batch = models.PayoutBatch.objects.get(
            partner=self.org, month=JUL)
        self.member = models.CommissionRecord.objects.filter(
            payout_batch=self.batch).select_related('policy').first()

    def test_a_batched_record_cannot_be_corrected_which_is_the_dead_end(self):
        reason, _stale = calc_runs.classify(self.member.policy)
        self.assertEqual(reason, calc_runs.SKIP_BATCHED)
        blocked = premium_corrections.blocked_reason(self.member.policy)
        self.assertIsNotNone(
            blocked, 'a batched record must not have its base moved')

    def test_unlinking_opens_it_and_the_run_takes_the_record_back(self):
        invoices.unlink_member(JUL, self.org.id, self.member.pk,
                               'the premium is wrong on the policy',
                               actor=self.fin)
        self.member.refresh_from_db()
        policy = self.member.policy
        # 1. the run no longer skips it for being batched...
        reason, _stale = calc_runs.classify(policy)
        self.assertNotEqual(reason, calc_runs.SKIP_BATCHED)
        # 2. ...and the correction route is no longer blocked BY THE BATCH.
        blocked = premium_corrections.blocked_reason(policy)
        if blocked is not None:
            self.assertNotIn('batch', blocked.lower())

    def test_the_correction_then_actually_applies(self):
        """The whole reason the unlink exists: a wrong base becomes
        correctable, audited, on a record that was footed."""
        invoices.unlink_member(JUL, self.org.id, self.member.pk,
                               'the premium is wrong', actor=self.fin)
        policy = models.Policy.objects.get(pk=self.member.policy_id)
        was = policy.net_premium
        premium_corrections.correct_premium(
            policy, {'net_premium': Decimal('12760.00')},
            'the closure file and the insurer statement disagree; the '
            'statement is right', actor=self.fin)
        policy.refresh_from_db()
        self.assertEqual(policy.net_premium, Decimal('12760.00'))
        self.assertNotEqual(policy.net_premium, was)

    def test_re_generating_takes_the_member_back_and_clears_the_drift(self):
        """The end of the sequence: the batch is whole again, on figures
        that are no longer stale."""
        invoices.unlink_member(JUL, self.org.id, self.member.pk, 'wrong base',
                               actor=self.fin)
        invoices.generate_batch(JUL, self.org.id, actor=self.fin)
        self.member.refresh_from_db()
        self.assertIsNotNone(self.member.payout_batch_id)
        records = invoices._partner_records(JUL, self.org.id)
        payable, _held = invoices._split(records)
        try:
            plan = invoices._hold_plan(JUL, records, payable)
        except ValueError:
            plan = None
        batch = models.PayoutBatch.objects.get(partner=self.org, month=JUL)
        self.assertIsNone(invoices.batch_drift(batch, payable, plan))
