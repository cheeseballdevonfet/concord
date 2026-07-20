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
        # DR-5: a DISTINCT human per consecutive stage (same role is fine).
        ops2 = models.User.objects.create_user(
            'ops2b', password='x', role=models.Role.OPERATIONS)
        fin2 = models.User.objects.create_user(
            'fin2b', password='x', role=models.Role.FINANCE)
        self._submit()
        self._decide(models.ApprovalDecision.APPROVE)          # ops: OPS -> REVIEW
        self.client.force_authenticate(ops2)
        self._decide(models.ApprovalDecision.APPROVE)          # REVIEW -> APPROVE
        self.client.force_authenticate(self.fin)
        self._decide(models.ApprovalDecision.APPROVE)          # APPROVE -> RELEASE
        self.client.force_authenticate(fin2)
        resp = self._decide(models.ApprovalDecision.APPROVE)   # RELEASE -> APPROVED
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data['status'],
                         models.CommissionStatus.APPROVED)
        self.assertEqual(resp.data['current_step'], '')
        # A TERMINAL record has no "prior stage": the DR-5 serializer fields
        # go quiet, they never invent a signer for a record out of the chain.
        self.assertIsNone(resp.data['prior_signer'])
        self.assertFalse(resp.data['same_actor_blocked'])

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

    # -- DR-5 segregation (D-3): same-actor guard over the API --------------
    def test_same_actor_second_approve_is_403(self):
        self._submit()
        self._decide(models.ApprovalDecision.APPROVE)   # ops: OPS -> REVIEW
        resp = self._decide(models.ApprovalDecision.APPROVE)  # same ops
        self.assertEqual(resp.status_code, 403)
        self.assertIn('different person', str(resp.data['detail']).lower())
        # The refusal wrote nothing: one Approval row + one staged
        # notification, both from the FIRST approve.
        self.assertEqual(models.Approval.objects.count(), 1)
        self.assertEqual(models.Notification.objects.count(), 1)
        # A DIFFERENT Operations person may sign the Review stage.
        ops2 = models.User.objects.create_user(
            'ops2', password='x', role=models.Role.OPERATIONS)
        self.client.force_authenticate(ops2)
        resp2 = self._decide(models.ApprovalDecision.APPROVE)
        self.assertEqual(resp2.status_code, 200)
        self.assertEqual(resp2.data['current_step'],
                         models.ApprovalStep.APPROVE)

    def test_queue_serves_prior_signer_and_block_flag(self):
        self._submit()
        self._decide(models.ApprovalDecision.APPROVE)   # ops: OPS -> REVIEW
        # For the signer, the REVIEW queue row is flagged blocked...
        resp = self.client.get('/api/approvals/queue/?step=REVIEW')
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data[0]['prior_signer'], 'ops')
        self.assertTrue(resp.data[0]['same_actor_blocked'])
        # ...for anyone else it is not (same prior_signer, no block).
        ops2 = models.User.objects.create_user(
            'ops2', password='x', role=models.Role.OPERATIONS)
        self.client.force_authenticate(ops2)
        resp2 = self.client.get('/api/approvals/queue/?step=REVIEW')
        self.assertEqual(resp2.data[0]['prior_signer'], 'ops')
        self.assertFalse(resp2.data[0]['same_actor_blocked'])
        # A first-step queue row has no prior stage - never flagged.
        pol2 = make_policy(self.partner, self.ins, policy_no='POL-3')
        make_calc_record(pol2, net_payable='980.00',
                         gross_referral='1000.00')
        self.client.force_authenticate(self.ops)
        self.client.post('/api/approvals/records/%d/submit/'
                         % pol2.commission_record.id, {}, format='json')
        first = self.client.get('/api/approvals/queue/?step=OPERATIONS')
        self.assertIsNone(first.data[0]['prior_signer'])
        self.assertFalse(first.data[0]['same_actor_blocked'])

    def test_queue_query_count_flat_in_rows(self):
        """DR-5 tripwire: the queue endpoint's query count must NOT grow with
        the row count - the ApprovalQueueView Prefetch (+select_related actor)
        feeds prior_signer / same_actor_blocked. Deleting that prefetch would
        leave every other test green while reintroducing a per-row N+1; THIS
        equality goes red instead. No magic number: 1-row vs 3-row counts."""
        from django.db import connection
        from django.test.utils import CaptureQueriesContext

        def make_at_review(n):
            pol = make_policy(self.partner, self.ins, policy_no='POL-Q%d' % n)
            rec = make_calc_record(pol, net_payable='980.00',
                                   gross_referral='1000.00')
            rec.current_step = models.ApprovalStep.REVIEW
            rec.save(update_fields=['current_step'])
            # A real prior signature so serialization touches approvals+actor.
            models.Approval.objects.create(
                policy=pol, step=models.ApprovalStep.OPERATIONS,
                actor=self.ops, decision=models.ApprovalDecision.APPROVE)

        make_at_review(1)
        with CaptureQueriesContext(connection) as one:
            self.assertEqual(self.client.get(
                '/api/approvals/queue/?step=REVIEW').status_code, 200)
        make_at_review(2)
        make_at_review(3)
        with CaptureQueriesContext(connection) as three:
            resp = self.client.get('/api/approvals/queue/?step=REVIEW')
        self.assertEqual(len(resp.data), 3)
        self.assertTrue(all(r['prior_signer'] == 'ops' for r in resp.data))
        self.assertEqual(len(one.captured_queries),
                         len(three.captured_queries))

    def test_decide_response_carries_block_flag(self):
        self._submit()
        resp = self._decide(models.ApprovalDecision.APPROVE)
        self.assertEqual(resp.status_code, 200)
        # ops just signed OPERATIONS; the returned record (now at REVIEW) is
        # blocked for ops - the UI mirrors this server-sent verdict.
        self.assertEqual(resp.data['prior_signer'], 'ops')
        self.assertTrue(resp.data['same_actor_blocked'])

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
