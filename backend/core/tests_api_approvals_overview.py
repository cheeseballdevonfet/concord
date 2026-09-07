"""M5 approval OVERVIEW HTTP surface tests (S6 UI slice 4). Runs in the preship
gate.

Covers ONLY the new GET /api/approvals/overview/ read endpoint the Approvals
screen gates its actions off - the per-step in-flight counts, the current
user's actionable steps (my_steps, from STEP_ROLE_POLICY), the per-entry
actionable_by_me flags, the total, and that a terminal record drops out. The
decide/queue write + read paths are already covered by tests_api_s4.py.

GAP-DR5a (D-3 SEGREGATION follow-up): the per-step entries also carry an
IDENTITY-aware `blocked_for_me` - of the records at a step, how many would
refuse THIS user's APPROVE under the DR-5 same-actor guard. It is derived via
approvals.prior_step_approval (the guard's own single source, never a
redeclared rule) and counted only where the user may act (actionable_by_me);
a step the role gate already excludes reports 0, not identity noise.

SYNTHETIC fixtures only; no client data. No seam touched (read-only aggregation).
"""
from rest_framework.test import APITestCase

from core import approvals, models
from core.tests_recon import make_calc_record, make_insurer, make_partner, \
    make_policy


class _OverviewTestBase(APITestCase):
    """Shared fixtures: one user per chain persona (DR-5 needs a DISTINCT
    human per consecutive stage) + a helper that walks a record to a step
    through the REAL approvals service."""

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

    def _blocked(self, data):
        return {c['step']: c['blocked_for_me'] for c in data['chain']}


class ApprovalOverviewApiTests(_OverviewTestBase):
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
        # s107 follow-on 48 (AUD-A2-004 site 6): all() over an empty chain
        # is True, so a screen that rendered NO chain at all passed as
        # "the viewer can act on nothing". The chain is the single source
        # (models.APPROVAL_CHAIN) and must be whole for every role.
        self.assertEqual([c['step'] for c in data['chain']],
                         list(models.APPROVAL_CHAIN))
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


class ApprovalOverviewBlockedForMeTests(_OverviewTestBase):
    """GAP-DR5a: the identity-aware per-step blocked_for_me count."""

    # -- shape --------------------------------------------------------------
    def test_empty_chain_all_blocked_zero(self):
        # The key exists on EVERY entry and is 0 with nothing in flight.
        self.assertEqual(self._blocked(self._get().data),
                         {s: 0 for s in approvals.APPROVAL_CHAIN})

    # -- the core identity count --------------------------------------------
    def test_counts_the_prior_signer_only(self):
        # ops signed OPERATIONS -> the record now at REVIEW is blocked for
        # ops (they would be refused an APPROVE) but NOT for ops2.
        self._record_at(models.ApprovalStep.REVIEW)
        self.client.force_authenticate(self.ops)
        blocked = self._blocked(self._get().data)
        self.assertEqual(blocked[models.ApprovalStep.REVIEW], 1)
        self.assertEqual(blocked[models.ApprovalStep.OPERATIONS], 0)
        self.client.force_authenticate(self.ops2)
        self.assertEqual(
            self._blocked(self._get().data)[models.ApprovalStep.REVIEW], 0)

    def test_first_step_is_never_blocked(self):
        # Nothing precedes OPERATIONS - no governing signature can exist
        # (enqueue writes no Approval row), so blocked_for_me stays 0 there.
        self._record_at(models.ApprovalStep.OPERATIONS)
        self.client.force_authenticate(self.ops)
        data = self._get().data
        self.assertEqual(self._counts(data)[models.ApprovalStep.OPERATIONS], 1)
        self.assertEqual(
            self._blocked(data)[models.ApprovalStep.OPERATIONS], 0)

    def test_zero_where_the_role_gate_already_excludes(self):
        # ops2 signed REVIEW -> the record sits at APPROVE (Finance-owned).
        # ops2 cannot act there AT ALL (role gate), so an identity count
        # would be noise: blocked_for_me is 0 on a non-actionable step.
        rec = self._record_at(models.ApprovalStep.APPROVE)
        self.assertEqual(rec.current_step, models.ApprovalStep.APPROVE)
        self.client.force_authenticate(self.ops2)
        data = self._get().data
        entry = next(c for c in data['chain']
                     if c['step'] == models.ApprovalStep.APPROVE)
        self.assertFalse(entry['actionable_by_me'])
        self.assertEqual(entry['count'], 1)
        self.assertEqual(entry['blocked_for_me'], 0)
        # fin CAN act there and is a different person -> still 0.
        self.client.force_authenticate(self.fin)
        self.assertEqual(
            self._blocked(self._get().data)[models.ApprovalStep.APPROVE], 0)

    def test_admin_is_not_exempt(self):
        # Admin signs REVIEW -> at APPROVE (actionable by Admin universally)
        # the SAME Admin is identity-blocked: universality is a ROLE property,
        # never an identity bypass (DR-5).
        rec = self._record_at(models.ApprovalStep.REVIEW)
        approvals.decide(rec, self.admin, models.ApprovalDecision.APPROVE)
        self.client.force_authenticate(self.admin)
        data = self._get().data
        self.assertEqual(self._blocked(data)[models.ApprovalStep.APPROVE], 1)
        self.assertEqual(self._counts(data)[models.ApprovalStep.APPROVE], 1)

    def test_send_back_resign_supersedes_older_signature(self):
        # ULTRACODE review find (s44): every other fixture writes ONE APPROVE
        # per (policy, step), so an overview that counted ANY/OLDEST prior
        # APPROVE by the user - instead of delegating to prior_step_approval's
        # LATEST-governs rule - would pass them all while contradicting
        # decide()'s verdicts. Pin the multi-signature case: ops signed
        # OPERATIONS, the record was sent back, ops2 re-signed OPERATIONS.
        # The GOVERNING signature is now ops2's - the aggregate must release
        # ops from the block and block ops2, exactly as decide() would 403.
        rec = self._record_at(models.ApprovalStep.REVIEW)  # ops signed OPS
        approvals.decide(rec, self.ops2, models.ApprovalDecision.SEND_BACK)
        approvals.decide(rec, self.ops2, models.ApprovalDecision.APPROVE)
        self.assertEqual(rec.current_step, models.ApprovalStep.REVIEW)
        self.client.force_authenticate(self.ops)
        self.assertEqual(
            self._blocked(self._get().data)[models.ApprovalStep.REVIEW], 0)
        self.client.force_authenticate(self.ops2)
        self.assertEqual(
            self._blocked(self._get().data)[models.ApprovalStep.REVIEW], 1)

    # -- the overview MIRRORS the queue rows (drift tripwire) ---------------
    def test_blocked_matches_queue_row_flags(self):
        # Two records at RELEASE: fin signed APPROVE on one, fin2 on the
        # other. For fin the overview must say blocked_for_me=1 and the queue
        # rows' same_actor_blocked flags must agree row-for-row - both derive
        # from prior_step_approval. (Single-signature fixtures: the
        # multi-signature drift class is pinned by
        # test_send_back_resign_supersedes_older_signature above.)
        self._record_at(models.ApprovalStep.RELEASE)      # fin signed APPROVE
        rec2 = self._record_at(models.ApprovalStep.APPROVE)
        approvals.decide(rec2, self.fin2, models.ApprovalDecision.APPROVE)
        self.client.force_authenticate(self.fin)
        data = self._get().data
        self.assertEqual(self._counts(data)[models.ApprovalStep.RELEASE], 2)
        self.assertEqual(self._blocked(data)[models.ApprovalStep.RELEASE], 1)
        queue = self.client.get('/api/approvals/queue/?step=RELEASE')
        flagged = [r for r in queue.data if r['same_actor_blocked']]
        self.assertEqual(len(flagged), 1)
        self.assertEqual(flagged[0]['prior_signer'], 'fin')

    # -- flat-query tripwire ------------------------------------------------
    def test_overview_query_count_flat_in_records(self):
        """The overview's blocked_for_me scan must NOT grow queries with the
        record count (prefetched approvals, same as the queue view). No magic
        number: the 1-record and 3-record query counts must be EQUAL."""
        from django.db import connection
        from django.test.utils import CaptureQueriesContext

        def make_at_review(n):
            pol = make_policy(self.partner, self.ins,
                              policy_no='POL-OVQ%d' % n)
            rec = make_calc_record(pol)
            rec.current_step = models.ApprovalStep.REVIEW
            rec.save(update_fields=['current_step'])
            models.Approval.objects.create(
                policy=pol, step=models.ApprovalStep.OPERATIONS,
                actor=self.ops, decision=models.ApprovalDecision.APPROVE)

        make_at_review(1)
        with CaptureQueriesContext(connection) as one:
            first = approvals.overview(self.ops)
        make_at_review(2)
        make_at_review(3)
        with CaptureQueriesContext(connection) as three:
            data = approvals.overview(self.ops)
        blocked = {c['step']: c['blocked_for_me'] for c in data['chain']}
        self.assertEqual(blocked[models.ApprovalStep.REVIEW], 3)
        self.assertEqual(
            {c['step']: c['blocked_for_me'] for c in first['chain']}[
                models.ApprovalStep.REVIEW], 1)
        self.assertEqual(len(one.captured_queries),
                         len(three.captured_queries))
