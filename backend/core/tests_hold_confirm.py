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
        self.assertEqual(look['options'], [])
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
        self.assertEqual(
            hold_confirm.outlook(rec, self.finance)['options'], [])
        engine.record_commission(policy)
        rec.refresh_from_db()
        self.assertEqual(rec.status, CALCULATED)
        self.assertEqual(rec.gross_referral, Decimal('527.73'))

    def test_an_od_hold_is_not_offered_a_nil(self):
        _policy, rec = self.held()
        with self.assertRaises(hold_confirm.ConfirmRefused):
            hold_confirm.confirm(rec.pk, hold_confirm.NIL, self.finance,
                                 REASON)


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
