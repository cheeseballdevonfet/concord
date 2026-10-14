"""PREM-FIX-SCREEN (2026-10-14) - a loaded policy's premium or OD corrected
on the payout drawer by Finance, through the same audited act the command
scripts/correct_policy_premium.py runs (premium_corrections.correct_premium).

Before this the act had no route: a wrong premium waited for a developer.

Fixtures are SYNTHETIC.
"""
from datetime import date

from rest_framework.test import APITestCase

from core import calc_runs, models, premium_corrections
from core.tests_hold_confirm import ZeroScenario

JUL = date(2026, 7, 1)


class APremiumIsCorrectedOnTheDrawer(ZeroScenario, APITestCase):
    def setUp(self):
        self.build()
        self.rec = self.record(self.paying)
        self.url = '/api/payouts/%d/correct-premium/' % self.rec.pk

    def test_the_drawer_payload_says_who_may_and_why_not(self):
        self.client.force_authenticate(self.fin)
        data = self.client.get('/api/payouts/%d/' % self.rec.pk).data
        self.assertEqual(data['premium_correction'],
                         {'can_correct': True, 'blocked': None,
                          'net_premium': '30000.00', 'od_amount': None})
        self.client.force_authenticate(self.ops)
        data = self.client.get('/api/payouts/%d/' % self.rec.pk).data
        self.assertFalse(data['premium_correction']['can_correct'])
        self.assertIsNone(data['premium_correction']['net_premium'])

    def test_finance_corrects_and_the_record_holds_until_the_run(self):
        self.client.force_authenticate(self.fin)
        resp = self.client.post(self.url, {
            'net_premium': '25000.00',
            'reason': 'File had 30000; the policy schedule says 25000'},
            format='json')
        self.assertEqual(resp.status_code, 200, resp.data)
        self.assertEqual(resp.data['changed'],
                         {'net_premium': {'from': '30000.00',
                                          'to': '25000.00'}})
        self.assertIn('on hold until the next calculation run',
                      resp.data['message'])
        self.paying.refresh_from_db()
        self.assertEqual(str(self.paying.net_premium), '25000.00')
        self.rec.refresh_from_db()
        self.assertEqual(self.rec.status, models.CommissionStatus.HOLD)
        row = models.AuditLog.objects.get(
            action=premium_corrections.AUDIT_ACTION)
        self.assertEqual(row.actor, self.fin)
        self.assertIn('policy schedule', row.after_values['reason'])
        calc_runs.run_cycle(JUL)
        self.rec.refresh_from_db()
        self.assertEqual(self.rec.status, models.CommissionStatus.CALCULATED)

    def test_operations_is_refused_before_any_write(self):
        self.client.force_authenticate(self.ops)
        resp = self.client.post(self.url, {'net_premium': '25000.00',
                                           'reason': 'x'}, format='json')
        self.assertEqual(resp.status_code, 403)
        self.paying.refresh_from_db()
        self.assertEqual(str(self.paying.net_premium), '30000.00')

    def test_no_reason_or_no_change_is_refused_in_the_servers_words(self):
        self.client.force_authenticate(self.fin)
        resp = self.client.post(self.url, {'net_premium': '25000.00',
                                           'reason': ' '}, format='json')
        self.assertEqual(resp.status_code, 400)
        self.assertIn('REASON', resp.data['detail'])
        resp = self.client.post(self.url, {'reason': 'nothing given'},
                                format='json')
        self.assertEqual(resp.status_code, 400)
        self.assertIn('Nothing to correct', resp.data['detail'])

    def test_a_record_in_the_approval_chain_is_refused_and_the_drawer_says_so(self):
        from core import approvals
        approvals.enqueue(self.rec, actor=self.ops)
        self.client.force_authenticate(self.fin)
        data = self.client.get('/api/payouts/%d/' % self.rec.pk).data
        self.assertIn('approval chain', data['premium_correction']['blocked'])
        resp = self.client.post(self.url, {'net_premium': '25000.00',
                                           'reason': 'schedule says 25000'},
                                format='json')
        self.assertEqual(resp.status_code, 400)
        self.assertIn('REFUSED', resp.data['detail'])
        self.paying.refresh_from_db()
        self.assertEqual(str(self.paying.net_premium), '30000.00')

    def test_an_unknown_record_is_a_404(self):
        self.client.force_authenticate(self.fin)
        resp = self.client.post('/api/payouts/999999/correct-premium/',
                                {'net_premium': '1', 'reason': 'r'},
                                format='json')
        self.assertEqual(resp.status_code, 404)
