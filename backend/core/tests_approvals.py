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
        self.ops2 = make_user('ops2', models.Role.OPERATIONS)    # DR-5 2nd human
        self.fin = make_user('fin', models.Role.FINANCE)         # Approve + Release
        self.fin2 = make_user('fin2', models.Role.FINANCE)       # DR-5 2nd human
        self.admin = make_user('admin', models.Role.ADMIN)       # universal
        self.admin2 = make_user('admin2', models.Role.ADMIN)     # DR-5 2nd human
        self.viewer = make_user('viewer', models.Role.VIEWER)
        approvals.enqueue(self.rec, actor=self.ops)

    def _approve(self, actor):
        return approvals.decide(self.rec, actor, models.ApprovalDecision.APPROVE)

    def test_full_happy_path_to_approved(self):
        # DR-5: consecutive stages need DISTINCT humans (same role is fine).
        self._approve(self.ops)                 # OPERATIONS -> REVIEW
        self.rec.refresh_from_db()
        self.assertEqual(self.rec.current_step, models.ApprovalStep.REVIEW)
        self._approve(self.ops2)                # REVIEW -> APPROVE
        self.rec.refresh_from_db()
        self.assertEqual(self.rec.current_step, models.ApprovalStep.APPROVE)
        self._approve(self.fin)                 # APPROVE -> RELEASE
        self.rec.refresh_from_db()
        self.assertEqual(self.rec.current_step, models.ApprovalStep.RELEASE)
        self._approve(self.fin2)                # RELEASE -> APPROVED (terminal)
        self.rec.refresh_from_db()
        self.assertEqual(self.rec.status, models.CommissionStatus.APPROVED)
        self.assertEqual(self.rec.current_step, '')
        # Four decisions -> four Approval rows + four AuditLog rows.
        self.assertEqual(self.rec.policy.approvals.count(), 4)
        self.assertEqual(models.AuditLog.objects.filter(
            action='approval_approve', entity_id=str(self.rec.pk)).count(), 4)

    def test_admins_can_walk_every_step(self):
        # ADMIN stays role-universal (can act at EVERY step) - but DR-5 makes
        # identity bind: TWO admins alternate; one admin alone cannot chain
        # consecutive sign-offs (SegregationTests proves the refusal).
        for actor in (self.admin, self.admin2, self.admin, self.admin2):
            self._approve(actor)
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
        self._approve(self.ops2)                # -> APPROVE (DR-5: 2nd human)
        self.rec.refresh_from_db()
        # Operations may NOT act at APPROVE - the ROLE gate, not the DR-5
        # identity guard (assert the message to keep the two distinct).
        with self.assertRaises(approvals.NotAuthorized) as ctx:
            self._approve(self.ops)
        self.assertIn('may not act at step', str(ctx.exception))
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

    def test_send_back_at_first_step_withdraws_to_calculation(self):
        # RECALIBRATED s102 follow-on 3 (was: refused with ApprovalError).
        # The belts can refuse an in-chain record; run_cycle skips in-chain
        # records; REJECT is terminal and nothing un-rejects - so a refused
        # record had NO way out. A first-step SEND_BACK now withdraws it:
        # it leaves the chain, stays CALCULATED, the next run recomputes it.
        record, approval = approvals.decide(
            self.rec, self.ops, models.ApprovalDecision.SEND_BACK,
            comment='settle the fact in data')
        self.rec.refresh_from_db()
        self.assertEqual(self.rec.current_step, '')
        self.assertEqual(self.rec.status, models.CommissionStatus.CALCULATED)
        self.assertEqual(approval.decision, models.ApprovalDecision.SEND_BACK)
        self.assertEqual(approval.step, models.ApprovalStep.OPERATIONS)
        self.assertEqual(models.AuditLog.objects.filter(
            action='approval_send_back',
            entity_id=str(self.rec.pk)).count(), 1)
        # Out of the chain means the run site no longer skips it as
        # in_chain (calc_runs reads current_step and nothing else for that).
        self.assertFalse(self.rec.current_step)
        # And it can be enqueued afresh once recomputed.
        approvals.enqueue(self.rec, actor=self.ops)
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


class EditValueSanityTests(TestCase):
    """AUD-E4-002: the audited money override must refuse NONSENSE values,
    not only missing ones. Bound chosen (stated per the sprint brief):
    values must be FINITE (no NaN/Infinity - Decimal accepts both as text),
    rupee amounts must lie within +/- Rs 1 crore (EDIT_MAX_ABS_AMOUNT =
    10^7), and tds_pct within 0..100. Sign is deliberately NOT bounded: a
    recovery/clawback correction can be legitimately negative (the Recovery
    report exists), so the audit's observed -99999.00 stays acceptable and
    is pinned below as the DELIBERATE call, not an oversight."""

    def setUp(self):
        self.ins = make_insurer()
        self.partner = make_partner()
        self.pol = make_policy(self.partner, self.ins)
        self.rec = make_calc_record(self.pol, net_payable='1960.00',
                                    gross_referral='2000.00')
        self.ops = make_user('ops', models.Role.OPERATIONS)
        approvals.enqueue(self.rec, actor=self.ops)

    def _edit(self, **edits):
        return approvals.decide(
            self.rec, self.ops, models.ApprovalDecision.EDIT,
            comment='sanity-guard test', edits=edits)

    def _assert_refused_and_unchanged(self, **edits):
        with self.assertRaises(approvals.ApprovalError) as ctx:
            self._edit(**edits)
        self.rec.refresh_from_db()
        self.assertEqual(self.rec.net_payable, Decimal('1960.00'))
        self.assertEqual(self.rec.gross_referral, Decimal('2000.00'))
        self.assertEqual(self.rec.policy.approvals.count(), 0)
        self.assertFalse(models.AuditLog.objects.filter(
            action='approval_edit').exists())
        return ctx.exception

    def test_non_finite_values_refused(self):
        # Decimal('NaN') / Decimal('Infinity') coerce fine, so without the
        # guard they PERSIST (the audit's quiet-NaN class). Each must be a
        # LOUD refusal with nothing written.
        for bad in ('NaN', 'nan', 'Infinity', '-Infinity', 'inf'):
            exc = self._assert_refused_and_unchanged(net_payable=bad)
            self.assertIn('finite', str(exc).lower(), bad)

    def test_absurd_magnitude_refused(self):
        # The audit's observed absurd gross (99999999.99 ~ Rs 10 crore)
        # must refuse - on gross AND on net, positive AND negative.
        for field in ('gross_referral', 'net_payable'):
            for bad in ('99999999.99', '-99999999.99'):
                exc = self._assert_refused_and_unchanged(**{field: bad})
                self.assertIn('crore', str(exc).lower())

    def test_ceiling_boundary(self):
        # Exactly Rs 1 crore is the last acceptable magnitude; one paisa
        # over refuses. (The shape check needs net<=gross consistency? No -
        # only presence; magnitude is the new belt.)
        self._assert_refused_and_unchanged(net_payable='10000000.01')
        self._edit(net_payable='10000000.00')
        self.rec.refresh_from_db()
        self.assertEqual(self.rec.net_payable, Decimal('10000000.00'))

    def test_tds_pct_bounded_0_100(self):
        for bad in ('150', '-1', '100.01'):
            exc = self._assert_refused_and_unchanged(tds_pct=bad)
            self.assertIn('0..100', str(exc))
        self._edit(tds_pct='2.00')
        self.rec.refresh_from_db()
        self.assertEqual(self.rec.tds_pct, Decimal('2.00'))

    def test_negative_net_payable_is_refused(self):
        # RED->GREEN, PAY-10 / AUD-P1-004. This test used to assert the
        # OPPOSITE ("still allowed") on the reasoning that a clawback
        # correction can be negative - for a clawback flow that does not
        # exist (GAP-S5a). The audit then drove a real partner total to
        # -40,968.41 with one edit; a minus sign INVERTS what a partner is
        # owed and nothing downstream reads it as a recovery.
        before = self.rec.net_payable
        with self.assertRaises(approvals.ApprovalError) as ctx:
            self._edit(net_payable='-99999.00')
        self.assertIn('NEGATIVE', str(ctx.exception))
        self.assertIn('GAP-S5a', str(ctx.exception))
        self.rec.refresh_from_db()
        self.assertEqual(self.rec.net_payable, before)   # nothing written

    def test_every_money_field_refuses_a_negative(self):
        for field in ('gross_referral', 'gst_amount', 'tds_amount',
                      'net_payable', 'final_referral'):
            with self.assertRaises(approvals.ApprovalError):
                self._edit(**{field: '-1.00'})

    def test_normal_edit_still_succeeds(self):
        self._edit(net_payable='1500.00')
        self.rec.refresh_from_db()
        self.assertEqual(self.rec.net_payable, Decimal('1500.00'))


class SegregationTests(TestCase):
    """DR-5 [D-3 SEGREGATION]: the human who signed stage N cannot sign stage
    N+1 - a distinct PERSON per consecutive sign-off. STEP_ROLE_POLICY is
    unchanged (no distinct-ROLE requirement that could deadlock a small team)
    and Admin is NOT exempt: a DIFFERENT Admin may sign, so Admin-universality
    stays a ROLE property, never an identity bypass. The guard scopes to
    APPROVE (the sign-off): REJECT / SEND_BACK / EDIT by the prior signer stay
    allowed - they stop, return, or correct; only APPROVE advances money."""

    def setUp(self):
        self.ins = make_insurer()
        self.partner = make_partner()
        self.pol = make_policy(self.partner, self.ins)
        self.rec = make_calc_record(self.pol)
        self.ops1 = make_user('ops1', models.Role.OPERATIONS)
        self.ops2 = make_user('ops2', models.Role.OPERATIONS)
        self.fin1 = make_user('fin1', models.Role.FINANCE)
        self.fin2 = make_user('fin2', models.Role.FINANCE)
        self.admin1 = make_user('admin1', models.Role.ADMIN)
        self.admin2 = make_user('admin2', models.Role.ADMIN)
        approvals.enqueue(self.rec, actor=self.ops1)

    def _approve(self, actor):
        return approvals.decide(self.rec, actor,
                                models.ApprovalDecision.APPROVE)

    def test_same_actor_refused_at_next_stage(self):
        self._approve(self.ops1)                 # OPERATIONS -> REVIEW
        with self.assertRaises(approvals.NotAuthorized) as ctx:
            self._approve(self.ops1)             # same human signs REVIEW
        self.assertIn('different person', str(ctx.exception).lower())
        self.rec.refresh_from_db()
        self.assertEqual(self.rec.current_step, models.ApprovalStep.REVIEW)
        # A loud refusal writes NOTHING: one Approval row, one audit row, one
        # staged notification - all from the FIRST approve only.
        self.assertEqual(self.rec.policy.approvals.count(), 1)
        self.assertEqual(models.AuditLog.objects.filter(
            action='approval_approve', entity_id=str(self.rec.pk)).count(), 1)
        self.assertEqual(models.Notification.objects.count(), 1)

    def test_distinct_person_per_stage_reaches_approved(self):
        self._approve(self.ops1)                 # OPERATIONS -> REVIEW
        self._approve(self.ops2)                 # REVIEW -> APPROVE
        self._approve(self.fin1)                 # APPROVE -> RELEASE
        with self.assertRaises(approvals.NotAuthorized):
            self._approve(self.fin1)             # fin1 signed APPROVE
        self._approve(self.fin2)                 # RELEASE -> APPROVED
        self.rec.refresh_from_db()
        self.assertEqual(self.rec.status, models.CommissionStatus.APPROVED)

    def test_admin_not_exempt_but_different_admin_may_sign(self):
        self._approve(self.admin1)               # OPERATIONS -> REVIEW
        with self.assertRaises(approvals.NotAuthorized):
            self._approve(self.admin1)           # same Admin at REVIEW
        self._approve(self.admin2)               # REVIEW -> APPROVE
        # Stage N and N+2 by the same human is allowed (consecutive-only).
        self._approve(self.admin1)               # APPROVE -> RELEASE
        with self.assertRaises(approvals.NotAuthorized):
            self._approve(self.admin1)
        self._approve(self.admin2)               # RELEASE -> APPROVED
        self.rec.refresh_from_db()
        self.assertEqual(self.rec.status, models.CommissionStatus.APPROVED)

    def test_latest_signature_governs_after_send_back(self):
        self._approve(self.ops1)                 # ops1 signs OPERATIONS
        approvals.decide(self.rec, self.ops2,
                         models.ApprovalDecision.SEND_BACK, comment='rework')
        self._approve(self.ops2)                 # ops2 RE-signs OPERATIONS
        # The governing OPERATIONS signature is now ops2's: ops2 is blocked
        # at REVIEW, ops1 (a stale, superseded signer) is not.
        with self.assertRaises(approvals.NotAuthorized):
            self._approve(self.ops2)
        self._approve(self.ops1)                 # REVIEW -> APPROVE
        self.rec.refresh_from_db()
        self.assertEqual(self.rec.current_step, models.ApprovalStep.APPROVE)

    def test_resigning_own_stage_after_send_back_allowed(self):
        self._approve(self.ops1)                 # OPERATIONS -> REVIEW
        approvals.decide(self.rec, self.ops2,
                         models.ApprovalDecision.SEND_BACK, comment='rework')
        # Re-signing YOUR OWN stage is not a consecutive-stage sign-off.
        self._approve(self.ops1)
        self.rec.refresh_from_db()
        self.assertEqual(self.rec.current_step, models.ApprovalStep.REVIEW)

    def test_guard_scopes_to_approve_only(self):
        self._approve(self.ops1)                 # OPERATIONS -> REVIEW
        # The prior signer may still SEND_BACK (returns work) ...
        approvals.decide(self.rec, self.ops1,
                         models.ApprovalDecision.SEND_BACK,
                         comment='PAN mismatch spotted late')
        self.rec.refresh_from_db()
        self.assertEqual(self.rec.current_step, models.ApprovalStep.OPERATIONS)
        self._approve(self.ops1)                 # re-sign own stage - allowed
        # ... may EDIT at the next stage (an audited correction, DR-2) - and
        # the DR-2 mandatory-reason rule still applies to them unchanged ...
        with self.assertRaises(approvals.ApprovalError):
            approvals.decide(self.rec, self.ops1, models.ApprovalDecision.EDIT,
                             comment='',
                             edits={'hold_reason': 'PAN rechecked - clear'})
        approvals.decide(self.rec, self.ops1, models.ApprovalDecision.EDIT,
                         comment='note the PAN recheck',
                         edits={'hold_reason': 'PAN rechecked - clear'})
        self.rec.refresh_from_db()
        self.assertEqual(self.rec.current_step, models.ApprovalStep.REVIEW)
        # ... and may REJECT (kills the payment - conservative direction).
        approvals.decide(self.rec, self.ops1, models.ApprovalDecision.REJECT,
                         comment='duplicate policy')
        self.rec.refresh_from_db()
        self.assertEqual(self.rec.status, models.CommissionStatus.REJECTED)

    def test_no_recorded_prior_signature_no_guard(self):
        # A record placed mid-chain with NO recorded prior APPROVE (seeded /
        # legacy data): nothing to compare against, so the guard does not
        # fire - the role gate alone applies.
        pol2 = make_policy(self.partner, self.ins, policy_no='POL-SEG-2')
        rec2 = make_calc_record(pol2)
        rec2.current_step = models.ApprovalStep.REVIEW
        rec2.save(update_fields=['current_step'])
        approvals.decide(rec2, self.ops1, models.ApprovalDecision.APPROVE)
        rec2.refresh_from_db()
        self.assertEqual(rec2.current_step, models.ApprovalStep.APPROVE)

    def test_prior_step_approval_returns_governing_row(self):
        # The helper the guard + serializer share: latest APPROVE at the
        # immediately-prior step; None at the first step.
        self.assertIsNone(approvals.prior_step_approval(self.rec))
        self._approve(self.ops1)
        self.rec.refresh_from_db()
        row = approvals.prior_step_approval(self.rec)
        self.assertEqual(row.actor_id, self.ops1.pk)
        self.assertEqual(row.step, models.ApprovalStep.OPERATIONS)
        # A record OUT of the chain (terminal / never enqueued, step '') has
        # no prior stage - None, never an error (the serializer relies on it).
        self.rec.current_step = ''
        self.assertIsNone(approvals.prior_step_approval(self.rec))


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


class BatchedRecordEditGuardTests(TestCase):
    """SPRINT_PAYOUT_GUARDS slice 2 - the SECOND clobber: an approval decision
    that changes what a record is WORTH, applied to a record already inside a
    payout batch that has left the building.

    approvals.py referenced payout_batch NOWHERE while calc_runs.py guards
    exactly this state (SKIP_BATCHED), so the audited EDIT money-override could
    rewrite a member of a footed, staged, paid batch - and the batch totals do
    not move with it, so the batch silently stops footing to its own members.
    REJECT is guarded on the same ground and for the same reason: it removes
    the record from the payable scope after the batch already paid it.

    A batch that is still DRAFT / GENERATED and unsettled stays fully editable
    - it can be re-generated to pick the correction up, which is the ordinary
    run-week loop. Locking that would leave a linked record with no correction
    route at all (there is no un-link action)."""

    def setUp(self):
        self.ins = make_insurer()
        self.partner = make_partner()
        self.pol = make_policy(self.partner, self.ins)
        self.rec = make_calc_record(self.pol)
        self.admin = make_user('bgadmin', models.Role.ADMIN)
        approvals.enqueue(self.rec, actor=self.admin)
        self.batch = models.PayoutBatch.objects.create(
            month=date(2026, 7, 1), partner=self.partner, run_no=1,
            status=models.PayoutBatchStatus.GENERATED,
            total_gross_referral=Decimal('1000.00'),
            total_gst=Decimal('180.00'), total_tds=Decimal('20.00'),
            total_net_payable=Decimal('1160.00'))
        self.rec.payout_batch = self.batch
        self.rec.save(update_fields=['payout_batch'])

    def _edit(self):
        return approvals.decide(
            self.rec, self.admin, models.ApprovalDecision.EDIT,
            comment='correcting the gross',
            edits={'gross_referral': '999.00'})

    def _stage(self):
        self.batch.status = models.PayoutBatchStatus.STAGED
        self.batch.save(update_fields=['status'])

    def _record_payment(self):
        models.PaymentLedgerEntry.objects.create(
            batch=self.batch, gst_registered=self.partner.gst_registered,
            payment_status=models.LedgerPaymentStatus.PAID,
            amount_paid=Decimal('1160.00'),
            paid_on=date(2026, 7, 20),   # PAY-11: a PAID row carries its date
            payment_reference='UTR-SLICE2-001',
            gst_deposit_status=(models.GstDepositStatus.AWAITING
                                if self.partner.gst_registered
                                else models.GstDepositStatus.NA))

    # --- refusals ----------------------------------------------------------

    def test_edit_refused_once_the_batch_is_staged(self):
        self._stage()
        before = self.rec.gross_referral
        with self.assertRaises(approvals.ApprovalError) as ctx:
            self._edit()
        msg = str(ctx.exception)
        self.assertIn(str(self.batch.pk), msg)
        self.assertIn('Staged', msg)
        self.rec.refresh_from_db()
        self.assertEqual(self.rec.gross_referral, before)
        # Deny BEFORE write: no Approval row and no audit row were created.
        self.assertEqual(models.Approval.objects.count(), 0)
        self.assertEqual(models.AuditLog.objects.filter(
            action='approval_edit').count(), 0)

    def test_edit_refused_once_a_payment_is_recorded(self):
        self._record_payment()
        with self.assertRaises(approvals.ApprovalError) as ctx:
            self._edit()
        self.assertIn('UTR-SLICE2-001', str(ctx.exception))
        self.assertEqual(models.Approval.objects.count(), 0)

    def test_reject_refused_once_the_batch_is_staged(self):
        """A REJECT after staging removes the record from the payable scope
        while the batch that already paid it keeps its total - the same
        clobber, arrived at from the other side."""
        self._stage()
        with self.assertRaises(approvals.ApprovalError):
            approvals.decide(self.rec, self.admin,
                             models.ApprovalDecision.REJECT, comment='no')
        self.rec.refresh_from_db()
        self.assertEqual(self.rec.status, models.CommissionStatus.CALCULATED)
        self.assertEqual(models.Approval.objects.count(), 0)

    # --- what must NOT be locked ------------------------------------------

    def test_edit_allowed_while_the_batch_is_generated_and_unsettled(self):
        rec, approval = self._edit()
        rec.refresh_from_db()
        self.assertEqual(rec.gross_referral, Decimal('999.00'))
        self.assertEqual(approval.decision, models.ApprovalDecision.EDIT)

    def test_edit_allowed_on_an_unbatched_record(self):
        self.rec.payout_batch = None
        self.rec.save(update_fields=['payout_batch'])
        self._stage()          # an unrelated staged batch must not matter
        rec, _ = self._edit()
        rec.refresh_from_db()
        self.assertEqual(rec.gross_referral, Decimal('999.00'))

    def test_approve_and_send_back_are_never_batch_locked(self):
        """APPROVE records a signature and SEND_BACK returns the record for
        rework - neither changes what the record is worth, so a staged batch
        does not bar them (locking a signature would strand the chain)."""
        self._stage()
        approvals.decide(self.rec, self.admin,
                         models.ApprovalDecision.APPROVE)
        self.rec.refresh_from_db()
        self.assertEqual(self.rec.current_step, models.APPROVAL_CHAIN[1])
        other = make_user('bgadmin2', models.Role.ADMIN)
        approvals.decide(self.rec, other,
                         models.ApprovalDecision.SEND_BACK, comment='back')
        self.rec.refresh_from_db()
        self.assertEqual(self.rec.current_step, models.APPROVAL_CHAIN[0])

    # --- the affordance mirrors the rule ----------------------------------

    def test_the_queue_row_carries_the_lock_and_its_reason(self):
        from core.serializers import CommissionRecordApprovalSerializer
        self._stage()
        data = CommissionRecordApprovalSerializer(self.rec).data
        self.assertTrue(data['batch_locked'])
        self.assertIn('Staged', data['batch_locked_reason'])

    def test_the_queue_row_is_unlocked_while_generated(self):
        from core.serializers import CommissionRecordApprovalSerializer
        data = CommissionRecordApprovalSerializer(self.rec).data
        self.assertFalse(data['batch_locked'])
        self.assertIsNone(data['batch_locked_reason'])


class ConcurrentDecisionTests(TestCase):
    """AUD-E5-003 (s93): enqueue and decide must read the record's state from
    the DATABASE under a row lock, not from the caller's in-memory copy.

    WHY THIS IS TESTABLE AT ALL ON SQLITE. The LOCK itself is a silent no-op
    here (connection.features.has_select_for_update is False) and becomes real
    only on the hosted Postgres - that is the audit's point. But the lock was
    never the whole fix: the guards were reading a copy fetched by the VIEW,
    OUTSIDE the transaction, before any guard ran. That stale read is a plain
    check-then-act bug and it reproduces deterministically in one thread, which
    is what these tests do - a second handle stands in for the second request.
    The lock makes the re-read atomic; the re-read is what makes it correct.

    Red pre-fix (s93, observed): both stale-handle tests FAIL. Green after: 0.
    """

    def setUp(self):
        self.ins = make_insurer()
        self.partner = make_partner()
        self.pol = make_policy(self.partner, self.ins)
        self.rec = make_calc_record(self.pol)
        self.ops = make_user('ops2', models.Role.OPERATIONS)
        # A DIFFERENT person with the same role: steps OPERATIONS and REVIEW
        # are both {Role.OPERATIONS}, and the DR-5 guard needs a distinct human
        # for the second consecutive sign-off.
        self.rashi = make_user('rashi2', models.Role.OPERATIONS)

    def _stale(self):
        """A second handle on the same row - the other request's copy."""
        return models.CommissionRecord.objects.get(pk=self.rec.pk)

    def test_a_stale_handle_cannot_approve_a_record_rejected_meanwhile(self):
        # THE CORRUPTION THIS PREVENTS, precisely: APPROVE saves only
        # update_fields=['current_step', ...]. Applied to a record REJECTED
        # after the caller read it, that leaves status=REJECTED sitting on a
        # NON-EMPTY current_step - a terminal record back in the approval
        # queue, which no state machine transition can produce.
        approvals.enqueue(self.rec, actor=self.ops)
        stale = self._stale()                      # request A reads: in chain
        approvals.decide(self.rec, self.ops,       # request B rejects it
                         models.ApprovalDecision.REJECT, comment='no')

        with self.assertRaises(approvals.ApprovalError):
            approvals.decide(stale, self.rashi,
                             models.ApprovalDecision.APPROVE, comment='yes')

        self.rec.refresh_from_db()
        self.assertEqual(self.rec.status, models.CommissionStatus.REJECTED)
        self.assertEqual(self.rec.current_step, '',
                         'a REJECTED record must never carry a step')

    def test_a_stale_handle_cannot_double_advance_the_step(self):
        # Two requests both read the record at step 0. The first APPROVE moves
        # it to step 1. The second must NOT act on step-0 state - it would
        # write a second step-0 Approval row, and the next step's same-actor
        # guard reads exactly those rows.
        approvals.enqueue(self.rec, actor=self.ops)
        stale = self._stale()
        approvals.decide(self.rec, self.ops,
                         models.ApprovalDecision.APPROVE, comment='ok')
        self.rec.refresh_from_db()
        self.assertEqual(self.rec.current_step, models.APPROVAL_CHAIN[1])

        approvals.decide(stale, self.rashi,
                         models.ApprovalDecision.APPROVE, comment='ok')

        signed = list(models.Approval.objects.filter(
            policy=self.pol, decision=models.ApprovalDecision.APPROVE)
            .order_by('pk').values_list('step', flat=True))
        self.assertEqual(signed, [models.APPROVAL_CHAIN[0],
                                  models.APPROVAL_CHAIN[1]],
                         'the second decision must sign the step the record '
                         'is ACTUALLY on, never the one the caller read')

    def test_a_stale_handle_cannot_double_enqueue(self):
        stale = self._stale()
        approvals.enqueue(self.rec, actor=self.ops)
        with self.assertRaises(approvals.ApprovalError):
            approvals.enqueue(stale, actor=self.ops)
        self.assertEqual(models.AuditLog.objects.filter(
            action='approval_enqueue', entity_id=str(self.rec.pk)).count(), 1)

    def test_a_deleted_record_is_a_loud_refusal_not_a_crash(self):
        approvals.enqueue(self.rec, actor=self.ops)
        stale = self._stale()
        models.CommissionRecord.objects.filter(pk=self.rec.pk).delete()
        with self.assertRaises(approvals.ApprovalError):
            approvals.decide(stale, self.rashi,
                             models.ApprovalDecision.APPROVE, comment='yes')

    def test_the_local_backend_cannot_enforce_the_lock_and_says_so(self):
        # Not a tautology - a PIN. If this box ever runs the suite on Postgres
        # this flips and the stale-handle tests above start proving the REAL
        # concurrent guarantee rather than the single-threaded one. Recorded so
        # nobody reads the green above as proof of concurrency safety.
        from django.db import connection
        self.assertFalse(
            connection.features.has_select_for_update,
            'suite is now on a locking backend - AUD-E5-003 is fully '
            'enforceable here; re-read this class docstring')


class RunSiteGuardBeltTests(TestCase):
    """s102 review: the run-site guards (six since s107 follow-on 45) are
    re-checked at APPROVE.

    calc_runs holds a flagged record at the run site; a record CALCULATED
    before a guard existed, or never recomputed since, would otherwise
    collect four sign-offs with nothing to look at (the zero belt above
    closes exactly this gap for zeros). REJECT / SEND_BACK / EDIT are not
    blocked - they never advance money. Fixtures SYNTHETIC."""

    def setUp(self):
        from core import calc_runs as _calc_runs  # the order pin below
        self.calc_runs = _calc_runs
        self.ins = make_insurer('Acme Health Insurance Company Ltd')
        self.partner = make_partner()
        self.ops = make_user('ops', models.Role.OPERATIONS)
        self.admin = make_user('admin', models.Role.ADMIN)

    def _enqueued(self, policy_no, plan_type='Fresh', attrs=None):
        policy = make_policy(self.partner, self.ins, policy_no=policy_no)
        policy.plan_type = plan_type
        policy.product_attributes = dict(attrs or {})
        policy.save(update_fields=['plan_type', 'product_attributes'])
        record = make_calc_record(policy)
        approvals.enqueue(record, actor=self.ops)
        return record

    def test_unconfirmed_multi_year_cannot_be_approved(self):
        record = self._enqueued('MY-BELT-1', plan_type='Fresh Multi-Year')
        with self.assertRaises(approvals.ApprovalError) as ctx:
            approvals.decide(record, self.ops, models.ApprovalDecision.APPROVE)
        self.assertIn('MULTI-YEAR', str(ctx.exception))
        record.refresh_from_db()
        self.assertEqual(record.current_step, models.ApprovalStep.OPERATIONS)

    def test_confirmed_multi_year_approves(self):
        from core import multi_year_guard
        record = self._enqueued('MY-BELT-2', plan_type='Fresh Multi-Year',
                                attrs={multi_year_guard.CONFIRMED_BASE_ATTR:
                                       multi_year_guard.FULL_PREMIUM})
        approvals.decide(record, self.ops, models.ApprovalDecision.APPROVE)
        record.refresh_from_db()
        self.assertEqual(record.current_step, models.ApprovalStep.REVIEW)

    def test_pa_off_the_pa_row_cannot_be_approved(self):
        record = self._enqueued('PA-BELT-1',
                                attrs={'type_of_policy': 'Personal Accident'})
        with self.assertRaises(approvals.ApprovalError) as ctx:
            approvals.decide(record, self.ops, models.ApprovalDecision.APPROVE)
        self.assertIn('PERSONAL ACCIDENT', str(ctx.exception))

    def test_cancelled_policy_cannot_be_approved(self):
        """GAP-S5a R1 / D-61: a policy cancelled AFTER its record entered
        the chain. Recording does not force-hold a mid-chain record; the
        belt refuses the APPROVE naming the cancellation, and the record
        stays at its step for SEND BACK."""
        from core import recoveries
        record = self._enqueued('CANC-BELT-1')
        recoveries.record_cancellation(
            record.policy_id, cancelled_on='2026-07-15',
            source='INSURER_STATEMENT', reference='ST/44', actor=self.ops)
        record.refresh_from_db()
        self.assertEqual(record.status, models.CommissionStatus.CALCULATED)
        with self.assertRaises(approvals.ApprovalError) as ctx:
            approvals.decide(record, self.ops, models.ApprovalDecision.APPROVE)
        self.assertIn('cancelled on 2026-07-15', str(ctx.exception))
        self.assertIn('ST/44', str(ctx.exception))
        record.refresh_from_db()
        self.assertEqual(record.current_step, models.ApprovalStep.OPERATIONS)

    def test_fire_with_unreadable_remark_cannot_be_approved(self):
        from core import remark_guard
        record = self._enqueued('FIRE-BELT-1')
        record.policy.remark = 'Fire (Decline)'
        record.policy.save(update_fields=['remark'])
        # The provenance shape the resolver writes (tests_remark_guard.applied).
        record.applied_rules = {'dimensions': {'sub_line': {
            'kind': 'MEMBERSHIP',
            'tokens': [remark_guard.ASSUMED_FIRE_SUB_LINE]}}}
        record.save(update_fields=['applied_rules'])
        self.assertIsNotNone(remark_guard.flag_for(record))
        with self.assertRaises(approvals.ApprovalError) as ctx:
            approvals.decide(record, self.ops, models.ApprovalDecision.APPROVE)
        self.assertIn('Remark', str(ctx.exception))

    def test_reject_send_back_and_edit_are_never_blocked(self):
        record = self._enqueued('MY-BELT-3', plan_type='Fresh Multi-Year')
        # EDIT corrects, REJECT stops - neither advances money.
        approvals.decide(record, self.ops, models.ApprovalDecision.EDIT,
                         comment='review note', edits={'hold_reason': 'x'})
        approvals.decide(record, self.ops, models.ApprovalDecision.REJECT,
                         comment='not this one')
        record.refresh_from_db()
        self.assertEqual(record.status, models.CommissionStatus.REJECTED)

    def test_ordinary_record_is_untouched_by_the_belt(self):
        record = self._enqueued('PLAIN-1', attrs={'type_of_policy': 'Family'})
        approvals.decide(record, self.ops, models.ApprovalDecision.APPROVE)
        record.refresh_from_db()
        self.assertEqual(record.current_step, models.ApprovalStep.REVIEW)

    def test_the_belt_names_every_run_site_guard_in_run_order(self):
        # The tuple must mirror calc_runs' chain after the zero sweep: a
        # guard added to _run_one and not here is approvable with nothing to
        # look at.
        import inspect
        src = inspect.getsource(self.calc_runs._run_one)
        # RECALIBRATED 2026-09-06 (GAP-S5a R1 / D-61): a FIFTH hold site,
        # _hold_cancelled, sits between multi-year and PA in the run and
        # cancellation_guard joins the belt in the same position - which is
        # exactly the drift this test exists to force.
        # RECALIBRATED 2026-09-07 (s107 follow-on 45): two PREMIUM holds,
        # _hold_zero_premium and _hold_twin_premium, sit right after the
        # zero sweep, and their guards join the belt at its head.
        order = [name for name in ('_hold_unexplained_zero',
                                   '_hold_zero_premium',
                                   '_hold_twin_premium',
                                   '_hold_unreadable_fire_remark',
                                   '_hold_unconfirmed_multi_year',
                                   '_hold_cancelled',
                                   '_hold_pa_off_row')]
        positions = [src.index(name + '(') for name in order]
        self.assertEqual(positions, sorted(positions), 'guard order moved')
        self.assertEqual(
            [g.__name__ for g in approvals.RUN_SITE_GUARDS],
            ['core.zero_premium_guard', 'core.twin_premium_guard',
             'core.remark_guard', 'core.multi_year_guard',
             'core.cancellation_guard', 'core.pa_guard'])
        # s102 follow-on 3 (the fact-checker): the two assertions above pin
        # four literals - a FIFTH hold site added to _run_one alone kept
        # them green. Every `_hold_*(` call in _run_one is now counted: the
        # zero sweep plus one per belt guard, or this fails.
        import re
        hold_sites = set(re.findall(r'(_hold_\w+)\(', src))
        self.assertEqual(len(hold_sites), 1 + len(approvals.RUN_SITE_GUARDS),
                         'a run-site hold exists that the belt does not '
                         're-check: %s' % sorted(hold_sites))


class MoneyEditFlagTests(TestCase):
    """s102 review (the UI lens): an edited figure was rendered exactly like
    the grid's own. approvals.money_edit_for is the ONE verdict every
    surface shows; the serializers expose it as `money_edited`."""

    def setUp(self):
        from core import serializers
        self.serializers = serializers
        self.ins = make_insurer()
        self.partner = make_partner()
        self.pol = make_policy(self.partner, self.ins)
        self.rec = make_calc_record(self.pol, net_payable='1960.00')
        self.ops = make_user('ops', models.Role.OPERATIONS)
        approvals.enqueue(self.rec, actor=self.ops)

    def test_no_edit_is_none_on_every_serializer(self):
        self.assertIsNone(approvals.money_edit_for(self.rec))
        for cls in (self.serializers.PayoutRowSerializer,
                    self.serializers.CommissionRecordApprovalSerializer,
                    self.serializers.PayoutDetailSerializer):
            self.assertIsNone(cls(self.rec).data['money_edited'], cls)

    def test_a_money_edit_is_named_with_before_and_after(self):
        approvals.decide(self.rec, self.ops, models.ApprovalDecision.EDIT,
                         comment='her sheet says 4',
                         edits={'rate_used': '4.0000',
                                'net_payable': '1500.00'})
        flag = approvals.money_edit_for(self.rec)
        self.assertEqual(flag['before']['rate_used'], '20.0000')
        self.assertEqual(flag['after']['rate_used'], '4.0000')
        self.assertEqual(flag['after']['net_payable'], '1500.00')
        self.assertEqual(flag['step'],
                         models.ApprovalStep.OPERATIONS.label)
        self.assertEqual(flag['actor'], 'ops')
        self.assertIn('rate % 20.0000 -> 4.0000', flag['note'])
        self.assertIn('her sheet says 4', flag['note'])
        self.assertIn('not the grid', flag['note'])
        for cls in (self.serializers.PayoutRowSerializer,
                    self.serializers.CommissionRecordApprovalSerializer):
            self.assertEqual(cls(self.rec).data['money_edited']['after']
                             ['rate_used'], '4.0000', cls)

    def test_a_note_only_edit_is_not_a_money_edit(self):
        approvals.decide(self.rec, self.ops, models.ApprovalDecision.EDIT,
                         comment='note', edits={'hold_reason': 'x'})
        self.assertIsNone(approvals.money_edit_for(self.rec))

    def test_the_latest_money_edit_wins(self):
        # RECALIBRATED s102 follow-on 3: `before` is the PRE-OVERRIDE figure
        # (the record's 20.0000), never the previous edit's 4.0000 - the
        # lifecycle lens showed "EDITED, was 11%" naming another edit.
        approvals.decide(self.rec, self.ops, models.ApprovalDecision.EDIT,
                         comment='first', edits={'rate_used': '4.0000'})
        approvals.decide(self.rec, self.ops, models.ApprovalDecision.EDIT,
                         comment='second', edits={'rate_used': '3.0000'})
        flag = approvals.money_edit_for(self.rec)
        self.assertEqual(flag['after']['rate_used'], '3.0000')
        self.assertEqual(flag['before']['rate_used'], '20.0000')
        self.assertEqual(flag['comment'], 'second')
        self.assertIn('rate % 20.0000 -> 3.0000', flag['note'])

    def test_two_edits_on_different_fields_report_both_from_the_original(self):
        approvals.decide(self.rec, self.ops, models.ApprovalDecision.EDIT,
                         comment='rate', edits={'rate_used': '4.0000'})
        approvals.decide(self.rec, self.ops, models.ApprovalDecision.EDIT,
                         comment='net', edits={'net_payable': '1500.00'})
        flag = approvals.money_edit_for(self.rec)
        self.assertEqual(flag['before'],
                         {'rate_used': '20.0000', 'net_payable': '1960.00'})
        self.assertEqual(flag['after'],
                         {'rate_used': '4.0000', 'net_payable': '1500.00'})
        self.assertIn('rate % 20.0000 -> 4.0000', flag['note'])
        self.assertIn('net payable 1960.00 -> 1500.00', flag['note'])

    def test_a_no_op_edit_is_refused_and_leaves_no_mark(self):
        # 12 -> 12 used to mark the record EDITED forever.
        with self.assertRaises(approvals.ApprovalError) as ctx:
            approvals.decide(self.rec, self.ops, models.ApprovalDecision.EDIT,
                             comment='same', edits={'rate_used': '20'})
        self.assertIn('changes nothing', str(ctx.exception))
        self.assertIsNone(approvals.money_edit_for(self.rec))
        self.assertEqual(self.rec.policy.approvals.count(), 0)
        # A partial no-op records only what changed.
        approvals.decide(self.rec, self.ops, models.ApprovalDecision.EDIT,
                         comment='one real change',
                         edits={'rate_used': '20', 'net_payable': '1500.00'})
        flag = approvals.money_edit_for(self.rec)
        self.assertEqual(list(flag['after']), ['net_payable'])

    def test_a_withdrawn_and_recomputed_override_is_not_reported(self):
        approvals.decide(self.rec, self.ops, models.ApprovalDecision.EDIT,
                         comment='her sheet', edits={'rate_used': '4.0000'})
        self.assertIsNotNone(approvals.money_edit_for(self.rec))
        approvals.decide(self.rec, self.ops, models.ApprovalDecision.SEND_BACK,
                         comment='withdraw')
        self.rec.refresh_from_db()
        self.assertEqual(self.rec.current_step, '')
        # The next run's recompute puts the engine's figure back.
        self.rec.rate_used = Decimal('20.0000')
        self.rec.save(update_fields=['rate_used'])
        self.assertIsNone(approvals.money_edit_for(self.rec))
        self.assertEqual(self.rec.policy.approvals.filter(
            decision=models.ApprovalDecision.EDIT).count(), 1)

    def test_timeline_and_history_share_one_clock(self):
        # The lifecycle's `when` and the decision history's `timestamp`
        # must serialise in the SAME zone (the UI slices the ISO string).
        from django.utils import timezone
        from core import payouts
        approvals.decide(self.rec, self.ops, models.ApprovalDecision.EDIT,
                         comment='c', edits={'rate_used': '4.0000'})
        events = payouts.audit_timeline(self.rec)
        stamps = [e['when'] for e in events if e['kind'] == 'approval']
        self.assertTrue(stamps)
        for when in stamps:
            self.assertEqual(when.utcoffset(),
                             timezone.localtime(when).utcoffset())
        row = self.serializers.ApprovalSerializer(
            self.rec.policy.approvals.first()).data
        detail = self.serializers.PayoutDetailSerializer(self.rec).data
        approval_when = [e['when'] for e in detail['audit']
                         if e['kind'] == 'approval'][0]
        self.assertEqual(str(row['timestamp'])[:16],
                         approval_when.isoformat()[:16])


def formula_edits(record, rate):
    """The full money set the frozen formula gives at `rate` on the record's
    own inputs - what an override must carry (the July overrides' shape)."""
    from core import engine
    policy = record.policy
    config = engine.resolve_config(policy.issue_date)
    amounts = engine.compute_amounts(
        net_premium=policy.net_premium, referral_rate=Decimal(rate),
        tds_pct=record.tds_pct, gst_pct=config.gst_pct,
        gst_registered=policy.partner.gst_registered)
    edits = {k: str(v) for k, v in amounts.items()}
    edits['rate_used'] = str(rate)
    edits['tds_pct'] = str(record.tds_pct)
    return edits


class FigureShapeBeltTests(TestCase):
    """s102 follow-on 3 [FIGURES FOLLOW FROM THE RATE]: an EDITED record is
    re-derived with the frozen formula at APPROVE and refused when any
    stored figure differs. The engine's own output is trusted by
    construction (the SYNTHETIC fixture money below does not follow from
    its rate, and an UNEDITED fixture record still approves - the belt is
    about the human path)."""

    def setUp(self):
        from core.tests_engine import seed_full_config
        seed_full_config(date(2026, 7, 1))     # GST 18 as of the policy date
        self.ins = make_insurer()
        self.partner = make_partner()
        self.pol = make_policy(self.partner, self.ins)
        self.rec = make_calc_record(self.pol)
        self.ops = make_user('ops', models.Role.OPERATIONS)
        approvals.enqueue(self.rec, actor=self.ops)

    def test_a_rate_edited_on_its_own_takes_the_formula_figures(self):
        # RECALIBRATED 2026-10-12 (RATE-EDIT-1). This test pinned that a
        # rate edited on its own could NOT be approved: the EDIT kept the
        # old rate's figures and the belt refused it ('do not follow from
        # its rate 4.0000%', 'gross_referral stored 1960.00'). It now pins
        # the opposite, on purpose: a rate-only EDIT means "pay this record
        # at this rate", so the other five figures are written from the
        # formula and the same belt passes. The belt's own refusal is kept
        # by the next test, on an edit that names another figure.
        want = formula_edits(self.rec, '4')
        approvals.decide(self.rec, self.ops, models.ApprovalDecision.EDIT,
                         comment='her sheet says 4',
                         edits={'rate_used': '4'})
        self.rec.refresh_from_db()
        self.assertEqual(self.rec.rate_used, Decimal('4.0000'))
        for field in approvals.FORMULA_FIELDS:
            self.assertEqual(str(getattr(self.rec, field)), want[field],
                             field)
        self.assertNotEqual(str(self.rec.gross_referral), '1960.00')
        self.assertEqual(approvals.figures_off_formula(self.rec), [])
        # Everything that moved is on the audited row, before and after.
        row = models.Approval.objects.filter(
            decision=models.ApprovalDecision.EDIT).latest('id')
        moved = set(row.after_values)
        self.assertLessEqual(
            {'rate_used', 'gross_referral', 'final_referral', 'tds_amount',
             'net_payable'}, moved)
        self.assertLessEqual(
            moved, set(('rate_used',) + approvals.FORMULA_FIELDS))
        self.assertEqual(set(row.before_values), moved)
        self.assertEqual(row.before_values['gross_referral'], '1960.00')
        self.assertEqual(row.after_values['net_payable'], want['net_payable'])
        # An edit is not a sign-off; the sign-off then goes through.
        self.assertEqual(self.rec.current_step, models.ApprovalStep.OPERATIONS)
        approvals.decide(self.rec, self.ops, models.ApprovalDecision.APPROVE)
        self.rec.refresh_from_db()
        self.assertEqual(self.rec.current_step, models.ApprovalStep.REVIEW)

    def test_a_rate_typed_with_another_figure_is_applied_as_typed(self):
        # RATE-EDIT-1 derives ONLY when the rate is the one money change.
        # Naming any other figure is a full manual override, exactly as
        # typed - and the belt still refuses a set no formula produced.
        approvals.decide(self.rec, self.ops, models.ApprovalDecision.EDIT,
                         comment='her sheet says 4',
                         edits={'rate_used': '4', 'net_payable': '1500.00'})
        self.rec.refresh_from_db()
        self.assertEqual(str(self.rec.gross_referral), '1960.00')
        self.assertEqual(str(self.rec.net_payable), '1500.00')
        with self.assertRaises(approvals.ApprovalError) as ctx:
            approvals.decide(self.rec, self.ops,
                             models.ApprovalDecision.APPROVE)
        msg = str(ctx.exception)
        self.assertIn('do not follow from its rate 4.0000%', msg)
        self.assertIn('gross_referral stored 1960.00', msg)
        self.rec.refresh_from_db()
        self.assertEqual(self.rec.current_step, models.ApprovalStep.OPERATIONS)

    def test_a_rate_with_only_a_note_still_derives(self):
        want = formula_edits(self.rec, '4')
        approvals.decide(self.rec, self.ops, models.ApprovalDecision.EDIT,
                         comment='her sheet says 4',
                         edits={'rate_used': '4', 'hold_reason': 'her rate'})
        self.rec.refresh_from_db()
        self.assertEqual(str(self.rec.net_payable), want['net_payable'])
        self.assertEqual(approvals.figures_off_formula(self.rec), [])

    def test_formula_set_is_what_the_belt_checks(self):
        expected, problem = approvals.formula_set(self.rec)
        self.assertIsNone(problem)
        self.assertEqual(sorted(expected), sorted(approvals.FORMULA_FIELDS))
        want = formula_edits(self.rec, self.rec.rate_used)
        for field in approvals.FORMULA_FIELDS:
            self.assertEqual(str(expected[field]), want[field], field)

    def test_a_net_edited_on_its_own_cannot_be_approved(self):
        approvals.decide(self.rec, self.ops, models.ApprovalDecision.EDIT,
                         comment='round it', edits={'net_payable': '1961.00'})
        with self.assertRaises(approvals.ApprovalError) as ctx:
            approvals.decide(self.rec, self.ops,
                             models.ApprovalDecision.APPROVE)
        self.assertIn('net_payable stored 1961.00', str(ctx.exception))

    def test_the_formula_set_at_the_edited_rate_approves(self):
        edits = formula_edits(self.rec, '4')
        approvals.decide(self.rec, self.ops, models.ApprovalDecision.EDIT,
                         comment='her sheet says 4', edits=edits)
        self.assertEqual(approvals.figures_off_formula(self.rec), [])
        approvals.decide(self.rec, self.ops, models.ApprovalDecision.APPROVE)
        self.rec.refresh_from_db()
        self.assertEqual(self.rec.current_step, models.ApprovalStep.REVIEW)

    def test_an_unedited_record_is_not_re_derived(self):
        # The fixture's money does not follow from its rate; no EDIT touched
        # it, so the engine (not a human) is on record for it.
        self.assertNotEqual(approvals.figures_off_formula(self.rec), [])
        approvals.decide(self.rec, self.ops, models.ApprovalDecision.APPROVE)
        self.rec.refresh_from_db()
        self.assertEqual(self.rec.current_step, models.ApprovalStep.REVIEW)

    def test_no_gst_on_record_is_a_refusal_in_words(self):
        models.CalcConfig.objects.filter(key=models.ConfigKey.GST_PCT).delete()
        approvals.decide(self.rec, self.ops, models.ApprovalDecision.EDIT,
                         comment='her sheet', edits={'rate_used': '4'})
        with self.assertRaises(approvals.ApprovalError) as ctx:
            approvals.decide(self.rec, self.ops,
                             models.ApprovalDecision.APPROVE)
        self.assertIn('no GST % on record as of 2026-07-01',
                      str(ctx.exception))


class FinalStepSelfOverrideTests(TestCase):
    """s102 follow-on 3 [A SECOND PAIR OF EYES ON AN OVERRIDE]: the person
    who last EDITed the money cannot be the one whose APPROVE makes it
    final. Intermediate steps are checked by the signers that follow (they
    see the EDITED marker); the last step has nobody after it."""

    def setUp(self):
        from core.tests_engine import seed_full_config
        seed_full_config(date(2026, 7, 1))
        self.ins = make_insurer()
        self.partner = make_partner()
        self.pol = make_policy(self.partner, self.ins)
        self.rec = make_calc_record(self.pol)
        self.ops1 = make_user('ops1', models.Role.OPERATIONS)
        self.ops2 = make_user('ops2', models.Role.OPERATIONS)
        self.fin1 = make_user('fin1', models.Role.FINANCE)
        self.fin2 = make_user('fin2', models.Role.FINANCE)
        self.fin3 = make_user('fin3', models.Role.FINANCE)
        approvals.enqueue(self.rec, actor=self.ops1)

    def _to_release(self):
        for actor in (self.ops1, self.ops2, self.fin1):
            approvals.decide(self.rec, actor, models.ApprovalDecision.APPROVE)
        self.rec.refresh_from_db()
        self.assertEqual(self.rec.current_step, models.ApprovalStep.RELEASE)

    def test_the_final_signer_cannot_approve_their_own_edit(self):
        self._to_release()
        approvals.decide(self.rec, self.fin2, models.ApprovalDecision.EDIT,
                         comment='my figure',
                         edits=formula_edits(self.rec, '4'))
        with self.assertRaises(approvals.NotAuthorized) as ctx:
            approvals.decide(self.rec, self.fin2,
                             models.ApprovalDecision.APPROVE)
        self.assertIn('second pair of eyes', str(ctx.exception))
        self.rec.refresh_from_db()
        self.assertEqual(self.rec.status, models.CommissionStatus.CALCULATED)
        self.assertEqual(self.rec.current_step, models.ApprovalStep.RELEASE)
        # A DIFFERENT final-step signer may approve it.
        approvals.decide(self.rec, self.fin3, models.ApprovalDecision.APPROVE)
        self.rec.refresh_from_db()
        self.assertEqual(self.rec.status, models.CommissionStatus.APPROVED)

    def test_an_intermediate_self_edit_is_still_checked_by_the_next_signer(self):
        approvals.decide(self.rec, self.ops1, models.ApprovalDecision.EDIT,
                         comment='her sheet',
                         edits=formula_edits(self.rec, '4'))
        approvals.decide(self.rec, self.ops1, models.ApprovalDecision.APPROVE)
        self.rec.refresh_from_db()
        self.assertEqual(self.rec.current_step, models.ApprovalStep.REVIEW)
        self.assertIsNotNone(approvals.money_edit_for(self.rec))
