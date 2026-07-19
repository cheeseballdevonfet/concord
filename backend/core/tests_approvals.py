"""M5 approval-workflow + M10 audit behavior tests (Sprint 4). Preship gate.

Proves PROPOSAL section 6's sign-off chain (Operations -> Review -> Approve ->
Release) as a state machine: a CALCULATED record enters at the first step,
APPROVE advances it, the final APPROVE marks it APPROVED, REJECT kills it to the
terminal REJECTED status (GAP-S4a), SEND_BACK returns it to the prior step, and
an EDIT is an audited maker-checker override. RBAC (STEP_ROLE_POLICY, D2) gates
every decision. Every action writes an Approval row + an append-only AuditLog
row (M10). A HOLD record cannot enter the chain, and a REJECTED record falls out
of the recon/payout scope (FULL-CHAIN 6d).

NO SILENT WRONG PAYOUT extends to routing: an unauthorized actor, an out-of-
chain record, or an invalid edit is a LOUD refusal, never a silent no-op.

Fixtures are SYNTHETIC (reused from tests_recon); no client data. This module
reads/writes CommissionRecords but NEVER computes a payout - engine.py untouched
(seam a); an EDIT that corrects a money field is a per-record human override,
not an engine change.
"""
from datetime import date
from decimal import Decimal

from django.test import TestCase

from core import approvals, models, recon
from core.tests_recon import (make_calc_record, make_hold_record,
                              make_insurer, make_partner, make_policy)


def make_user(username, role):
    return models.User.objects.create_user(username, password='x', role=role)


class EnqueueTests(TestCase):
    def setUp(self):
        self.ins = make_insurer()
        self.partner = make_partner()
        self.pol = make_policy(self.partner, self.ins)
        self.rec = make_calc_record(self.pol)
        self.ops = make_user('ops', models.Role.OPERATIONS)

    def test_calculated_enters_first_step(self):
        approvals.enqueue(self.rec, actor=self.ops)
        self.rec.refresh_from_db()
        self.assertEqual(self.rec.current_step, models.ApprovalStep.OPERATIONS)
        self.assertEqual(self.rec.current_step, models.APPROVAL_CHAIN[0])
        # M10: entering the chain is audited.
        self.assertEqual(models.AuditLog.objects.filter(
            action='approval_enqueue', entity_id=str(self.rec.pk)).count(), 1)

    def test_hold_record_refused(self):
        pol2 = make_policy(self.partner, self.ins, policy_no='POL-2')
        held = make_hold_record(pol2)
        with self.assertRaises(approvals.ApprovalError):
            approvals.enqueue(held, actor=self.ops)
        held.refresh_from_db()
        self.assertEqual(held.current_step, '')

    def test_double_enqueue_refused(self):
        approvals.enqueue(self.rec, actor=self.ops)
        with self.assertRaises(approvals.ApprovalError):
            approvals.enqueue(self.rec, actor=self.ops)

    def test_terminal_record_refused(self):
        self.rec.status = models.CommissionStatus.REJECTED
        self.rec.save(update_fields=['status'])
        with self.assertRaises(approvals.ApprovalError):
            approvals.enqueue(self.rec, actor=self.ops)

    def test_wrong_role_cannot_enqueue(self):
        # A human submit is a workflow mutation - gated at the first step.
        viewer = make_user('viewer', models.Role.VIEWER)
        with self.assertRaises(approvals.NotAuthorized):
            approvals.enqueue(self.rec, actor=viewer)
        self.rec.refresh_from_db()
        self.assertEqual(self.rec.current_step, '')

    def test_system_initiated_enqueue_is_exempt(self):
        # actor=None (system) is not role-gated.
        approvals.enqueue(self.rec, actor=None)
        self.rec.refresh_from_db()
        self.assertEqual(self.rec.current_step, models.ApprovalStep.OPERATIONS)


class DecideChainTests(TestCase):
    def setUp(self):
        self.ins = make_insurer()
        self.partner = make_partner()
        self.pol = make_policy(self.partner, self.ins)
        self.rec = make_calc_record(self.pol)
        self.ops = make_user('ops', models.Role.OPERATIONS)      # Ops + Review
        self.fin = make_user('fin', models.Role.FINANCE)         # Approve + Release
        self.admin = make_user('admin', models.Role.ADMIN)       # universal
        self.viewer = make_user('viewer', models.Role.VIEWER)
        approvals.enqueue(self.rec, actor=self.ops)

    def _approve(self, actor):
        return approvals.decide(self.rec, actor, models.ApprovalDecision.APPROVE)

    def test_full_happy_path_to_approved(self):
        self._approve(self.ops)                 # OPERATIONS -> REVIEW
        self.rec.refresh_from_db()
        self.assertEqual(self.rec.current_step, models.ApprovalStep.REVIEW)
        self._approve(self.ops)                 # REVIEW -> APPROVE
        self.rec.refresh_from_db()
        self.assertEqual(self.rec.current_step, models.ApprovalStep.APPROVE)
        self._approve(self.fin)                 # APPROVE -> RELEASE
        self.rec.refresh_from_db()
        self.assertEqual(self.rec.current_step, models.ApprovalStep.RELEASE)
        self._approve(self.fin)                 # RELEASE -> APPROVED (terminal)
        self.rec.refresh_from_db()
        self.assertEqual(self.rec.status, models.CommissionStatus.APPROVED)
        self.assertEqual(self.rec.current_step, '')
        # Four decisions -> four Approval rows + four AuditLog rows.
        self.assertEqual(self.rec.policy.approvals.count(), 4)
        self.assertEqual(models.AuditLog.objects.filter(
            action='approval_approve', entity_id=str(self.rec.pk)).count(), 4)

    def test_admin_can_walk_every_step(self):
        for _ in models.APPROVAL_CHAIN:
            self._approve(self.admin)
            self.rec.refresh_from_db()
        self.assertEqual(self.rec.status, models.CommissionStatus.APPROVED)

    def test_wrong_role_refused_at_step(self):
        # Finance may not act at OPERATIONS (2-tier policy, D2).
        with self.assertRaises(approvals.NotAuthorized):
            self._approve(self.fin)
        # Viewer may act nowhere.
        with self.assertRaises(approvals.NotAuthorized):
            self._approve(self.viewer)
        self.rec.refresh_from_db()
        self.assertEqual(self.rec.current_step, models.ApprovalStep.OPERATIONS)
        # No Approval / AuditLog row written on a refusal (no silent partial).
        self.assertEqual(self.rec.policy.approvals.count(), 0)
        self.assertEqual(models.AuditLog.objects.filter(
            entity_id=str(self.rec.pk),
            action__startswith='approval_approve').count(), 0)

    def test_finance_gate_at_approve_step(self):
        self._approve(self.ops)                 # -> REVIEW
        self._approve(self.ops)                 # -> APPROVE
        self.rec.refresh_from_db()
        # Operations may NOT act at APPROVE.
        with self.assertRaises(approvals.NotAuthorized):
            self._approve(self.ops)
        # Finance may.
        self._approve(self.fin)
        self.rec.refresh_from_db()
        self.assertEqual(self.rec.current_step, models.ApprovalStep.RELEASE)

    def test_send_back_returns_to_prior_step(self):
        self._approve(self.ops)                 # OPERATIONS -> REVIEW
        approvals.decide(self.rec, self.ops, models.ApprovalDecision.SEND_BACK,
                         comment='needs rework')
        self.rec.refresh_from_db()
        self.assertEqual(self.rec.current_step, models.ApprovalStep.OPERATIONS)
        self.assertEqual(self.rec.status, models.CommissionStatus.CALCULATED)

    def test_send_back_at_first_step_refused(self):
        with self.assertRaises(approvals.ApprovalError):
            approvals.decide(self.rec, self.ops,
                             models.ApprovalDecision.SEND_BACK)
        self.rec.refresh_from_db()
        self.assertEqual(self.rec.current_step, models.ApprovalStep.OPERATIONS)

    def test_reject_is_terminal(self):
        approvals.decide(self.rec, self.ops, models.ApprovalDecision.REJECT,
                         comment='duplicate policy')
        self.rec.refresh_from_db()
        self.assertEqual(self.rec.status, models.CommissionStatus.REJECTED)
        self.assertEqual(self.rec.current_step, '')
        # A terminal record can no longer be decided on.
        with self.assertRaises(approvals.ApprovalError):
            self._approve(self.ops)

    def test_decide_not_in_chain_refused(self):
        pol2 = make_policy(self.partner, self.ins, policy_no='POL-2')
        rec2 = make_calc_record(pol2)          # never enqueued
        with self.assertRaises(approvals.ApprovalError):
            approvals.decide(rec2, self.ops, models.ApprovalDecision.APPROVE)

    def test_unknown_decision_refused(self):
        with self.assertRaises(approvals.ApprovalError):
            approvals.decide(self.rec, self.ops, 'FROBNICATE')


class EditOverrideTests(TestCase):
    def setUp(self):
        self.ins = make_insurer()
        self.partner = make_partner()
        self.pol = make_policy(self.partner, self.ins)
        # gross 2000, net 1960 (tds 40) - a full, consistent money set.
        self.rec = make_calc_record(self.pol, net_payable='1960.00',
                                    gross_referral='2000.00')
        self.ops = make_user('ops', models.Role.OPERATIONS)
        approvals.enqueue(self.rec, actor=self.ops)

    def test_money_edit_captures_before_after_and_persists(self):
        _, approval = approvals.decide(
            self.rec, self.ops, models.ApprovalDecision.EDIT,
            comment='finance correction', edits={'net_payable': '1500.00'})
        self.rec.refresh_from_db()
        self.assertEqual(self.rec.net_payable, Decimal('1500.00'))
        # step does NOT advance on an EDIT (a correction, not a sign-off).
        self.assertEqual(self.rec.current_step, models.ApprovalStep.OPERATIONS)
        # Approval row carries the before/after snapshot (M10).
        self.assertEqual(approval.decision, models.ApprovalDecision.EDIT)
        self.assertEqual(approval.before_values, {'net_payable': '1960.00'})
        self.assertEqual(approval.after_values, {'net_payable': '1500.00'})
        # AuditLog mirrors it.
        log = models.AuditLog.objects.get(
            action='approval_edit', entity_id=str(self.rec.pk))
        self.assertEqual(log.after_values['fields'], {'net_payable': '1500.00'})

    def test_edit_that_breaks_money_shape_refused_and_rolls_back(self):
        with self.assertRaises(approvals.ApprovalError):
            approvals.decide(self.rec, self.ops, models.ApprovalDecision.EDIT,
                             comment='why', edits={'net_payable': None})
        self.rec.refresh_from_db()
        # Nothing persisted (transaction rolled back).
        self.assertEqual(self.rec.net_payable, Decimal('1960.00'))
        self.assertEqual(self.rec.policy.approvals.count(), 0)

    def test_non_whitelisted_field_refused(self):
        with self.assertRaises(approvals.ApprovalError):
            approvals.decide(self.rec, self.ops, models.ApprovalDecision.EDIT,
                             comment='why', edits={'status': 'APPROVED'})
        self.rec.refresh_from_db()
        self.assertEqual(self.rec.status, models.CommissionStatus.CALCULATED)

    def test_empty_edit_refused(self):
        with self.assertRaises(approvals.ApprovalError):
            approvals.decide(self.rec, self.ops, models.ApprovalDecision.EDIT,
                             comment='why', edits={})

    def test_edit_without_reason_refused(self):
        """DR-2 [OVERRIDE]: a money override MUST state why - an empty or
        whitespace-only comment is a LOUD refusal BEFORE anything is applied
        (the reviewer's mandatory-override-reason ask; the s16 client-side
        note check becomes server-ENFORCED here)."""
        for blank in ('', '   '):
            with self.assertRaises(approvals.ApprovalError) as ctx:
                approvals.decide(
                    self.rec, self.ops, models.ApprovalDecision.EDIT,
                    comment=blank, edits={'net_payable': '1500.00'})
            self.assertIn('reason', str(ctx.exception).lower())
        self.rec.refresh_from_db()
        self.assertEqual(self.rec.net_payable, Decimal('1960.00'))
        self.assertEqual(self.rec.policy.approvals.count(), 0)
        self.assertFalse(models.AuditLog.objects.filter(
            action='approval_edit').exists())

    def test_edit_reason_recorded_in_audit_row(self):
        """DR-2 [OVERRIDE]: the AuditLog row is self-contained - original
        amount, new amount, user, timestamp AND the reason (not only on the
        Approval row's comment)."""
        approvals.decide(self.rec, self.ops, models.ApprovalDecision.EDIT,
                         comment='  rate corrected per grid 1.3  ',
                         edits={'net_payable': '1500.00'})
        log = models.AuditLog.objects.get(
            action='approval_edit', entity_id=str(self.rec.pk))
        self.assertEqual(log.after_values['reason'],
                         'rate corrected per grid 1.3')
        self.assertEqual(log.actor, self.ops)
        self.assertIsNotNone(log.timestamp)
        self.assertEqual(log.before_values['fields'],
                         {'net_payable': '1960.00'})
        self.assertEqual(log.after_values['fields'],
                         {'net_payable': '1500.00'})

    def test_bad_amount_refused(self):
        with self.assertRaises(approvals.ApprovalError):
            approvals.decide(self.rec, self.ops, models.ApprovalDecision.EDIT,
                             comment='why',
                             edits={'net_payable': 'not-a-number'})


class RejectedScopeTests(TestCase):
    """FULL-CHAIN 6d: a REJECTED record must fall OUT of the recon/payout
    scope - even one that was carried on an OPEN recon hold and then killed."""

    def setUp(self):
        self.ins = make_insurer()
        self.partner = make_partner()
        self.cycle = date(2026, 7, 1)
        self.batch = models.IngestionBatch.objects.create(
            cycle_month=self.cycle, source=models.PolicySource.UPLOAD)
        self.pol = make_policy(self.partner, self.ins, batch=self.batch)
        self.rec = make_calc_record(self.pol)
        self.admin = make_user('admin', models.Role.ADMIN)

    def test_fresh_calculated_is_in_scope(self):
        ids = list(recon.default_scope_for_cycle(self.cycle)
                   .values_list('id', flat=True))
        self.assertIn(self.rec.id, ids)

    def test_rejected_carried_hold_falls_out_of_scope(self):
        # Put the record on an OPEN recon hold so it is in the `carried` set...
        models.ReconciliationItem.objects.create(
            commission_record=self.rec, cycle_month=self.cycle,
            match_result=models.MatchResult.NOT_FOUND, payout_hold=True,
            hold_state=models.HoldState.OPEN,
            first_held_cycle=self.cycle)
        self.assertIn(self.rec.id, recon.open_hold_record_ids())
        # ...then reject it through the real chain.
        approvals.enqueue(self.rec, actor=self.admin)
        approvals.decide(self.rec, self.admin, models.ApprovalDecision.REJECT)
        self.rec.refresh_from_db()
        self.assertEqual(self.rec.status, models.CommissionStatus.REJECTED)
        # Excluded from the reconciliation scope despite the open hold.
        ids = list(recon.default_scope_for_cycle(self.cycle)
                   .values_list('id', flat=True))
        self.assertNotIn(self.rec.id, ids)
