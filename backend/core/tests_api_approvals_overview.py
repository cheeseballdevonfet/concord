"""M5 approval OVERVIEW HTTP surface tests (S6 UI slice 4). Runs in the preship
gate.

Covers ONLY the new GET /api/approvals/overview/ read endpoint the Approvals
screen gates its actions off - the per-step in-flight counts, the current
user's actionable steps (my_steps, from STEP_ROLE_POLICY), the per-entry
actionable_by_me flags, the total, and that a terminal record drops out. The
decide/queue write + read paths are already covered by tests_api_s4.py.

SYNTHETIC fixtures only; no client data. No seam touched (read-only aggregation).
"""
from rest_framework.test import APITestCase

from core import approvals, models
from core.tests_recon import make_calc_record, make_insurer, make_partner, \
    make_policy


class ApprovalOverviewApiTests(APITestCase):
    def setUp(self):
        self.ops = models.User.objects.create_user(
            'ops', password='x', role=models.Role.OPERATIONS)
        self.ops2 = models.User.objects.create_user(
            'ops2', password='x', role=models.Role.OPERATIONS)
        self.fin = models.User.objects.create_user(
            'fin', password='x', role=models.Role.FINANCE)
        self.fin2 = models.User.objects.create_user(
            'fin2', password='x', role=models.Role.FINANCE)
        self.admin = models.User.objects.create_user(
            'admin', password='x', role=models.Role.ADMIN)
        self.viewer = models.User.objects.create_user(
            'viewer', password='x', role=models.Role.VIEWER)
        self.ins = make_insurer()
        self.partner = make_partner()
        self._pol_seq = 0
        self.client.force_authenticate(self.ops)

    # -- helpers -----------------------------------------------------------
    def _record_at(self, step):
        """A fresh CALCULATED record advanced through the chain to `step`
        via the real approvals service (the right role acts at each stage;
        DR-5: a DISTINCT human per consecutive stage)."""
        self._pol_seq += 1
        pol = make_policy(self.partner, self.ins,
                          policy_no='POL-%d' % self._pol_seq)
        rec = make_calc_record(pol)
        approvals.enqueue(rec, actor=self.ops)          # -> OPERATIONS
        stage_actor = {models.ApprovalStep.OPERATIONS: self.ops,
                       models.ApprovalStep.REVIEW: self.ops2,
                       models.ApprovalStep.APPROVE: self.fin,
                       models.ApprovalStep.RELEASE: self.fin2}
        while rec.current_step and rec.current_step != step:
            approvals.decide(rec, stage_actor[rec.current_step],
                             models.ApprovalDecision.APPROVE)
        return rec

    def _get(self):
        return self.client.get('/api/approvals/overview/')

    def _counts(self, data):
        return {c['step']: c['count'] for c in data['chain']}

    # -- auth --------------------------------------------------------------
    def test_requires_auth(self):
        self.client.force_authenticate(None)
        self.assertIn(self._get().status_code, (401, 403))

    # -- shape + empty -----------------------------------------------------
    def test_empty_chain_all_zero(self):
        resp = self._get()
        self.assertEqual(resp.status_code, 200)
        self.assertEqual([c['step'] for c in resp.data['chain']],
                         list(approvals.APPROVAL_CHAIN))
        self.assertEqual(self._counts(resp.data),
                         {s: 0 for s in approvals.APPROVAL_CHAIN})
        self.assertEqual(resp.data['total_in_flight'], 0)
        # step labels come from the single-source enum, never redeclared.
        labels = {c['step']: c['step_label'] for c in resp.data['chain']}
        self.assertEqual(labels[models.ApprovalStep.OPERATIONS],
                         models.ApprovalStep.OPERATIONS.label)
        self.assertEqual(labels[models.ApprovalStep.RELEASE],
                         models.ApprovalStep.RELEASE.label)

    def test_step_owner_roles_from_policy(self):
        # The owning role labels come from STEP_ROLE_POLICY (single source), so
        # the UI can name "awaiting <role>" without a client-side policy copy.
        roles = {c['step']: c['roles'] for c in self._get().data['chain']}
        self.assertEqual(roles[models.ApprovalStep.OPERATIONS],
                         [models.Role.OPERATIONS.label])
        self.assertEqual(roles[models.ApprovalStep.REVIEW],
                         [models.Role.OPERATIONS.label])
        self.assertEqual(roles[models.ApprovalStep.APPROVE],
                         [models.Role.FINANCE.label])
        self.assertEqual(roles[models.ApprovalStep.RELEASE],
                         [models.Role.FINANCE.label])

    # -- counts mirror the per-step queue ----------------------------------
    def test_counts_reflect_step_placement(self):
        self._record_at(models.ApprovalStep.OPERATIONS)
        self._record_at(models.ApprovalStep.OPERATIONS)
        self._record_at(models.ApprovalStep.REVIEW)
        self._record_at(models.ApprovalStep.APPROVE)
        self._record_at(models.ApprovalStep.RELEASE)
        counts = self._counts(self._get().data)
        self.assertEqual(counts[models.ApprovalStep.OPERATIONS], 2)
        self.assertEqual(counts[models.ApprovalStep.REVIEW], 1)
        self.assertEqual(counts[models.ApprovalStep.APPROVE], 1)
        self.assertEqual(counts[models.ApprovalStep.RELEASE], 1)
        self.assertEqual(self._get().data['total_in_flight'], 5)

    def test_count_matches_queue_endpoint(self):
        self._record_at(models.ApprovalStep.REVIEW)
        self._record_at(models.ApprovalStep.REVIEW)
        overview_review = self._counts(self._get().data)[
            models.ApprovalStep.REVIEW]
        queue = self.client.get('/api/approvals/queue/?step=REVIEW')
        self.assertEqual(overview_review, len(queue.data))

    # -- my_steps varies by role -------------------------------------------
    def test_my_steps_operations_role(self):
        self.client.force_authenticate(self.ops)
        self.assertEqual(self._get().data['my_steps'],
                         [models.ApprovalStep.OPERATIONS,
                          models.ApprovalStep.REVIEW])

    def test_my_steps_finance_role(self):
        self.client.force_authenticate(self.fin)
        self.assertEqual(self._get().data['my_steps'],
                         [models.ApprovalStep.APPROVE,
                          models.ApprovalStep.RELEASE])

    def test_my_steps_admin_is_universal(self):
        self.client.force_authenticate(self.admin)
        self.assertEqual(self._get().data['my_steps'],
                         list(approvals.APPROVAL_CHAIN))

    def test_my_steps_viewer_is_empty(self):
        self.client.force_authenticate(self.viewer)
        data = self._get().data
        self.assertEqual(data['my_steps'], [])
        self.assertTrue(all(not c['actionable_by_me'] for c in data['chain']))

    # -- actionable_by_me flags mirror my_steps ----------------------------
    def test_actionable_by_me_flags(self):
        self.client.force_authenticate(self.ops)
        flags = {c['step']: c['actionable_by_me']
                 for c in self._get().data['chain']}
        self.assertTrue(flags[models.ApprovalStep.OPERATIONS])
        self.assertTrue(flags[models.ApprovalStep.REVIEW])
        self.assertFalse(flags[models.ApprovalStep.APPROVE])
        self.assertFalse(flags[models.ApprovalStep.RELEASE])

    def test_me_reports_role(self):
        self.client.force_authenticate(self.fin)
        me = self._get().data['me']
        self.assertEqual(me['role'], models.Role.FINANCE)
        self.assertEqual(me['role_label'], models.Role.FINANCE.label)

    # -- terminal records drop out -----------------------------------------
    def test_terminal_records_excluded(self):
        # Advance one record all the way to APPROVED (terminal) and reject one.
        approved = self._record_at(models.ApprovalStep.RELEASE)
        # fin signed APPROVE inside _record_at - fin2 releases (DR-5).
        approvals.decide(approved, self.fin2, models.ApprovalDecision.APPROVE)
        self.assertEqual(approved.status, models.CommissionStatus.APPROVED)
        rejected = self._record_at(models.ApprovalStep.OPERATIONS)
        approvals.decide(rejected, self.ops, models.ApprovalDecision.REJECT)
        # A live record still in the chain, to prove counting still works.
        self._record_at(models.ApprovalStep.APPROVE)
        data = self._get().data
        self.assertEqual(data['total_in_flight'], 1)
        self.assertEqual(self._counts(data)[models.ApprovalStep.APPROVE], 1)
