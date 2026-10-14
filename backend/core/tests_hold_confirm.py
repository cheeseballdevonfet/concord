"""HOLD-CONFIRM-1 (2026-10-07) - Finance confirms ON THE SCREEN the fact
behind two holds: a zero premium that is a nil by rule, and an OD amount
above the net premium that finance pays on as it stands.

WHY. Both holds end only when a fact is recorded on the policy
(core.policy_facts). The only writer was a developer command, so every such
policy waited for a developer, every month. A hold a person is expected to
clear has its way out on the screen, for the role whose decision it is.

THE RULE. On the held record, Finance or Admin gives a reason; the fact is
written by the one audited writer; the NEXT CALCULATION RUN prices it - the
act itself prices nothing. Operations cannot do it.

Fixtures are SYNTHETIC.
"""
from datetime import date
from decimal import Decimal

from django.test import TestCase
from rest_framework.test import APITestCase

from core import (calc_runs, engine, hold_confirm, models, policy_facts,
                  users)
from core.tests_od_base_confirmed import OdBase
from core.tests_recon import make_insurer, make_partner, make_policy

JUL = date(2026, 7, 1)
HOLD = models.CommissionStatus.HOLD
CALCULATED = models.CommissionStatus.CALCULATED
REASON = 'Multi-year renewal, paid in 2025 - Pooja 7-Oct'


class ZeroScenario:
    """A priced grid, a zero-premium policy, the REAL run holds it."""

    def build(self):
        from core.tests_engine import seed_d2_cell, seed_full_config
        seed_full_config()
        self.partner = make_partner('Hold Confirm Partner',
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
        self.fin = models.User.objects.create_user(
            'fin-hc', password='x', role=models.Role.FINANCE)
        self.ops = models.User.objects.create_user(
            'ops-hc', password='x', role=models.Role.OPERATIONS)
        self.zero = self._policy('HC-ZERO', '0.00')
        self.paying = self._policy('HC-PAYS', '30000.00')
        calc_runs.run_cycle(JUL)

    def _policy(self, no, premium):
        policy = make_policy(self.partner, self.ins, policy_no=no,
                             net_premium=premium, batch=self.batch)
        policy.plan_type = 'Fresh'
        policy.segment = 'S'
        policy.save(update_fields=['plan_type', 'segment'])
        return policy

    def record(self, policy=None):
        return models.CommissionRecord.objects.select_related('policy').get(
            policy=policy or self.zero)


class ANilIsConfirmedOnTheHeldRecord(ZeroScenario, TestCase):
    def setUp(self):
        self.build()

    def test_the_held_record_offers_it_to_finance(self):
        rec = self.record()
        self.assertEqual(rec.status, HOLD)
        look = hold_confirm.outlook(rec, self.fin)
        self.assertTrue(look['can_confirm'])
        self.assertEqual([o['kind'] for o in look['options']],
                         [hold_confirm.NIL])
        option = look['options'][0]
        self.assertEqual(option['facts'],
                         [{'label': 'Net premium', 'amount': '0.00'}])
        self.assertIn('correct the file', option['warning'])
        self.assertEqual(look['recorded'], [])

    def test_operations_is_offered_nothing(self):
        look = hold_confirm.outlook(self.record(), self.ops)
        self.assertFalse(look['can_confirm'])
        self.assertEqual(look['options'], [])

    def test_confirming_writes_the_fact_with_who_when_and_why(self):
        rec = self.record()
        result = hold_confirm.confirm(rec.pk, hold_confirm.NIL, self.fin,
                                      REASON)
        self.assertEqual(result['policy_no'], 'HC-ZERO')
        self.zero.refresh_from_db()
        self.assertTrue(policy_facts.zero_confirmed(self.zero))
        value = policy_facts.value(self.zero, policy_facts.ZERO_CONFIRMED)
        self.assertIn(REASON, value)
        self.assertIn('fin-hc', value)
        row = models.AuditLog.objects.get(action=policy_facts.AUDIT_ACTION)
        self.assertEqual(row.actor, self.fin)
        self.assertEqual(row.after_values['note'], REASON)

    def test_it_prices_nothing_the_next_run_does(self):
        rec = self.record()
        hold_confirm.confirm(rec.pk, hold_confirm.NIL, self.fin, REASON)
        rec = self.record()
        self.assertEqual(rec.status, HOLD)
        self.assertIsNone(rec.net_payable)
        look = hold_confirm.outlook(rec, self.fin)
        # RECALIBRATED 2026-10-14 (CONFIRM-UNDO-1): once recorded, the
        # confirmation is no longer offered - its WITHDRAWAL is, the one
        # option left, until a run prices the record.
        self.assertEqual([o['kind'] for o in look['options']],
                         ['withdraw_nil'])
        self.assertEqual(len(look['recorded']), 1)
        self.assertIn('next calculation run', look['recorded'][0])
        calc_runs.run_cycle(JUL)
        rec = self.record()
        self.assertEqual(rec.status, CALCULATED)
        self.assertEqual(rec.net_payable, Decimal('0.00'))
        self.assertEqual(hold_confirm.outlook(rec, self.fin)['recorded'], [])

    def test_a_token_reason_is_refused_and_nothing_is_written(self):
        rec = self.record()
        for reason in ('', '   ', 'ok', 'x' * (hold_confirm.MAX_REASON + 1)):
            with self.assertRaises(hold_confirm.ConfirmRefused):
                hold_confirm.confirm(rec.pk, hold_confirm.NIL, self.fin,
                                     reason)
        self.zero.refresh_from_db()
        self.assertFalse(policy_facts.zero_confirmed(self.zero))
        self.assertEqual(models.AuditLog.objects.filter(
            action=policy_facts.AUDIT_ACTION).count(), 0)

    def test_operations_cannot_confirm(self):
        with self.assertRaises(PermissionError):
            hold_confirm.confirm(self.record().pk, hold_confirm.NIL,
                                 self.ops, REASON)
        self.zero.refresh_from_db()
        self.assertFalse(policy_facts.zero_confirmed(self.zero))

    def test_a_priced_record_has_nothing_to_confirm(self):
        priced = self.record(self.paying)
        self.assertEqual(priced.status, CALCULATED)
        self.assertEqual(hold_confirm.outlook(priced, self.fin)['options'],
                         [])
        with self.assertRaisesMessage(hold_confirm.ConfirmRefused,
                                      'not waiting for that confirmation'):
            hold_confirm.confirm(priced.pk, hold_confirm.NIL, self.fin,
                                 REASON)

    def test_a_record_held_for_another_reason_is_not_offered_a_nil(self):
        rec = self.record()
        rec.hold_reason = 'no rate cell for this insurer'
        rec.save(update_fields=['hold_reason'])
        self.assertEqual(hold_confirm.outlook(rec, self.fin)['options'], [])
        with self.assertRaises(hold_confirm.ConfirmRefused):
            hold_confirm.confirm(rec.pk, hold_confirm.NIL, self.fin, REASON)

    def test_the_wrong_kind_for_the_hold_is_refused(self):
        with self.assertRaises(hold_confirm.ConfirmRefused):
            hold_confirm.confirm(self.record().pk, hold_confirm.OD_BASE,
                                 self.fin, REASON)
        with self.assertRaises(hold_confirm.ConfirmRefused):
            hold_confirm.confirm(self.record().pk, 'anything', self.fin,
                                 REASON)

    def test_who_may(self):
        allowed = {r for r in models.Role.values
                   if hold_confirm.can_confirm(
                       models.User(username='u', role=r, is_active=True))}
        self.assertEqual(allowed, {models.Role.FINANCE, models.Role.ADMIN})
        self.assertIn('payout_confirm_hold', repr(users.permission_matrix()))


class AnOdBaseIsConfirmedOnTheHeldRecord(OdBase):
    def held(self):
        policy = self.policy()
        engine.record_commission(policy)
        return policy, models.CommissionRecord.objects.select_related(
            'policy').get(policy=policy)

    def test_the_marker_is_the_engines_own_sentence(self):
        result = engine.calculate_for_policy(self.policy())
        self.assertEqual(result.status, HOLD)
        self.assertIn(hold_confirm.OD_HOLD_MARKER, result.hold_reason)

    def test_the_held_record_shows_both_figures(self):
        _policy, rec = self.held()
        self.assertEqual(rec.status, HOLD)
        options = hold_confirm.outlook(rec, self.finance)['options']
        self.assertEqual([o['kind'] for o in options],
                         [hold_confirm.OD_BASE])
        self.assertEqual(options[0]['facts'], [
            {'label': 'OD amount', 'amount': '3892.00'},
            {'label': 'Net premium', 'amount': '3298.00'}])

    def test_confirmed_it_prices_on_the_od_at_the_next_calculation(self):
        policy, rec = self.held()
        hold_confirm.confirm(rec.pk, hold_confirm.OD_BASE, self.finance,
                             'Finance pays on the sheet OD - D-79')
        policy.refresh_from_db()
        self.assertTrue(policy_facts.od_base_confirmed(policy))
        row = models.AuditLog.objects.get(action=policy_facts.AUDIT_ACTION)
        self.assertEqual(row.after_values['value'], '3892.00')
        self.assertIn('Finance pays on the sheet OD', row.after_values['note'])
        self.assertIn('fin-od', row.after_values['note'])
        rec.refresh_from_db()
        self.assertEqual(rec.status, HOLD)            # nothing priced yet
        # RECALIBRATED 2026-10-14 (CONFIRM-UNDO-1): once recorded, the
        # confirmation is no longer offered - its WITHDRAWAL is, the one
        # option left, until a run prices the record.
        self.assertEqual(
            [o['kind'] for o in
             hold_confirm.outlook(rec, self.finance)['options']],
            ['withdraw_od_base'])
        engine.record_commission(policy)
        rec.refresh_from_db()
        self.assertEqual(rec.status, CALCULATED)
        self.assertEqual(rec.gross_referral, Decimal('527.73'))

    def test_an_od_hold_is_not_offered_a_nil(self):
        _policy, rec = self.held()
        with self.assertRaises(hold_confirm.ConfirmRefused):
            hold_confirm.confirm(rec.pk, hold_confirm.NIL, self.finance,
                                 REASON)


class AMultiYearPolicyIsReleasedOnItsFullPremium(ZeroScenario, TestCase):
    """MY-FULL-1 (2026-10-12). The August book's `3005/404471821/01/000`
    arrived with plan type 'MultiYear': it read as an unknown type and held
    with no way out but a developer. It now reads as FRESH (D-25), is
    priced on its full premium and HELD by the multi-year guard, and
    Finance releases it on the record - on the full premium, the only base
    Concord can pay (dividing by the term is not built)."""

    def setUp(self):
        self.build()
        self.multi = self._policy('HC-MULTI', '3508.00')
        self.multi.plan_type = 'MultiYear'
        self.multi.save(update_fields=['plan_type'])
        calc_runs.run_cycle(JUL)
        self.rec = self.record(self.multi)

    def test_the_bare_word_holds_as_multi_year_not_as_an_unknown_type(self):
        self.assertEqual(self.rec.status, HOLD)
        self.assertTrue(self.rec.hold_reason.startswith(
            calc_runs.MULTI_YEAR_HOLD_PREFIX), self.rec.hold_reason)
        self.assertNotIn('Unrecognised', self.rec.hold_reason)
        # RECALIBRATED 2026-10-14 (MY-1): the reason named only "Pay on the
        # full premium"; it now names both bases Finance can confirm.
        self.assertIn('premium divided by its term', self.rec.hold_reason)
        self.assertIn('or the full premium', self.rec.hold_reason)
        # The label no longer points at a question that is settled.
        self.assertNotIn('C-04', self.rec.hold_reason)

    def test_finance_is_offered_the_full_premium_and_operations_nothing(self):
        out = hold_confirm.outlook(self.rec, self.fin)
        # RECALIBRATED 2026-10-14 (MY-1): the full premium was the one base
        # on offer; the rule's own base, premium / term, now comes first.
        self.assertEqual([o['kind'] for o in out['options']],
                         [hold_confirm.MULTI_YEAR_DIVIDE,
                          hold_confirm.MULTI_YEAR_FULL])
        option = out['options'][1]
        self.assertEqual(option['button'], 'Pay on the full premium')
        self.assertEqual(option['facts'],
                         [{'label': 'Net premium', 'amount': '3508.00'}])
        self.assertIn('divides a multi-year premium by its term',
                      option['warning'])
        self.assertEqual(hold_confirm.outlook(self.rec, self.ops)['options'],
                         [])

    def test_confirmed_it_prices_on_the_full_premium_at_the_next_run(self):
        hold_confirm.confirm(self.rec.pk, hold_confirm.MULTI_YEAR_FULL,
                             self.fin, 'Paid on full premium - Pooja sheet')
        self.multi.refresh_from_db()
        self.assertTrue(policy_facts.multi_year_full_confirmed(self.multi))
        row = models.AuditLog.objects.get(action=policy_facts.AUDIT_ACTION)
        self.assertEqual(row.after_values['value'], 'FULL_PREMIUM')
        self.assertIn('Paid on full premium', row.after_values['note'])
        self.assertIn('fin-hc', row.after_values['note'])
        self.rec.refresh_from_db()
        self.assertEqual(self.rec.status, HOLD)       # nothing priced yet
        out = hold_confirm.outlook(self.rec, self.fin)
        # RECALIBRATED 2026-10-14 (CONFIRM-UNDO-1): once recorded, the
        # confirmation is no longer offered - its WITHDRAWAL is, the one
        # option left, until a run prices the record.
        self.assertEqual([o['kind'] for o in out['options']],
                         ['withdraw_multi_year_full'])
        self.assertEqual(out['recorded'], [
            'Full premium confirmed - it is priced on the next calculation '
            'run.'])
        calc_runs.run_cycle(JUL)
        self.rec.refresh_from_db()
        self.assertEqual(self.rec.status, CALCULATED)
        # 3508.00 x 12% / 1.18, on the FULL premium.
        self.assertEqual(self.rec.gross_referral, Decimal('356.75'))

    def test_operations_cannot_confirm_it(self):
        with self.assertRaises(PermissionError):
            hold_confirm.confirm(self.rec.pk, hold_confirm.MULTI_YEAR_FULL,
                                 self.ops, 'Paid on full premium - sheet')
        self.multi.refresh_from_db()
        self.assertFalse(policy_facts.multi_year_full_confirmed(self.multi))

    def test_another_hold_is_not_offered_it(self):
        zero = self.record()
        self.assertEqual(
            [o['kind'] for o in hold_confirm.outlook(zero, self.fin)[
                'options']], [hold_confirm.NIL])
        with self.assertRaises(hold_confirm.ConfirmRefused):
            hold_confirm.confirm(zero.pk, hold_confirm.MULTI_YEAR_FULL,
                                 self.fin, 'Paid on full premium - sheet')

    def test_the_fact_is_the_guards_own_attribute(self):
        from core import multi_year_guard
        self.assertEqual(policy_facts.MULTI_YEAR_BASE,
                         multi_year_guard.CONFIRMED_BASE_ATTR)
        self.assertEqual(policy_facts.MULTI_YEAR_FULL_PREMIUM,
                         multi_year_guard.FULL_PREMIUM)

    def test_no_other_base_can_be_recorded(self):
        # RECALIBRATED 2026-10-14 (MY-1): 'DIVIDE_BY_3' was refused because
        # dividing was not built. It is still refused - it is not the
        # recorded shape (DIVIDE_BY_TERM:<years>) - and so is a term out of
        # range; the divide tests below record the real shape.
        for bad in ('DIVIDE_BY_3', 'DIVIDE_BY_TERM:1', 'DIVIDE_BY_TERM:11',
                    'DIVIDE_BY_TERM:x', 'HALF'):
            with self.assertRaises(ValueError) as ctx:
                policy_facts.confirm(self.multi, policy_facts.MULTI_YEAR_BASE,
                                     bad, self.fin)
            self.assertIn('DIVIDE_BY_TERM:<years>', str(ctx.exception))
        self.multi.refresh_from_db()
        self.assertNotIn(policy_facts.MULTI_YEAR_BASE,
                         self.multi.product_attributes or {})


class AMultiYearPolicyIsPaidOnItsPremiumDividedByItsTerm(ZeroScenario,
                                                        TestCase):
    """MY-1 (2026-10-14): finance's rule (D-40) - divide by the term, hold,
    release after review. Finance confirms the term on the held record; the
    next run prices the premium divided by it, rounded to the paisa, with
    the figures the approval belt re-derives the same way."""

    def setUp(self):
        self.build()
        self.multi = self._policy('HC-MULTI', '3508.00')
        self.multi.plan_type = 'MultiYear'
        self.multi.save(update_fields=['plan_type'])
        calc_runs.run_cycle(JUL)
        self.rec = self.record(self.multi)

    def _divide(self, term=3, who=None):
        return hold_confirm.confirm(
            self.rec.pk, hold_confirm.MULTI_YEAR_DIVIDE, who or self.fin,
            'Finance rule D-40: divide by the 3-year term', term=term)

    def test_the_option_asks_for_the_term_and_prefills_it_from_pt(self):
        option = hold_confirm.outlook(self.rec, self.fin)['options'][0]
        self.assertEqual(option['button'], 'Pay on premium / term')
        self.assertEqual(option['term'], {'label': 'Policy term (years)',
                                          'min': 2, 'max': 10, 'value': None})
        self.multi.pt = 3
        self.multi.save(update_fields=['pt'])
        self.rec.refresh_from_db()
        option = hold_confirm.outlook(self.rec, self.fin)['options'][0]
        self.assertEqual(option['term']['value'], 3)

    def test_confirmed_it_prices_on_the_divided_premium(self):
        self._divide(3)
        self.multi.refresh_from_db()
        self.assertEqual(self.multi.product_attributes[
            policy_facts.MULTI_YEAR_BASE], 'DIVIDE_BY_TERM:3')
        self.rec.refresh_from_db()
        self.assertEqual(hold_confirm.outlook(self.rec, self.fin)['recorded'],
                         ['Premium / 3 years confirmed - it is priced on the '
                          'next calculation run.'])
        calc_runs.run_cycle(JUL)
        self.rec.refresh_from_db()
        self.assertEqual(self.rec.status, CALCULATED)
        # 3508.00 / 3 = 1169.33 (to the paisa), x 12% / 1.18 = 118.91.
        self.assertEqual(self.rec.gross_referral, Decimal('118.91'))
        self.assertEqual(self.rec.applied_rules['multi_year_term'],
                         {'term_years': 3, 'base_field': 'net_premium',
                          'full_base': '3508.00', 'divided_base': '1169.33'})
        from core import approvals
        expected, problem = approvals.formula_set(self.rec)
        self.assertIsNone(problem)
        for field in approvals.FORMULA_FIELDS:
            self.assertEqual(getattr(self.rec, field), expected[field], field)

    def test_the_drawer_starts_its_chain_from_the_divided_premium(self):
        from core import serializers
        self._divide(3)
        calc_runs.run_cycle(JUL)
        self.rec.refresh_from_db()
        base = serializers.PayoutDetailSerializer(self.rec).data['calc_base']
        self.assertEqual(base, {'field': 'multi_year_divided',
                                'label': 'Net premium / 3 years (multi-year)',
                                'value': '1169.33'})

    def test_a_term_that_is_not_the_files_pt_is_refused(self):
        self.multi.pt = 5
        self.multi.save(update_fields=['pt'])
        self.rec.refresh_from_db()
        with self.assertRaisesMessage(hold_confirm.ConfirmRefused,
                                      'term of 5 years (PT); 3 was entered'):
            self._divide(3)

    def test_a_term_out_of_range_or_not_whole_is_refused(self):
        for bad in (None, '', 1, 11, '2.5', 'three'):
            with self.assertRaises(hold_confirm.ConfirmRefused):
                self._divide(bad)
        self.multi.refresh_from_db()
        self.assertNotIn(policy_facts.MULTI_YEAR_BASE,
                         self.multi.product_attributes or {})

    def test_a_later_pt_that_disagrees_holds_it_again(self):
        self._divide(3)
        self.multi.pt = 4
        self.multi.save(update_fields=['pt'])
        calc_runs.run_cycle(JUL)
        self.rec.refresh_from_db()
        self.assertEqual(self.rec.status, HOLD)
        self.assertTrue(self.rec.hold_reason.startswith(
            calc_runs.MULTI_YEAR_HOLD_PREFIX))

    def test_operations_cannot_confirm_it(self):
        with self.assertRaises(PermissionError):
            self._divide(3, who=self.ops)

    def test_the_endpoint_carries_the_term(self):
        from rest_framework.test import APIClient
        client = APIClient()
        client.force_authenticate(self.fin)
        url = '/api/payouts/%d/confirm-hold/' % self.rec.pk
        resp = client.post(url, {'kind': 'multi_year_divide',
                                 'reason': 'Finance rule D-40: 3-year term',
                                 'term': 3}, format='json')
        self.assertEqual(resp.status_code, 200, resp.data)
        self.multi.refresh_from_db()
        self.assertEqual(self.multi.product_attributes[
            policy_facts.MULTI_YEAR_BASE], 'DIVIDE_BY_TERM:3')

    def test_the_confirmation_can_be_withdrawn(self):
        self._divide(3)
        calc_runs.run_cycle(JUL)
        self.rec.refresh_from_db()
        out = hold_confirm.outlook(self.rec, self.fin)
        self.assertEqual([o['kind'] for o in out['options']],
                         ['withdraw_multi_year_full'])
        self.assertEqual(out['options'][0]['button'],
                         'Withdraw multi-year base')
        hold_confirm.confirm(self.rec.pk, 'withdraw_multi_year_full',
                             self.fin, 'Confirmed on the wrong term')
        self.rec.refresh_from_db()
        self.assertEqual(self.rec.status, HOLD)
        from core import serializers
        base = serializers.PayoutDetailSerializer(self.rec).data['calc_base']
        self.assertEqual(base['field'], 'net_premium')
        self.assertEqual(base['value'], '3508.00')


class OneOfTwoPayableCopiesIsPaidOnScreen(ZeroScenario, TestCase):
    """TWIN-PAYABLE-1 (2026-10-14). One policy number under two PAYABLE
    partners in one month, same premium: both copies used to price. Both
    now hold, and Finance names the copy that is paid ("Pay this copy");
    the other stays held."""

    def setUp(self):
        self.build()
        twin_partner = make_partner(
            'Twin Partner', partner_type=models.PartnerType.TYPE_1,
            gst=True, tds_basis=models.TdsBasis.ORGANISATION)
        twin_partner.partner_slab = self.partner.partner_slab
        twin_partner.save(update_fields=['partner_slab'])
        self.twin = make_policy(twin_partner, self.ins, policy_no='HC-PAYS',
                                net_premium='30000.00', batch=self.batch,
                                issue_date=date(2026, 7, 2))
        self.twin.plan_type = 'Fresh'
        self.twin.segment = 'S'
        self.twin.save(update_fields=['plan_type', 'segment'])
        calc_runs.run_cycle(JUL)
        self.mine = self.record(self.paying)
        self.theirs = self.record(self.twin)

    def test_both_copies_hold_on_the_twin_rule(self):
        for rec in (self.mine, self.theirs):
            self.assertEqual(rec.status, HOLD)
            self.assertTrue(rec.hold_reason.startswith(
                calc_runs.TWIN_PREMIUM_HOLD_PREFIX), rec.hold_reason)

    def test_finance_is_offered_pay_this_copy(self):
        out = hold_confirm.outlook(self.mine, self.fin)
        self.assertEqual([o['kind'] for o in out['options']],
                         [hold_confirm.TWIN_BASE])
        option = out['options'][0]
        self.assertEqual(option['button'], 'Pay this copy')
        self.assertEqual(option['facts'][0]['amount'], '30000.00')
        self.assertIn('Twin Partner', option['facts'][1]['label'])
        self.assertEqual(hold_confirm.outlook(self.mine, self.ops)['options'],
                         [])

    def test_the_confirmed_copy_prices_and_the_other_stays_held(self):
        hold_confirm.confirm(self.mine.pk, hold_confirm.TWIN_BASE, self.fin,
                             'Finance: Hold Confirm Partner is paid')
        self.paying.refresh_from_db()
        self.assertTrue(policy_facts.twin_base_confirmed(self.paying))
        self.mine.refresh_from_db()
        self.assertEqual(hold_confirm.outlook(self.mine, self.fin)['recorded'],
                         ['This copy is confirmed as the one paid - it is '
                          'priced on the next calculation run.'])
        calc_runs.run_cycle(JUL)
        self.mine.refresh_from_db()
        self.theirs.refresh_from_db()
        self.assertEqual(self.mine.status, CALCULATED)
        self.assertEqual(self.theirs.status, HOLD)


class AWrongConfirmationIsWithdrawnOnScreen(ZeroScenario, TestCase):
    """CONFIRM-UNDO-1 (2026-10-14). A confirmation recorded in error used to
    stay until a developer cleared it - and the record it priced could go on
    to approval. Finance now withdraws it on the record, with a reason; the
    record goes back on hold at once and the next run checks it afresh."""

    def setUp(self):
        self.build()
        rec = self.record()
        hold_confirm.confirm(rec.pk, hold_confirm.NIL, self.fin, REASON)
        calc_runs.run_cycle(JUL)
        self.rec = self.record()

    def test_a_priced_record_offers_the_withdrawal(self):
        self.assertEqual(self.rec.status, CALCULATED)
        out = hold_confirm.outlook(self.rec, self.fin)
        self.assertEqual([o['kind'] for o in out['options']], ['withdraw_nil'])
        self.assertEqual(out['options'][0]['button'], 'Withdraw nil')
        self.assertEqual(hold_confirm.outlook(self.rec, self.ops)['options'],
                         [])

    def test_withdrawing_clears_the_fact_and_holds_the_record_now(self):
        result = hold_confirm.confirm(
            self.rec.pk, 'withdraw_nil', self.fin,
            'Wrong: the premium is missing, not nil')
        self.assertIn('back on hold', result['message'])
        self.zero.refresh_from_db()
        self.assertFalse(policy_facts.zero_confirmed(self.zero))
        row = (models.AuditLog.objects
               .filter(action=policy_facts.AUDIT_ACTION).order_by('-id')[0])
        self.assertTrue(row.after_values['cleared'])
        self.assertIn('Wrong: the premium is missing', row.after_values['note'])
        self.assertIn('fin-hc', row.after_values['note'])
        self.rec.refresh_from_db()
        self.assertEqual(self.rec.status, HOLD)
        self.assertIsNone(self.rec.net_payable)
        self.assertTrue(self.rec.hold_reason.startswith(
            hold_confirm.WITHDRAWN_HOLD_PREFIX))
        # The next run checks it from the start: the zero-premium hold.
        calc_runs.run_cycle(JUL)
        self.rec.refresh_from_db()
        self.assertEqual(self.rec.status, HOLD)
        self.assertTrue(self.rec.hold_reason.startswith(
            calc_runs.ZERO_PREMIUM_HOLD_PREFIX), self.rec.hold_reason)

    def test_not_once_the_record_is_in_the_approval_chain(self):
        from core import approvals
        approvals.enqueue(self.rec, actor=self.ops)
        self.rec.refresh_from_db()
        self.assertEqual(hold_confirm.outlook(self.rec, self.fin)['options'],
                         [])
        with self.assertRaises(hold_confirm.ConfirmRefused):
            hold_confirm.confirm(self.rec.pk, 'withdraw_nil', self.fin,
                                 'Wrong: the premium is missing, not nil')
        self.zero.refresh_from_db()
        self.assertTrue(policy_facts.zero_confirmed(self.zero))

    def test_operations_cannot_withdraw(self):
        with self.assertRaises(PermissionError):
            hold_confirm.confirm(self.rec.pk, 'withdraw_nil', self.ops,
                                 'Wrong: the premium is missing, not nil')
        self.zero.refresh_from_db()
        self.assertTrue(policy_facts.zero_confirmed(self.zero))

    def test_a_confirmation_that_is_not_there_cannot_be_withdrawn(self):
        with self.assertRaises(hold_confirm.ConfirmRefused):
            hold_confirm.confirm(self.rec.pk, 'withdraw_od_base', self.fin,
                                 'Wrong: the premium is missing, not nil')


class TheEndpoint(ZeroScenario, APITestCase):
    def setUp(self):
        self.build()
        self.rec = self.record()
        self.url = '/api/payouts/%d/confirm-hold/' % self.rec.pk

    def test_the_drawer_payload_carries_the_outlook(self):
        self.client.force_authenticate(self.fin)
        data = self.client.get('/api/payouts/%d/' % self.rec.pk).data
        self.assertTrue(data['hold_confirm']['can_confirm'])
        self.assertEqual(data['hold_confirm']['options'][0]['kind'], 'nil')
        self.client.force_authenticate(self.ops)
        data = self.client.get('/api/payouts/%d/' % self.rec.pk).data
        self.assertFalse(data['hold_confirm']['can_confirm'])
        self.assertEqual(data['hold_confirm']['options'], [])

    def test_finance_confirms(self):
        self.client.force_authenticate(self.fin)
        resp = self.client.post(self.url, {'kind': 'nil', 'reason': REASON},
                                format='json')
        self.assertEqual(resp.status_code, 200, resp.data)
        self.assertIn('calculation', resp.data['message'])
        self.zero.refresh_from_db()
        self.assertTrue(policy_facts.zero_confirmed(self.zero))

    def test_operations_is_refused_before_any_write(self):
        self.client.force_authenticate(self.ops)
        resp = self.client.post(self.url, {'kind': 'nil', 'reason': REASON},
                                format='json')
        self.assertEqual(resp.status_code, 403)
        self.zero.refresh_from_db()
        self.assertFalse(policy_facts.zero_confirmed(self.zero))

    def test_no_reason_is_a_400_in_the_servers_words(self):
        self.client.force_authenticate(self.fin)
        resp = self.client.post(self.url, {'kind': 'nil', 'reason': ' '},
                                format='json')
        self.assertEqual(resp.status_code, 400)
        self.assertIn('Give the reason', resp.data['detail'])

    def test_an_unknown_record_is_a_404(self):
        self.client.force_authenticate(self.fin)
        resp = self.client.post('/api/payouts/999999/confirm-hold/',
                                {'kind': 'nil', 'reason': REASON},
                                format='json')
        self.assertEqual(resp.status_code, 404)
