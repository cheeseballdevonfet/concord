"""AUD-E1-002 (s107 follow-on 45): a policy with a ZERO net premium.

THE HOLE THIS CLOSES. engine.py holds a missing or negative premium; a
premium of exactly 0.00 walks through, and the frozen formula turns a zero
base into a complete all-zero money set at status CALCULATED with an empty
hold reason - a finished-looking nil that the zero SWEEP deliberately does
not count (a zero premium is 'nothing to pay on', not a zero rate). D-24
shows such a zero can be legitimate (a multi-year renewal already paid), so
the answer is HOLD FOR REVIEW at the run site, exactly as D-26 disposes of
the zero-rate case - never a silent 0.00, never a refusal.

Proven here:
  - the guard flags a CALCULATED record on a zero premium and stays silent
    on a paying record, a HOLD and an EXPLAINED zero (a FORCE_NIL rule
    recorded on the record); a NULL premium cannot be stored at all;
  - the run site routes it to HOLD with the prefix + the guard's sentence,
    NULL money, applied_rules kept, and counts it (zero_premium_held);
  - the approval belt refuses an APPROVE on such a record computed before
    the guard existed, and never blocks REJECT / SEND BACK.

Fixtures SYNTHETIC. The predicate reads already-computed records; it
recomputes nothing and imports no engine.
"""
from datetime import date
from decimal import Decimal

from django.test import TestCase

from core import approvals, calc_runs, models, policy_facts, zero_premium_guard
from core.tests_recon import (make_hold_record, make_insurer, make_partner,
                              make_policy)

JUL = date(2026, 7, 1)


def zero_base_record(policy, explained=False):
    """The observed shape: every figure 0.00, status CALCULATED, rate 20 -
    the rate resolved fine, the BASE was zero."""
    applied = None
    if explained:
        applied = {'transaction_gate': {'transaction_type': 'CODE_CHANGE',
                                        'outcome': 'FORCE_NIL',
                                        'authority': 'finance C6'}}
    return models.CommissionRecord.objects.create(
        policy=policy, status=models.CommissionStatus.CALCULATED,
        rate_used=Decimal('20.0000'), gross_referral=Decimal('0.00'),
        gst_amount=Decimal('0.00'), final_referral=Decimal('0.00'),
        tds_pct=Decimal('2.00'), tds_amount=Decimal('0.00'),
        net_payable=Decimal('0.00'), applied_rules=applied)


class ZeroPremiumGuardTests(TestCase):
    def setUp(self):
        self.ins = make_insurer()
        self.partner = make_partner()
        self.batch = models.IngestionBatch.objects.create(
            cycle_month=JUL, source=models.PolicySource.UPLOAD)

    def _policy(self, no, premium='0.00'):
        return make_policy(self.partner, self.ins, policy_no=no,
                           net_premium=premium, batch=self.batch)

    def test_a_zero_premium_calculated_record_is_a_finding(self):
        record = zero_base_record(self._policy('ZP-1'))
        flag = zero_premium_guard.flag_for(record)
        self.assertIsNotNone(flag)
        self.assertIn('Net premium is 0.00', flag['note'])
        self.assertIn('ZP-1', flag['note'])
        self.assertIn('D-24', flag['note'])

    def test_a_paying_record_is_not(self):
        policy = self._policy('ZP-2', premium='34489.00')
        record = models.CommissionRecord.objects.create(
            policy=policy, status=models.CommissionStatus.CALCULATED,
            rate_used=Decimal('10'), gross_referral=Decimal('3448.90'),
            gst_amount=Decimal('0.00'), final_referral=Decimal('3448.90'),
            tds_pct=Decimal('2'), tds_amount=Decimal('68.98'),
            net_payable=Decimal('3379.92'))
        self.assertIsNone(zero_premium_guard.flag_for(record))

    def test_a_hold_is_not(self):
        # (A NULL premium cannot be stored - Policy.net_premium is NOT NULL -
        # so the engine's own None/negative gate is the only other case.)
        held = make_hold_record(self._policy('ZP-3'))
        self.assertIsNone(zero_premium_guard.flag_for(held))

    def test_an_explained_nil_is_not(self):
        record = zero_base_record(self._policy('ZP-5'), explained=True)
        self.assertIsNone(zero_premium_guard.flag_for(record))

    def _rule_record(self, no, value):
        record = zero_base_record(self._policy(no))
        record.applied_rules = {'rules': [
            {'id': 7, 'code': 'PA_FLAT', 'outcome': 'FORCE_RATE',
             'value': value, 'role': 'terminal'}]}
        record.save(update_fields=['applied_rules'])
        return record

    def test_a_flat_rate_rule_does_not_explain_a_zero_base(self):
        # The refuter round's PAYS: a FORCE_RATE 10 rule explains the RATE,
        # not paying nothing. On a zero base it is still a finding.
        self.assertIsNotNone(zero_premium_guard.flag_for(
            self._rule_record('ZP-6', '10.0000')))
        # A rule that forces ZERO is a nil by rule - explained.
        self.assertIsNone(zero_premium_guard.flag_for(
            self._rule_record('ZP-7', '0.0000')))

    def test_a_confirmed_nil_on_the_policy_is_explained(self):
        policy = self._policy('ZP-8')
        record = zero_base_record(policy)
        self.assertIsNotNone(zero_premium_guard.flag_for(record))
        fin = models.User.objects.create_user(
            'fin-zp', password='x', role=models.Role.FINANCE)
        policy_facts.confirm(policy, policy_facts.ZERO_CONFIRMED,
                             'D-24: renewal already paid', actor=fin)
        record = models.CommissionRecord.objects.get(pk=record.pk)
        self.assertIsNone(zero_premium_guard.flag_for(record))

    def test_the_hold_reason_fits_the_column_with_the_longest_number(self):
        record = zero_base_record(self._policy('X' * 100))
        note = zero_premium_guard.flag_for(record)['note']
        self.assertLessEqual(len(calc_runs.ZERO_PREMIUM_HOLD_PREFIX + note),
                             500)
        self.assertIn('confirm_policy_fact.py', note)


class ZeroPremiumRunSiteTests(TestCase):
    def setUp(self):
        self.ins = make_insurer()
        self.partner = make_partner()
        self.batch = models.IngestionBatch.objects.create(
            cycle_month=JUL, source=models.PolicySource.UPLOAD)

    def _policy(self, no, premium='0.00'):
        return make_policy(self.partner, self.ins, policy_no=no,
                           net_premium=premium, batch=self.batch)

    def test_the_run_site_holds_it_with_null_money(self):
        record = zero_base_record(self._policy('ZP-R1'))
        record.applied_rules = {'rate_cell': 'cell-9'}
        record.save(update_fields=['applied_rules'])
        self.assertTrue(calc_runs._hold_zero_premium(record))
        record.refresh_from_db()
        self.assertEqual(record.status, models.CommissionStatus.HOLD)
        self.assertTrue(record.hold_reason.startswith(
            calc_runs.ZERO_PREMIUM_HOLD_PREFIX))
        self.assertIn('Net premium is 0.00', record.hold_reason)
        # The engine's HOLD shape: NULL money, never a fabricated zero; the
        # provenance stays so the triage knows which cell priced it.
        self.assertIsNone(record.net_payable)
        self.assertIsNone(record.rate_used)
        self.assertEqual(record.applied_rules, {'rate_cell': 'cell-9'})

    def test_an_explained_nil_is_left_alone(self):
        record = zero_base_record(self._policy('ZP-R2'), explained=True)
        self.assertFalse(calc_runs._hold_zero_premium(record))
        record.refresh_from_db()
        self.assertEqual(record.status, models.CommissionStatus.CALCULATED)
        self.assertEqual(record.net_payable, Decimal('0.00'))

    def test_the_summary_carries_the_counter(self):
        summary = calc_runs.RunSummary(cycle='2026-07-01')
        d = summary.as_dict()
        self.assertEqual(d['zero_premium_held'], 0)
        self.assertEqual(d['zero_premium_held_ids'], [])


class ZeroPremiumRunTests(TestCase):
    """The counter through the REAL run: a priced grid, a zero premium, the
    engine mints 0.00, the run holds it and counts it (the refuter round's
    coverage gap - the counter wiring was pinned by source order only)."""

    def setUp(self):
        from core.tests_engine import seed_d2_cell, seed_full_config
        seed_full_config()
        self.partner = make_partner('Zero Run Partner',
                                    partner_type=models.PartnerType.TYPE_1,
                                    gst=True,
                                    tds_basis=models.TdsBasis.ORGANISATION)
        slab, _ = models.PartnerSlab.objects.get_or_create(
            code='TYPE_1', defaults=dict(label='Slab TYPE_1'))
        self.partner.partner_slab = slab
        self.partner.save(update_fields=['partner_slab'])
        seed_d2_cell(models.ProductLine.HEALTH, 'TYPE_1', 'S',
                     'Acme Health Insurance Company Ltd', '12')
        self.ins = make_insurer('Acme Health Insurance Company Ltd')
        self.batch = models.IngestionBatch.objects.create(
            cycle_month=JUL, source=models.PolicySource.UPLOAD,
            status=models.IngestionBatchStatus.CONSOLIDATED)

    def _policy(self, no, premium):
        policy = make_policy(self.partner, self.ins, policy_no=no,
                             net_premium=premium, batch=self.batch)
        policy.plan_type = 'Fresh'
        policy.segment = 'S'
        policy.save(update_fields=['plan_type', 'segment'])
        return policy

    def test_the_run_holds_and_counts_a_zero_premium(self):
        zero = self._policy('ZP-RUN-0', '0.00')
        paying = self._policy('ZP-RUN-1', '30000.00')
        summary = calc_runs.run_cycle(JUL)
        held = models.CommissionRecord.objects.get(policy=zero)
        self.assertEqual(held.status, models.CommissionStatus.HOLD)
        self.assertTrue(held.hold_reason.startswith(
            calc_runs.ZERO_PREMIUM_HOLD_PREFIX))
        self.assertIsNone(held.net_payable)
        priced = models.CommissionRecord.objects.get(policy=paying)
        self.assertEqual(priced.status, models.CommissionStatus.CALCULATED)
        self.assertEqual(summary.zero_premium_held, 1)
        self.assertEqual(summary.zero_premium_held_ids, [held.pk])
        self.assertEqual(summary.zero_held, 0)          # not the rate sweep
        self.assertEqual(summary.as_dict()['zero_premium_held'], 1)


class ZeroPremiumApprovalBeltTests(TestCase):
    """A record CALCULATED before the guard existed collects no sign-off."""

    def setUp(self):
        self.ins = make_insurer()
        self.partner = make_partner()
        self.batch = models.IngestionBatch.objects.create(
            cycle_month=JUL, source=models.PolicySource.UPLOAD)
        self.ops = models.User.objects.create_user(
            'ops-zp', password='x', role=models.Role.OPERATIONS)

    def _enqueued(self, no, explained=False):
        policy = make_policy(self.partner, self.ins, policy_no=no,
                             net_premium='0.00', batch=self.batch)
        record = zero_base_record(policy, explained=explained)
        approvals.enqueue(record, actor=self.ops)
        return record

    def test_the_belt_names_the_guard(self):
        self.assertIn(zero_premium_guard, approvals.RUN_SITE_GUARDS)

    def test_approve_is_refused_with_the_guards_sentence(self):
        record = self._enqueued('ZP-B1')
        with self.assertRaises(approvals.ApprovalError) as ctx:
            approvals.decide(record, self.ops, models.ApprovalDecision.APPROVE)
        self.assertIn('Net premium is 0.00', str(ctx.exception))
        record.refresh_from_db()
        self.assertEqual(record.current_step, models.ApprovalStep.OPERATIONS)

    def test_an_explained_nil_approves(self):
        record = self._enqueued('ZP-B2', explained=True)
        approvals.decide(record, self.ops, models.ApprovalDecision.APPROVE)
        record.refresh_from_db()
        self.assertNotEqual(record.current_step, models.ApprovalStep.OPERATIONS)

    def test_send_back_is_never_blocked(self):
        record = self._enqueued('ZP-B3')
        approvals.decide(record, self.ops, models.ApprovalDecision.SEND_BACK,
                         comment='back to the run')
        record.refresh_from_db()
        self.assertEqual(record.current_step, '')
