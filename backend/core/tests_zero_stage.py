"""AUD-P3-006 / AUD-B4-001 / AUD-D1-008 (s107 follow-on 45): a package that
carries an UNCONFIRMED zero is refused at STAGE.

THE HOLE THIS CLOSES. Since PAY-3 the run holds an unexplained zero, an
APPROVE on one needs the ZERO-CONFIRMED token, and both documents print the
zero verdict - but a package whose zero predates those belts (a record
CALCULATED before s97 and never re-run, then signed) generated AND STAGED
with nothing but the printed marker. Staging marks a package ready to send;
it is the last point at which an unconfirmed nil is still ours.

THE WAY OUT (FM-13, from the refuter round). The block only fires on a
package whose members are all APPROVED, and an APPROVED record can take no
further approval decision and is skipped by the run - so the routes the
belts offer a CALCULATED record do not exist from there. The route that
does: finance records the nil ON THE POLICY through the confirmation act
(core.policy_facts, scripts/confirm_policy_fact.py). A token an approver
typed on the way through - written by approvals.decide, never forged -
counts too.

Proven here:
  - a signed package carrying an unexplained zero is refused at stage,
    NAMING the policy and the act, and nothing moves; the drawer withholds
    the action with the same reason;
  - the confirmation act clears an APPROVED record; a token approvals.decide
    wrote on a CALCULATED record counts; an EXPLAINED nil (a FORCE_NIL rule)
    - on a zero RATE and on a zero PREMIUM alike - never needed either;
  - generate stays open (ops has to see the marked package);
  - the two harder stops still report first.

Fixtures SYNTHETIC (the invoices base fixture + the zero-sweep shape).
"""
from decimal import Decimal
from unittest import mock

from core import approvals, invoices, models, payout_holds, policy_facts
from core.tests_invoices import JUL, InvoicesTestBase, _sign_off
from core.tests_payout_holds import (RenewalOnlyPartnerBase, _seed_config)
from core.tests_recon import make_policy
from core.tests_zero_premium import zero_base_record
from core.tests_zero_sweep import zero_record

# As tests_invoices: these fixtures never reconcile and the subject is the
# zero belt, not the reconcile-before-generate gate (tested unmocked in
# tests_recon_scope), so the module keeps the pre-RECONGATE-1 default.
_RECON_GATE_OFF = mock.patch.object(
    invoices, 'REQUIRE_RECONCILED_TO_GENERATE', False)


def setUpModule():
    _RECON_GATE_OFF.start()


def tearDownModule():
    _RECON_GATE_OFF.stop()


class ZeroStageRefusalTests(InvoicesTestBase):
    def setUp(self):
        super().setUp()
        self.fin = models.User.objects.create_user(
            'zstage-fin', password='x', role=models.Role.FINANCE)
        self.ops = models.User.objects.create_user(
            'zstage-ops', password='x', role=models.Role.OPERATIONS)

    def _zero(self, explained=False):
        return zero_record(self._policy('ORGZ', self.org), explained=explained)

    def _zero_premium(self, explained=False):
        policy = make_policy(self.org, self.ins, policy_no='ORGZP',
                             net_premium='0.00', batch=self.batch)
        return zero_base_record(policy, explained=explained)

    def _staged(self):
        return (models.PayoutBatch.objects.get(partner=self.org).status
                == models.PayoutBatchStatus.STAGED)

    def test_a_signed_package_with_an_unconfirmed_zero_is_refused(self):
        self._zero()
        _sign_off()                     # the legacy shape: signed, no token
        detail = invoices.generate_batch(JUL, self.org.id)
        self.assertIsNotNone(detail['batch_id'])        # generate stays open
        with self.assertRaises(ValueError) as ctx:
            invoices.stage_batch(JUL, self.org.id)
        msg = str(ctx.exception)
        self.assertIn('NOT READY TO SEND', msg)
        self.assertIn('pay NOTHING', msg)
        self.assertIn('ORGZ', msg)
        self.assertNotIn('ORG1', msg)
        self.assertIn('confirm_policy_fact.py', msg)      # the way out
        self.assertIn(policy_facts.ZERO_CONFIRMED, msg)
        self.assertFalse(self._staged())

    def test_the_drawer_withholds_the_action_with_the_reason(self):
        self._zero()
        _sign_off()
        invoices.generate_batch(JUL, self.org.id)
        detail = invoices.build_detail(JUL, self.org.id, user=self.fin)
        self.assertFalse(detail['can_stage'])
        self.assertIn('ORGZ', detail['stage_blocked_reason'])
        self.assertIn('pay NOTHING', detail['stage_blocked_reason'])

    def test_the_confirmation_act_is_the_way_out_for_an_approved_record(self):
        zero = self._zero()
        _sign_off()
        invoices.generate_batch(JUL, self.org.id)
        with self.assertRaises(ValueError):
            invoices.stage_batch(JUL, self.org.id)
        # An APPROVED record can take no decision - the chain is closed.
        with self.assertRaises(approvals.ApprovalError):
            approvals.decide(zero, self.fin, models.ApprovalDecision.APPROVE,
                             comment=approvals.ZERO_ACK_TOKEN)
        # The act records finance's word on the policy, audited.
        policy_facts.confirm(zero.policy, policy_facts.ZERO_CONFIRMED,
                             'finance mail 12-Aug', actor=self.fin)
        detail = invoices.build_detail(JUL, self.org.id, user=self.fin)
        self.assertTrue(detail['can_stage'])
        self.assertIsNone(detail['stage_blocked_reason'])
        # And the PRINTED row says the same thing (refuter round 2: the
        # gate and the document disagreed - a package marked ready to send
        # carried a row reading 'NOT final').
        zero = models.CommissionRecord.objects.get(pk=zero.pk)
        marker = invoices._zero_marker(
            zero, payout_holds.contribution(zero, None))
        self.assertTrue(marker['explained'])
        self.assertTrue(marker['confirmed'])
        self.assertEqual(marker['label'], 'Nil - confirmed by finance')
        self.assertNotIn('NOT final', marker['note'])
        mis = invoices.partner_mis_document(JUL, self.org.id)
        zero_rows = [r for r in mis['rows'] if r.get('zero')]
        self.assertEqual(zero_rows[0]['zero']['label'],
                         'Nil - confirmed by finance')
        self.assertEqual(mis['zero_payout']['unexplained_rows'], 0)
        invoices.stage_batch(JUL, self.org.id)
        self.assertTrue(self._staged())

    def test_a_token_approvals_decide_wrote_counts(self):
        zero = self._zero()
        approvals.enqueue(zero, actor=self.ops)
        approvals.decide(zero, self.ops, models.ApprovalDecision.APPROVE,
                         comment='finance confirmed the nil - '
                                 + approvals.ZERO_ACK_TOKEN)
        zero.refresh_from_db()
        self.assertTrue(invoices._zero_confirmed(zero))
        self.assertIsNone(invoices._zero_stage_block([zero], None))
        marker = invoices._zero_marker(
            zero, payout_holds.contribution(zero, None))
        self.assertEqual(marker['label'], 'Nil - confirmed by finance')

    def test_an_explained_nil_needs_no_confirmation(self):
        self._zero(explained=True)
        _sign_off()
        invoices.generate_batch(JUL, self.org.id)
        invoices.stage_batch(JUL, self.org.id)
        self.assertTrue(self._staged())

    def test_an_explained_zero_premium_nil_needs_none_either(self):
        # The refuter's trap: the sweep does not count a zero-premium record,
        # so the marker must read 'explained' off the provenance itself.
        record = self._zero_premium(explained=True)
        marker = invoices._zero_marker(
            record, payout_holds.contribution(record, None))
        self.assertTrue(marker['explained'])
        self.assertEqual(marker['label'], 'Nil by rule')
        _sign_off()
        invoices.generate_batch(JUL, self.org.id)
        invoices.stage_batch(JUL, self.org.id)
        self.assertTrue(self._staged())

    def test_an_unconfirmed_zero_premium_is_refused_until_confirmed(self):
        record = self._zero_premium()
        _sign_off()
        invoices.generate_batch(JUL, self.org.id)
        with self.assertRaises(ValueError) as ctx:
            invoices.stage_batch(JUL, self.org.id)
        self.assertIn('ORGZP', str(ctx.exception))
        policy_facts.confirm(record.policy, policy_facts.ZERO_CONFIRMED,
                             'D-24: renewal already paid', actor=self.fin)
        invoices.stage_batch(JUL, self.org.id)
        self.assertTrue(self._staged())

    def test_a_package_without_a_zero_is_untouched(self):
        _sign_off()
        invoices.generate_batch(JUL, self.org.id)
        detail = invoices.build_detail(JUL, self.org.id, user=self.fin)
        self.assertTrue(detail['can_stage'])
        invoices.stage_batch(JUL, self.org.id)
        self.assertTrue(self._staged())

    def test_a_missing_signature_still_reports_before_the_zero(self):
        self._zero()
        _sign_off()
        self.org1.status = models.CommissionStatus.CALCULATED
        self.org1.save(update_fields=['status'])
        invoices.generate_batch(JUL, self.org.id)
        with self.assertRaises(ValueError) as ctx:
            invoices.stage_batch(JUL, self.org.id)
        msg = str(ctx.exception)
        self.assertIn('approval chain', msg)
        self.assertNotIn('pay NOTHING', msg)

    def test_an_unexplained_zero_prints_under_review_until_then(self):
        zero = self._zero()
        marker = invoices._zero_marker(
            zero, payout_holds.contribution(zero, None))
        self.assertFalse(marker['explained'])
        self.assertFalse(marker['confirmed'])
        self.assertEqual(marker['label'], 'Nil - under review')
        self.assertIn('NOT final', marker['note'])

    def test_the_zero_stage_block_reads_the_rows_contribution(self):
        # A paying row is never a zero, whatever else is on the package.
        _sign_off()
        block = invoices._zero_stage_block([self.org1, self.org2], None)
        self.assertIsNone(block)
        zero = self._zero()
        zero.status = models.CommissionStatus.APPROVED
        zero.save(update_fields=['status'])
        block = invoices._zero_stage_block([self.org1, zero], None)
        self.assertIn('1 of 2 payable policies', block)
        self.assertEqual(zero.net_payable, Decimal('0.00'))


class WithheldInFullIsNotAZeroTests(RenewalOnlyPartnerBase):
    """Refuter round 2's trap: a renewal-only partner under a 100% hold
    contributes nil this cycle while every record PAYS; the marker must
    call that 'withheld', explained by the rule, and the stage gate must
    let the (nil) package through - never demand a nil confirmation for
    money the rule will release."""

    def setUp(self):
        super().setUp()
        self.fin = models.User.objects.create_user(
            'wh-fin', password='x', role=models.Role.FINANCE)

    def test_a_full_hold_is_withheld_not_under_review(self):
        _seed_config(hold_pct='100', hold_from=JUL)
        _sign_off()
        invoices.generate_batch(JUL, self.partner.id)
        records = list(models.CommissionRecord.objects.filter(
            policy__partner=self.partner))
        plan = invoices._hold_plan(JUL, records, records)
        for r in records:
            marker = invoices._zero_marker(
                r, payout_holds.contribution(r, plan))
            self.assertIsNotNone(marker)
            self.assertTrue(marker['explained'])
            self.assertEqual(marker['kind'], 'withheld')
            self.assertEqual(marker['label'], 'Nil this cycle - withheld')
            self.assertNotEqual(r.net_payable, Decimal('0.00'))
        self.assertIsNone(invoices._zero_stage_block(records, plan))
        detail = invoices.build_detail(JUL, self.partner.id, user=self.fin)
        self.assertIsNone(detail['stage_blocked_reason'])
        invoices.stage_batch(JUL, self.partner.id)
        self.assertEqual(models.PayoutBatch.objects.get(partner=self.partner)
                         .status, models.PayoutBatchStatus.STAGED)
