"""M5/M10 approval HTTP surface tests (Sprint 4). Runs in the preship gate.

Proves the DRF approval endpoints marshal to the approvals service correctly,
stay behind the IsAuthenticated default, enforce the step->role RBAC at the
decision endpoint (403 vs 400 vs 200), and expose the per-step queue + audit
history. SYNTHETIC fixtures only; no client data.
"""
from decimal import Decimal

from rest_framework.test import APITestCase

from core import models
from core.tests_recon import make_calc_record, make_insurer, make_partner, \
    make_policy


class ApprovalApiTests(APITestCase):
    def setUp(self):
        self.ops = models.User.objects.create_user(
            'ops', password='x', role=models.Role.OPERATIONS)
        self.fin = models.User.objects.create_user(
            'fin', password='x', role=models.Role.FINANCE)
        self.viewer = models.User.objects.create_user(
            'viewer', password='x', role=models.Role.VIEWER)
        self.ins = make_insurer()
        self.partner = make_partner()
        self.pol = make_policy(self.partner, self.ins, policy_no='POL-1')
        self.rec = make_calc_record(self.pol, net_payable='1960.00',
                                    gross_referral='2000.00')
        self.client.force_authenticate(self.ops)

    # -- helpers -----------------------------------------------------------
    def _submit(self):
        return self.client.post(
            '/api/approvals/records/%d/submit/' % self.rec.id, {},
            format='json')

    def _decide(self, decision, **body):
        body['decision'] = decision
        return self.client.post(
            '/api/approvals/records/%d/decide/' % self.rec.id, body,
            format='json')

    # -- auth --------------------------------------------------------------
    def test_requires_auth(self):
        self.client.force_authenticate(None)
        resp = self.client.get('/api/approvals/queue/?step=OPERATIONS')
        self.assertIn(resp.status_code, (401, 403))

    # -- queue -------------------------------------------------------------
    def test_queue_lists_records_at_step(self):
        self._submit()
        resp = self.client.get('/api/approvals/queue/?step=OPERATIONS')
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(len(resp.data), 1)
        self.assertEqual(resp.data[0]['policy_no'], 'POL-1')
        self.assertEqual(resp.data[0]['current_step'],
                         models.ApprovalStep.OPERATIONS)
        # product_label is served single-sourced (models.ProductLine label), so
        # the Approvals queue UI never redeclares the label map.
        self.assertEqual(resp.data[0]['product_label'],
                         models.ProductLine.HEALTH.label)
        # Not in a different step's queue.
        other = self.client.get('/api/approvals/queue/?step=RELEASE')
        self.assertEqual(len(other.data), 0)

    def test_queue_bad_step_is_400(self):
        resp = self.client.get('/api/approvals/queue/?step=BOGUS')
        self.assertEqual(resp.status_code, 400)
        resp2 = self.client.get('/api/approvals/queue/')
        self.assertEqual(resp2.status_code, 400)

    # -- submit ------------------------------------------------------------
    def test_submit_enqueues(self):
        resp = self._submit()
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data['current_step'],
                         models.ApprovalStep.OPERATIONS)

    def test_submit_missing_record_is_404(self):
        resp = self.client.post('/api/approvals/records/99999/submit/', {},
                                format='json')
        self.assertEqual(resp.status_code, 404)

    def test_submit_wrong_role_is_403(self):
        self.client.force_authenticate(self.viewer)
        resp = self.client.post(
            '/api/approvals/records/%d/submit/' % self.rec.id, {},
            format='json')
        self.assertEqual(resp.status_code, 403)

    def test_submit_hold_record_is_400(self):
        pol2 = make_policy(self.partner, self.ins, policy_no='POL-2')
        held = models.CommissionRecord.objects.create(
            policy=pol2, status=models.CommissionStatus.HOLD,
            hold_reason='no rate')
        resp = self.client.post(
            '/api/approvals/records/%d/submit/' % held.id, {}, format='json')
        self.assertEqual(resp.status_code, 400)

    # -- decide: RBAC + transitions ---------------------------------------
    def test_decide_advances_step(self):
        self._submit()
        resp = self._decide(models.ApprovalDecision.APPROVE, comment='ok')
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data['current_step'],
                         models.ApprovalStep.REVIEW)
        self.assertEqual(resp.data['approval']['decision'],
                         models.ApprovalDecision.APPROVE)

    def test_decide_wrong_role_is_403(self):
        self._submit()
        # Finance may not act at OPERATIONS.
        self.client.force_authenticate(self.fin)
        resp = self._decide(models.ApprovalDecision.APPROVE)
        self.assertEqual(resp.status_code, 403)
        # Viewer may act nowhere.
        self.client.force_authenticate(self.viewer)
        self.assertEqual(self._decide(models.ApprovalDecision.APPROVE)
                         .status_code, 403)

    def test_decide_out_of_chain_is_400(self):
        # Never submitted -> not in the chain.
        resp = self._decide(models.ApprovalDecision.APPROVE)
        self.assertEqual(resp.status_code, 400)

    def test_full_chain_via_api_reaches_approved(self):
        self._submit()
        self._decide(models.ApprovalDecision.APPROVE)          # OPS -> REVIEW
        self._decide(models.ApprovalDecision.APPROVE)          # REVIEW -> APPROVE
        self.client.force_authenticate(self.fin)
        self._decide(models.ApprovalDecision.APPROVE)          # APPROVE -> RELEASE
        resp = self._decide(models.ApprovalDecision.APPROVE)   # RELEASE -> APPROVED
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data['status'],
                         models.CommissionStatus.APPROVED)
        self.assertEqual(resp.data['current_step'], '')

    def test_reject_via_api_is_terminal(self):
        self._submit()
        resp = self._decide(models.ApprovalDecision.REJECT, comment='dupe')
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data['status'],
                         models.CommissionStatus.REJECTED)

    # -- edit money override ----------------------------------------------
    def test_edit_money_override_via_api(self):
        self._submit()
        resp = self._decide(models.ApprovalDecision.EDIT, comment='corrected',
                            edits={'net_payable': '1500.00'})
        self.assertEqual(resp.status_code, 200)
        self.rec.refresh_from_db()
        self.assertEqual(self.rec.net_payable, Decimal('1500.00'))
        self.assertEqual(resp.data['approval']['before_values'],
                         {'net_payable': '1960.00'})

    def test_edit_breaking_money_shape_is_400(self):
        self._submit()
        resp = self._decide(models.ApprovalDecision.EDIT, comment='corrected',
                            edits={'net_payable': None})
        self.assertEqual(resp.status_code, 400)
        self.rec.refresh_from_db()
        self.assertEqual(self.rec.net_payable, Decimal('1960.00'))

    def test_edit_without_reason_is_400(self):
        """DR-2 [OVERRIDE]: the decide endpoint refuses a money override with
        no reason - the server, not the UI note field, is the enforcement
        point. Nothing is applied."""
        self._submit()
        resp = self._decide(models.ApprovalDecision.EDIT,
                            edits={'net_payable': '1500.00'})
        self.assertEqual(resp.status_code, 400)
        self.assertIn('reason', str(resp.data['detail']).lower())
        self.rec.refresh_from_db()
        self.assertEqual(self.rec.net_payable, Decimal('1960.00'))

    # -- history -----------------------------------------------------------
    def test_history_lists_decisions(self):
        self._submit()
        self._decide(models.ApprovalDecision.APPROVE, comment='step 1')
        self._decide(models.ApprovalDecision.SEND_BACK, comment='back')
        resp = self.client.get(
            '/api/approvals/records/%d/history/' % self.rec.id)
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(len(resp.data), 2)
        self.assertEqual(resp.data[0]['decision'],
                         models.ApprovalDecision.APPROVE)
        self.assertEqual(resp.data[0]['actor'], 'ops')
        self.assertEqual(resp.data[1]['decision'],
                         models.ApprovalDecision.SEND_BACK)
