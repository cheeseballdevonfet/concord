"""PAYOUT-UNLINK-SCREEN (2026-10-14) - a record taken out of a generated
payout on the record drawer, by Finance, through the audited act
invoices.unlink_member (PAYOUT-UNLINK-1).

Before this the act had no route: a record sent back in approvals whose
figure was already footed into a generated payout could not be corrected
(the run skips a batched record) and taking it out needed a developer.

Fixtures are SYNTHETIC.
"""
from datetime import date
from decimal import Decimal
from unittest import mock

from rest_framework.test import APITestCase

from core import calc_runs, invoices, models, payout_unlink, premium_corrections
from core.tests_invoices import InvoicesTestBase

JUL = date(2026, 7, 1)

# Same patch and same reason as tests_payout_unlink: this module is about
# batch membership; the reconcile-before-generate gate is tested unmocked
# in tests_recon_scope.
_RECON_GATE_OFF = mock.patch.object(
    invoices, 'REQUIRE_RECONCILED_TO_GENERATE', False)


def setUpModule():
    _RECON_GATE_OFF.start()


def tearDownModule():
    _RECON_GATE_OFF.stop()


class ARecordIsTakenOutOfAPayoutOnTheDrawer(InvoicesTestBase, APITestCase):

    def setUp(self):
        super().setUp()
        self.fin = models.User.objects.create_user(
            'unlinkscreenfin', password='x', role=models.Role.FINANCE)
        self.ops = models.User.objects.create_user(
            'unlinkscreenops', password='x', role=models.Role.OPERATIONS)
        invoices.generate_batch(JUL, self.org.id, actor=self.fin)
        self.batch = models.PayoutBatch.objects.get(
            partner=self.org, month=JUL)
        self.member = models.CommissionRecord.objects.filter(
            payout_batch=self.batch).select_related('policy').first()
        self.assertIsNotNone(self.member, 'the fixture must foot a member')
        self.url = '/api/payouts/%d/unlink/' % self.member.pk

    def _payload(self, user, record=None):
        self.client.force_authenticate(user)
        rec = record or self.member
        return self.client.get('/api/payouts/%d/' % rec.pk).data

    def test_the_drawer_payload_says_who_may_and_why_not(self):
        self.assertEqual(self._payload(self.fin)['payout_unlink'], {
            'in_payout': True, 'can_unlink': True, 'blocked': None,
            'batch_id': self.batch.pk, 'batch_status': 'Generated'})
        ops = self._payload(self.ops)['payout_unlink']
        self.assertTrue(ops['in_payout'])
        self.assertFalse(ops['can_unlink'])
        self.assertIsNone(ops['batch_id'])

    def test_a_record_in_no_payout_is_not_offered_the_act(self):
        loose = models.CommissionRecord.objects.filter(
            payout_batch__isnull=True,
            status=models.CommissionStatus.CALCULATED).first()
        self.assertIsNotNone(loose, 'the fixture must leave one unfooted')
        data = self._payload(self.fin, loose)['payout_unlink']
        self.assertFalse(data['in_payout'])
        self.assertFalse(data['can_unlink'])

    def test_finance_takes_it_out_and_the_act_is_audited(self):
        self.client.force_authenticate(self.fin)
        resp = self.client.post(self.url, {
            'reason': 'Net premium on the policy is wrong; correct, then pay'},
            format='json')
        self.assertEqual(resp.status_code, 200, resp.data)
        self.assertEqual(resp.data['batch_id'], self.batch.pk)
        self.assertIn('generate the payout again', resp.data['message'])
        self.member.refresh_from_db()
        self.assertIsNone(self.member.payout_batch_id)
        row = models.AuditLog.objects.get(
            action='payout_batch_member_unlinked')
        self.assertEqual(row.actor, self.fin)
        self.assertIn('correct, then pay', row.after_values['reason'])

    def test_operations_is_refused_before_any_write(self):
        self.client.force_authenticate(self.ops)
        resp = self.client.post(self.url, {'reason': 'wrong premium here'},
                                format='json')
        self.assertEqual(resp.status_code, 403)
        self.member.refresh_from_db()
        self.assertEqual(self.member.payout_batch_id, self.batch.pk)

    def test_no_reason_is_refused_in_the_servers_words(self):
        self.client.force_authenticate(self.fin)
        resp = self.client.post(self.url, {'reason': '  '}, format='json')
        self.assertEqual(resp.status_code, 400)
        self.assertIn('reason is required', resp.data['detail'])
        self.member.refresh_from_db()
        self.assertEqual(self.member.payout_batch_id, self.batch.pk)

    def test_an_approved_member_is_refused_and_the_payload_says_why(self):
        models.CommissionRecord.objects.filter(pk=self.member.pk).update(
            status=models.CommissionStatus.APPROVED)
        self.member.refresh_from_db()
        data = self._payload(self.fin)['payout_unlink']
        self.assertEqual(data['blocked'], payout_unlink.APPROVED_REFUSAL)
        resp = self.client.post(self.url, {'reason': 'wrong premium here'},
                                format='json')
        self.assertEqual(resp.status_code, 400)
        self.assertIn('Approvals are final', resp.data['detail'])
        self.member.refresh_from_db()
        self.assertEqual(self.member.payout_batch_id, self.batch.pk)

    def test_a_staged_payout_is_refused_and_told_to_withdraw(self):
        models.PayoutBatch.objects.filter(pk=self.batch.pk).update(
            status=models.PayoutBatchStatus.STAGED)
        data = self._payload(self.fin)['payout_unlink']
        self.assertIn('Withdraw', data['blocked'])
        resp = self.client.post(self.url, {'reason': 'wrong premium here'},
                                format='json')
        self.assertEqual(resp.status_code, 400)
        self.assertIn('Withdraw', resp.data['detail'])

    def test_an_unknown_record_is_404(self):
        self.client.force_authenticate(self.fin)
        resp = self.client.post('/api/payouts/999999/unlink/',
                                {'reason': 'wrong premium here'},
                                format='json')
        self.assertEqual(resp.status_code, 404)

    def test_the_premium_refusal_names_the_way_out(self):
        """The correction's own refusal on a batched record now points at
        the act that exists, not at a backlog id."""
        blocked = premium_corrections.blocked_reason(self.member.policy)
        self.assertIn('Take out of payout', blocked)
        self.assertNotIn('no route', blocked)

    def test_the_whole_sequence_on_the_screen_routes(self):
        """Take out -> correct the premium -> the run prices it on the
        corrected base -> generate takes it back with the new figure."""
        self.client.force_authenticate(self.fin)
        before = self._payload(self.fin)['premium_correction']
        self.assertIsNotNone(before['blocked'])
        resp = self.client.post(self.url, {'reason': 'premium is wrong'},
                                format='json')
        self.assertEqual(resp.status_code, 200, resp.data)
        after = self._payload(self.fin)['premium_correction']
        self.assertIsNone(after['blocked'])
        old_net = self.member.net_payable
        resp = self.client.post(
            '/api/payouts/%d/correct-premium/' % self.member.pk,
            {'net_premium': '50000.00',
             'reason': 'The policy schedule says 50000'}, format='json')
        self.assertEqual(resp.status_code, 200, resp.data)
        self.member.refresh_from_db()
        self.assertEqual(self.member.status, models.CommissionStatus.HOLD)
        self.assertEqual(self.member.policy.net_premium, Decimal('50000.00'))
        self.assertIsNone(calc_runs.classify(self.member.policy)[0])
        resp = self.client.post('/api/payouts/%d/unlink/' % self.member.pk,
                                {'reason': 'again'}, format='json')
        self.assertEqual(resp.status_code, 400)
        self.assertIn('not in a payout', resp.data['detail'])
        self.assertIsNotNone(old_net)
