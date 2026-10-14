"""PREM-FIX-1 (s107 follow-on 46): correcting the pricing base of a
consolidated policy - the route the platform did not have.

THE HOLE THIS CLOSES. The front door is one-way by design: consolidate
CREATES a policy and never updates one, the admin is read-only, no API
writes a policy, and a corrected re-upload of the same identity is HELD as
a conflict. Right for a book - but a stored premium that is WRONG then had
no exit, and the s107 follow-on 45 twin-premium hold named that exit in its
own reason (FM-13: a refusal must name a path that exists).

WHAT THE SECOND REFUTER ROUND CHANGED (s107 follow-on 46). The first
version refused three states by hand and named exits that do not exist -
SEND BACK from APPROVED (terminal), withdraw for a batched record (a status
act that unlinks nobody) - and it ALLOWED the one state that silently pays:
a record whose reconciliation is VERIFIED is never recomputed by the run,
so a corrected base would have left its figures on the old premium for
good while the twin-premium hold that was protecting it lifted. Now the
refusal IS the run's own predicate (calc_runs.classify), and a correction
that is allowed HOLDS the record it invalidated.

Proven here, with the routes DRIVEN rather than quoted:
  - the correction moves only the pricing fields, audited with the reason,
    stamped on the policy, and the identity does not move;
  - the record it invalidates is HELD with the change named and NULL money,
    and a real calculation run then recomputes it;
  - a record the run would SKIP is refused - approved, rejected, in the
    chain, batched, reconciliation-verified - and the tests DRIVE the
    named routes to show which exist (send back does; un-approve and
    unlink do not, and the refusals say so);
  - six input refusals write nothing;
  - a re-upload of the OLD file is a HELD identity conflict, a corrected
    one is a DUPLICATE.

Fixtures SYNTHETIC.
"""
from datetime import date
from decimal import Decimal

from django.test import TestCase

from core import (approvals, calc_runs, ingestion, invoices, models,
                  policy_facts, premium_corrections, twin_premium_guard)
from core.tests_ingestion import row, seed_insurer, seed_partner, stage
from core.tests_recon import (make_calc_record, make_insurer, make_partner,
                              make_policy)

JUL = date(2026, 7, 1)


class CorrectPremiumTests(TestCase):
    def setUp(self):
        self.ins = make_insurer()
        self.partner = make_partner('Payable Partner')
        self.other = make_partner('Other Partner')
        self.actor = models.User.objects.create_user(
            'fin-prem', password='x', role=models.Role.FINANCE)
        self.batch = models.IngestionBatch.objects.create(
            cycle_month=JUL, source=models.PolicySource.UPLOAD)
        self.policy = make_policy(self.partner, self.ins, policy_no='PF-9',
                                  net_premium='12446.44', batch=self.batch)

    def test_the_base_moves_and_the_identity_does_not(self):
        before_key = self.policy.dedup_key
        result = premium_corrections.correct_premium(
            self.policy, {'net_premium': '12760.00'},
            'her 25-Aug file row 812: the other copy carried the right figure',
            actor=self.actor)
        self.policy.refresh_from_db()
        self.assertEqual(self.policy.net_premium, Decimal('12760.00'))
        self.assertEqual(self.policy.dedup_key, before_key)
        self.assertEqual(result['changed']['net_premium']['from'],
                         Decimal('12446.44'))
        self.assertFalse(result['record_held'])          # no record here
        row_ = models.AuditLog.objects.get(
            action=premium_corrections.AUDIT_ACTION)
        self.assertEqual(row_.actor, self.actor)
        self.assertEqual(row_.entity_id, str(self.policy.pk))
        self.assertEqual(row_.before_values['fields']['net_premium'],
                         '12446.44')
        self.assertEqual(row_.after_values['fields']['net_premium'],
                         '12760.00')
        self.assertIn('row 812', row_.after_values['reason'])
        stamp = policy_facts.value(self.policy, policy_facts.PREMIUM_CORRECTED)
        self.assertIn('12446.44 -> 12760.00', stamp)
        # A platform attribute: no content signature sees it.
        self.assertEqual(
            ingestion.client_attributes(self.policy.product_attributes), {})

    def test_the_motor_od_base_is_correctable_too(self):
        premium_corrections.correct_premium(
            self.policy, {'od_amount': '8500.00'}, 'OD cell was GST-inclusive',
            actor=self.actor)
        self.policy.refresh_from_db()
        self.assertEqual(self.policy.od_amount, Decimal('8500.00'))

    def test_a_corrected_figure_is_stored_in_the_blessed_rounding(self):
        # D-06 / D-1: a STORED money figure rounds HALF_UP, the same mode the
        # front door writes with. (The audit gate's bare-quantize check
        # caught this on the first version - half-even would give 100.00.)
        premium_corrections.correct_premium(
            self.policy, {'net_premium': '100.005'}, 'r', actor=self.actor)
        self.policy.refresh_from_db()
        self.assertEqual(self.policy.net_premium, Decimal('100.01'))

    def test_refusals_write_nothing(self):
        for changes, reason, actor, needle in (
                ({'net_premium': '-1.00'}, 'r', self.actor, 'negative'),
                ({'net_premium': '12446.44'}, 'r', self.actor, 'already holds'),
                ({'customer_name': 'X'}, 'r', self.actor, 'Not correctable'),
                ({'net_premium': '1.00'}, '   ', self.actor, 'REASON'),
                ({'net_premium': '1.00'}, 'r', None, 'actor'),
                ({}, 'r', self.actor, 'Nothing to correct')):
            with self.assertRaises(ValueError) as ctx:
                premium_corrections.correct_premium(
                    self.policy, changes, reason, actor=actor)
            self.assertIn(needle, str(ctx.exception))
        self.policy.refresh_from_db()
        self.assertEqual(self.policy.net_premium, Decimal('12446.44'))
        self.assertFalse(models.AuditLog.objects.filter(
            action=premium_corrections.AUDIT_ACTION).exists())

    def test_a_stale_record_is_HELD_with_the_change_named(self):
        record = make_calc_record(self.policy, net_payable='1960.00')
        result = premium_corrections.correct_premium(
            self.policy, {'net_premium': '12760.00'},
            'the other copy is right', actor=self.actor)
        self.assertTrue(result['record_held'])
        record.refresh_from_db()
        self.assertEqual(record.status, models.CommissionStatus.HOLD)
        self.assertTrue(record.hold_reason.startswith(
            premium_corrections.HOLD_PREFIX))
        self.assertIn('12446.44 -> 12760.00', record.hold_reason)
        # The engine's HOLD shape: NULL money, so nothing pays on a figure
        # derived from the old base.
        self.assertIsNone(record.net_payable)
        self.assertIsNone(record.rate_used)
        self.assertIn('recomputes it', result['record_note'])

    def test_and_a_real_run_then_recomputes_that_record(self):
        # The promise the note makes, driven: the run does reach it.
        record = make_calc_record(self.policy)
        premium_corrections.correct_premium(
            self.policy, {'net_premium': '12760.00'}, 'r', actor=self.actor)
        self.assertEqual(calc_runs.classify(self.policy), (None, False))
        self.batch.status = models.IngestionBatchStatus.CONSOLIDATED
        self.batch.save(update_fields=['status'])
        summary = calc_runs.run_cycle(JUL)
        self.assertEqual(summary.skipped_total, 0)
        record.refresh_from_db()
        # No grid in this fixture, so it recomputes to a HOLD - what matters
        # is that the run TOUCHED it and the base-corrected wording is gone.
        self.assertNotIn(premium_corrections.HOLD_PREFIX, record.hold_reason)

    def test_it_lifts_the_twin_premium_hold_when_the_copies_agree(self):
        # RECALIBRATED 2026-10-14 (TWIN-PAYABLE-1): agreeing premiums lift
        # the twin hold only where the other copy is in-house and not
        # payable (D-04) - two PAYABLE partners still hold (one policy,
        # one partner paid). The twin here is the in-house copy.
        self.other.is_payable = False
        self.other.non_payable_reason = 'in-house - no payout (D-04)'
        self.other.save(update_fields=['is_payable', 'non_payable_reason'])
        twin = make_policy(self.other, self.ins, policy_no='PF-9',
                           net_premium='12760.00', batch=self.batch,
                           issue_date=date(2026, 6, 30))
        record = make_calc_record(self.policy)
        self.assertIsNotNone(twin_premium_guard.flag_for(record))
        premium_corrections.correct_premium(
            self.policy, {'net_premium': '12760.00'},
            'the other copy is right', actor=self.actor)
        record.refresh_from_db()
        # It is HELD on the correction, and when the run recomputes it the
        # twin guard no longer has anything to say (the copies agree).
        self.assertEqual(record.status, models.CommissionStatus.HOLD)
        record.status = models.CommissionStatus.CALCULATED
        record.rate_used = Decimal('20')
        record.gross_referral = Decimal('100.00')
        record.gst_amount = Decimal('0.00')
        record.final_referral = Decimal('100.00')
        record.tds_pct = Decimal('10')
        record.tds_amount = Decimal('10.00')
        record.net_payable = Decimal('90.00')
        record.save()
        self.assertIsNone(twin_premium_guard.flag_for(record))
        self.assertEqual(twin.net_premium, Decimal('12760.00'))


class TheRunsOwnSkipSetIsTheRefusalTests(TestCase):
    """Every state the run SKIPS is refused, and the refusal tells the truth
    about whether a route exists - DRIVEN, not quoted (the s107 follow-on 46
    refuters found the first version naming two routes that do not)."""

    def setUp(self):
        self.ins = make_insurer()
        self.partner = make_partner('Payable Partner')
        self.actor = models.User.objects.create_user(
            'fin-prem2', password='x', role=models.Role.FINANCE)
        self.ops = models.User.objects.create_user(
            'ops-prem', password='x', role=models.Role.OPERATIONS)
        self.batch = models.IngestionBatch.objects.create(
            cycle_month=JUL, source=models.PolicySource.UPLOAD)
        self.policy = make_policy(self.partner, self.ins, policy_no='PF-8',
                                  net_premium='12446.44', batch=self.batch)
        self.record = make_calc_record(self.policy)

    def _refused(self, needle):
        with self.assertRaises(ValueError) as ctx:
            premium_corrections.correct_premium(
                self.policy, {'net_premium': '12760.00'}, 'r',
                actor=self.actor)
        self.assertIn(needle, str(ctx.exception))
        self.policy.refresh_from_db()
        self.assertEqual(self.policy.net_premium, Decimal('12446.44'))
        return str(ctx.exception)

    def test_the_refusal_map_covers_every_skip_reason_the_run_has(self):
        # A reason the run grows and this map does not know must not be
        # waved through: the map is checked against calc_runs' own tuple.
        known = set(premium_corrections._REFUSALS) | {
            calc_runs.SKIP_NON_PAYABLE}
        self.assertEqual(set(calc_runs.SKIP_REASONS), known)

    def test_approved_is_refused_and_the_dead_end_is_stated(self):
        self.record.status = models.CommissionStatus.APPROVED
        self.record.current_step = ''
        self.record.save(update_fields=['status', 'current_step'])
        msg = self._refused('APPROVED')
        self.assertIn('terminal', msg)
        self.assertNotIn('SEND BACK', msg)         # the route that is not
        # DRIVEN: the platform really has no way back from APPROVED.
        with self.assertRaises(approvals.ApprovalError):
            approvals.enqueue(self.record, actor=self.ops)
        with self.assertRaises(approvals.ApprovalError):
            approvals.decide(self.record, self.ops,
                             models.ApprovalDecision.SEND_BACK)
        self.assertEqual(calc_runs.classify(self.policy)[0],
                         calc_runs.SKIP_APPROVED)

    def test_rejected_is_refused(self):
        self.record.status = models.CommissionStatus.REJECTED
        self.record.save(update_fields=['status'])
        self._refused('REJECTED')

    def test_in_the_chain_is_refused_and_send_back_IS_the_route(self):
        approvals.enqueue(self.record, actor=self.ops)
        msg = self._refused('approval chain')
        self.assertIn('SEND BACK', msg)
        # DRIVEN: send back at the first step returns it to the run (D-10),
        # and then the correction is accepted.
        approvals.decide(self.record, self.ops,
                         models.ApprovalDecision.SEND_BACK, comment='back')
        self.record.refresh_from_db()
        self.assertEqual(self.record.current_step, '')
        self.assertIsNone(premium_corrections.blocked_reason(self.policy))
        premium_corrections.correct_premium(
            self.policy, {'net_premium': '12760.00'}, 'r', actor=self.actor)
        self.policy.refresh_from_db()
        self.assertEqual(self.policy.net_premium, Decimal('12760.00'))

    def test_batched_is_refused_and_withdraw_does_not_unlink(self):
        batch = models.PayoutBatch.objects.create(
            month=JUL, partner=self.partner, run_no=1,
            status=models.PayoutBatchStatus.STAGED,
            total_gross_referral=Decimal('1000.00'),
            total_gst=Decimal('180.00'), total_tds=Decimal('20.00'),
            total_net_payable=Decimal('1160.00'))
        self.record.payout_batch = batch
        self.record.save(update_fields=['payout_batch'])
        msg = self._refused('payout batch')
        self.assertIn('does NOT unlink', msg)
        # DRIVEN: withdrawing really does leave the member linked, so the
        # refusal is right not to send anyone down that road.
        invoices.withdraw_batch(JUL, self.partner.id, actor=self.actor)
        self.record.refresh_from_db()
        self.assertEqual(self.record.payout_batch_id, batch.pk)
        self.assertIsNotNone(premium_corrections.blocked_reason(self.policy))

    def test_a_verified_reconciliation_is_refused(self):
        # The one the first version let through: the run protects a matched
        # record for good, so a corrected base would never reach its money.
        run = models.ReconciliationRun.objects.create(cycle_month=JUL)
        models.ReconciliationItem.objects.create(
            run=run, commission_record=self.record, cycle_month=JUL,
            match_result=models.MatchResult.MATCHED)
        self.assertEqual(calc_runs.classify(self.policy)[0],
                         calc_runs.SKIP_RECON_VERIFIED)
        msg = self._refused('VERIFIED reconciliation')
        self.assertIn('never recomputes', msg)

    def test_a_non_payable_partners_policy_is_allowed(self):
        # Nothing is ever computed for an in-house row (D-04), so nothing
        # can go stale - the one skip that is safe to correct through.
        self.record.delete()
        self.partner.is_payable = False
        self.partner.non_payable_reason = 'in-house (D-04)'
        self.partner.save(update_fields=['is_payable', 'non_payable_reason'])
        self.policy.refresh_from_db()
        self.assertEqual(calc_runs.classify(self.policy)[0],
                         calc_runs.SKIP_NON_PAYABLE)
        self.assertIsNone(premium_corrections.blocked_reason(self.policy))
        premium_corrections.correct_premium(
            self.policy, {'net_premium': '12760.00'}, 'r', actor=self.actor)
        self.policy.refresh_from_db()
        self.assertEqual(self.policy.net_premium, Decimal('12760.00'))


class ReUploadAfterACorrectionTests(TestCase):
    """The front door's verdict on the OLD file and on a corrected one."""

    def setUp(self):
        seed_insurer()
        seed_partner()
        self.actor = models.User.objects.create_user(
            'fin-prem3', password='x', role=models.Role.FINANCE)
        batch = stage([row(policy_no='RU-1', net='12446.44')])
        ingestion.consolidate_batch(batch)
        self.policy = models.Policy.objects.get(policy_no='RU-1')
        premium_corrections.correct_premium(
            self.policy, {'net_premium': '12760.00'}, 'corrected at source',
            actor=self.actor)

    def test_the_old_file_is_a_loud_identity_conflict(self):
        again = stage([row(policy_no='RU-1', net='12446.44')])
        r = again.rows.get()
        self.assertEqual(r.status, models.IngestionRowStatus.HELD)
        self.assertIn('conflict', r.reason.lower())

    def test_a_corrected_file_is_a_duplicate(self):
        again = stage([row(policy_no='RU-1', net='12760.00')])
        self.assertEqual(again.rows.get().status,
                         models.IngestionRowStatus.DUPLICATE)
