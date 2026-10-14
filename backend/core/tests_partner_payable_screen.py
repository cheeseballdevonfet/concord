"""PARTNER-PAYABLE-SCREEN (2026-10-14) - a partner's payout stopped or
restarted on the Partners screen by Finance, through the same audited act
the command set_partner_payable runs (partners.set_payable).

Before this the act had no route: the refusal text told people to use "the
Partners screen", which had no control for it, so stopping a payout waited
for a developer.

Every fixture is SYNTHETIC.
"""
from rest_framework.test import APITestCase

from core import models, partners


def _partner(name='Screen Referrals'):
    return models.Partner.objects.create(
        name=name, partner_type=models.PartnerType.TYPE_1,
        gst_registered=True, tds_basis=models.TdsBasis.ORGANISATION)


class APartnersPayoutIsStoppedOnTheScreen(APITestCase):

    def setUp(self):
        self.fin = models.User.objects.create_user(
            'payfin', password='x', role=models.Role.FINANCE)
        self.ops = models.User.objects.create_user(
            'payops', password='x', role=models.Role.OPERATIONS)
        self.partner = _partner()
        self.url = '/api/partners/%d/payable/' % self.partner.pk

    def test_finance_stops_it_with_the_reason_and_it_is_audited(self):
        self.client.force_authenticate(self.fin)
        resp = self.client.post(self.url, {
            'is_payable': False,
            'reason': 'In-house book, no referral (client mail 2026-08-11)'},
            format='json')
        self.assertEqual(resp.status_code, 200, resp.data)
        self.assertFalse(resp.data['is_payable'])
        self.assertTrue(resp.data['payability']['changed'])
        self.partner.refresh_from_db()
        self.assertFalse(self.partner.is_payable)
        self.assertIn('In-house book', self.partner.non_payable_reason)
        row = models.AuditLog.objects.get(
            action=partners.PAYABILITY_AUDIT_ACTION)
        self.assertEqual(row.actor, self.fin)
        self.assertFalse(row.after_values['is_payable'])

    def test_restarting_clears_the_reason(self):
        partners.set_payable(self.partner, False, reason='In-house book',
                             actor=self.fin)
        self.client.force_authenticate(self.fin)
        resp = self.client.post(self.url, {'is_payable': True},
                                format='json')
        self.assertEqual(resp.status_code, 200, resp.data)
        self.partner.refresh_from_db()
        self.assertTrue(self.partner.is_payable)
        self.assertEqual(self.partner.non_payable_reason, '')

    def test_operations_is_refused_before_any_write(self):
        self.client.force_authenticate(self.ops)
        resp = self.client.post(self.url, {'is_payable': False,
                                           'reason': 'In-house book'},
                                format='json')
        self.assertEqual(resp.status_code, 403)
        self.partner.refresh_from_db()
        self.assertTrue(self.partner.is_payable)

    def test_stopping_without_a_reason_is_refused_in_the_servers_words(self):
        self.client.force_authenticate(self.fin)
        resp = self.client.post(self.url, {'is_payable': False,
                                           'reason': '  '}, format='json')
        self.assertEqual(resp.status_code, 400)
        self.assertIn('reason is REQUIRED', resp.data['detail'])
        self.partner.refresh_from_db()
        self.assertTrue(self.partner.is_payable)

    def test_a_string_is_never_read_as_a_boolean(self):
        """"false" as text is truthy; reading it as payable would restart a
        payout someone meant to stop. Refused, nothing written."""
        partners.set_payable(self.partner, False, reason='In-house book',
                             actor=self.fin)
        self.client.force_authenticate(self.fin)
        for value in ('false', 'true', 0, 1, None):
            resp = self.client.post(self.url, {'is_payable': value,
                                               'reason': 'x'}, format='json')
            self.assertEqual(resp.status_code, 400, value)
        self.partner.refresh_from_db()
        self.assertFalse(self.partner.is_payable)

    def test_an_unknown_partner_is_404(self):
        self.client.force_authenticate(self.fin)
        resp = self.client.post('/api/partners/999999/payable/',
                                {'is_payable': True}, format='json')
        self.assertEqual(resp.status_code, 404)

    def test_the_partner_payload_carries_the_state_for_the_drawer(self):
        partners.set_payable(self.partner, False, reason='In-house book',
                             actor=self.fin)
        self.client.force_authenticate(self.ops)
        data = self.client.get('/api/partners/%d/' % self.partner.pk).data
        self.assertFalse(data['is_payable'])
        self.assertEqual(data['non_payable_reason'], 'In-house book')

    def test_the_role_gate_is_the_money_tier(self):
        self.assertTrue(partners.can_set_payable(self.fin))
        self.assertFalse(partners.can_set_payable(self.ops))
