"""ADJ-1 (D-39) partner adjustments - behavior suite (preship behavior gate).

Covers: the figures are the blessed back-half on the gross finance enters
(digit-equal to engine.compute_from_gross; GST-registered and non-GST; the
config-missing refusal), the DB constraints (gross > 0, reason present,
step iff in chain), the LOUD-at-entry validation, the chain (submit = the
raiser's Operations signature; the same-actor guard; the raiser-never-
releases guard; the role gate; reject needs a note), the FAIL-CLOSED release
gate, archive (Admin, DRAFT/REJECTED only), the audit rows, the endpoints
and their status codes, and the seam: adjustments.py never imports engine.
Build note 4 (s109 follow-on 7): the gate is OPEN - release signs, and the
PayoutLinkTests pin where a released entry prints (select_for / apply /
unapply / the drift leg / the batch ref on the projection); the advice and
batch side of the proof is tests_invoices.AdjustmentLineTests.
"""
from datetime import date
from decimal import Decimal
from unittest import mock

from django.db import IntegrityError, transaction
from django.test import TestCase
from rest_framework.test import APITestCase

from core import adjustments, calc_runs, engine, models
from core.models import (AdjustmentStatus, ApprovalDecision, ApprovalStep,
                         Role)
from core.tests_rate_resolver import seed_config
from core.tests_recon import make_partner
from core.tests_seam_imports import assert_no_engine_import

JUL = date(2026, 7, 1)


def user(name, role):
    return models.User.objects.create_user(name, password='pw', role=role)


class FiguresTests(TestCase):
    """The derivation IS the engine's back-half - never a second formula."""

    def setUp(self):
        seed_config(JUL)

    def test_gst_registered_organisation_matches_the_engine_to_the_paise(self):
        f = calc_runs.adjustment_figures(
            '10000.00', True, models.TdsBasis.ORGANISATION, JUL)
        back = engine.compute_from_gross(
            Decimal('10000.00'), Decimal('2'), Decimal('18'), True)
        self.assertEqual(f['gst_amount'], back['gst_amount'])
        self.assertEqual(f['final_referral'], back['final_referral'])
        self.assertEqual(f['tds_amount'], back['tds_amount'])
        self.assertEqual(f['net_payable'], back['net_payable'])
        self.assertEqual(f['gst_amount'], Decimal('1800.00'))
        self.assertEqual(f['tds_amount'], Decimal('200.00'))
        self.assertEqual(f['net_payable'], Decimal('11600.00'))
        self.assertEqual(f['gst_pct'], Decimal('18'))
        self.assertEqual(f['tds_pct'], Decimal('2'))

    def test_non_gst_individual_carries_explicit_zero_gst(self):
        f = calc_runs.adjustment_figures(
            '10000.00', False, models.TdsBasis.INDIVIDUAL, JUL)
        self.assertEqual(f['gst_amount'], Decimal('0.00'))
        self.assertEqual(f['gst_pct'], Decimal('0.00'))
        self.assertEqual(f['tds_amount'], Decimal('100.00'))
        self.assertEqual(f['net_payable'], Decimal('9900.00'))

    def test_round_at_end_is_the_engines_not_ours(self):
        # 33.33 x 18% = 5.9994 -> 6.00 (HALF_UP at the paise; a first draft of
        # this test wrote 5.99 and the engine corrected it); net = 33.33 +
        # 5.9994 - 0.6666 = 38.6628 -> 38.66. Digit-equal to the engine.
        f = calc_runs.adjustment_figures(
            '33.33', True, models.TdsBasis.ORGANISATION, JUL)
        back = engine.compute_from_gross(
            Decimal('33.33'), Decimal('2'), Decimal('18'), True)
        self.assertEqual(f['gst_amount'], back['gst_amount'])
        self.assertEqual(f['gst_amount'], Decimal('6.00'))
        self.assertEqual(f['net_payable'], Decimal('38.66'))
        self.assertEqual(f['net_payable'], back['net_payable'])

    def test_admin_registers_both_models_read_only(self):
        from django.contrib import admin
        self.assertIn(models.AdjustmentEntry, admin.site._registry)
        self.assertIn(models.AdjustmentDecision, admin.site._registry)
        self.assertFalse(admin.site._registry[models.AdjustmentEntry]
                         .has_add_permission(None))

    def test_missing_config_refuses_loudly_never_defaults(self):
        models.CalcConfig.objects.all().delete()
        with self.assertRaisesMessage(ValueError, 'no TDS %'):
            calc_runs.adjustment_figures(
                '100.00', False, models.TdsBasis.INDIVIDUAL, JUL)
        models.CalcConfig.objects.create(
            key=models.ConfigKey.TDS_PCT, qualifier=models.TdsBasis.ORGANISATION,
            value=Decimal('2'), effective_month=JUL)
        with self.assertRaisesMessage(ValueError, 'no GST %'):
            calc_runs.adjustment_figures(
                '100.00', True, models.TdsBasis.ORGANISATION, JUL)

    def test_a_non_positive_gross_is_refused(self):
        with self.assertRaises(ValueError):
            calc_runs.adjustment_figures('0', True, models.TdsBasis.ORGANISATION, JUL)


class ConstraintTests(TestCase):
    def setUp(self):
        seed_config(JUL)
        self.partner = make_partner('Adj Partner', gst=True,
                                    tds_basis=models.TdsBasis.ORGANISATION)

    def _entry(self, **kw):
        base = dict(cycle_month=JUL, partner=self.partner, kind='REWARD',
                    gross_amount=Decimal('100.00'), gst_registered=True,
                    gst_pct=Decimal('18'), gst_amount=Decimal('18.00'),
                    final_referral=Decimal('118.00'),
                    tds_basis=models.TdsBasis.ORGANISATION, tds_pct=Decimal('2'),
                    tds_amount=Decimal('2.00'), net_payable=Decimal('116.00'),
                    reason='a reward on the June policy', status='DRAFT',
                    current_step='')
        base.update(kw)
        return models.AdjustmentEntry.objects.create(**base)

    def test_gross_must_be_positive(self):
        with transaction.atomic(), self.assertRaises(IntegrityError):
            self._entry(gross_amount=Decimal('0.00'))

    def test_reason_must_be_present(self):
        with transaction.atomic(), self.assertRaises(IntegrityError):
            self._entry(reason='')

    def test_step_is_set_iff_in_chain(self):
        with transaction.atomic(), self.assertRaises(IntegrityError):
            self._entry(status='IN_CHAIN', current_step='')
        with transaction.atomic(), self.assertRaises(IntegrityError):
            self._entry(status='DRAFT', current_step='REVIEW')
        self._entry(status='IN_CHAIN', current_step='REVIEW')


class ServiceTests(TestCase):
    def setUp(self):
        seed_config(JUL)
        self.partner = make_partner('Adj Partner', gst=True,
                                    tds_basis=models.TdsBasis.ORGANISATION)
        self.ops = user('ops1', Role.OPERATIONS)
        self.ops2 = user('ops2', Role.OPERATIONS)
        self.fin = user('fin1', Role.FINANCE)
        self.fin2 = user('fin2', Role.FINANCE)
        self.admin = user('adm', Role.ADMIN)
        self.viewer = user('view', Role.VIEWER)

    def _draft(self, actor=None, gross='10000.00', **kw):
        return adjustments.create_draft(
            actor or self.ops, self.partner.pk, '2026-07', 'REWARD', gross,
            'reward on the June policy, agreed by mail', **kw)

    # -- create ----------------------------------------------------------
    def test_create_derives_the_figures_and_audits(self):
        e = self._draft()
        self.assertEqual(e.status, AdjustmentStatus.DRAFT)
        self.assertEqual(e.net_payable, Decimal('11600.00'))
        self.assertEqual(e.gst_pct, Decimal('18'))
        self.assertEqual(e.raised_by, self.ops)
        self.assertEqual(models.AuditLog.objects.filter(
            entity_type='AdjustmentEntry', action='adjustment_created',
            entity_id=str(e.pk)).count(), 1)

    def test_viewer_may_not_raise(self):
        with self.assertRaises(adjustments.NotAuthorized):
            self._draft(actor=self.viewer)

    def test_non_payable_partner_is_refused_with_its_reason(self):
        self.partner.is_payable = False
        self.partner.non_payable_reason = 'In-house: no payout.'
        self.partner.save()
        with self.assertRaisesMessage(adjustments.AdjustmentError, 'In-house'):
            self._draft()

    def test_validation_is_loud_at_entry(self):
        with self.assertRaisesMessage(adjustments.AdjustmentError, 'greater than zero'):
            self._draft(gross='0')
        with self.assertRaisesMessage(adjustments.AdjustmentError, 'two decimals'):
            self._draft(gross='10.001')
        with self.assertRaisesMessage(adjustments.AdjustmentError, 'per-entry limit'):
            self._draft(gross='1000000.01')
        with self.assertRaisesMessage(adjustments.AdjustmentError, 'at least 10'):
            adjustments.create_draft(self.ops, self.partner.pk, '2026-07',
                                     'REWARD', '10.00', 'short')
        with self.assertRaisesMessage(adjustments.AdjustmentError, 'Kind must be'):
            adjustments.create_draft(self.ops, self.partner.pk, '2026-07',
                                     'BONUS', '10.00', 'a reward on a policy')

    def test_linked_policy_is_kept_as_typed_and_linked_only_on_a_match(self):
        e = self._draft(linked_policy_no='NOPE-1')
        self.assertIsNone(e.linked_policy)
        self.assertEqual(e.linked_policy_no, 'NOPE-1')
        pol = models.Policy.objects.create(
            policy_no='HX-1', insurer='Acme', product=models.ProductLine.HEALTH,
            partner=self.partner, net_premium=Decimal('100.00'),
            issue_date=date(2026, 6, 1))
        e2 = self._draft(linked_policy_no='HX-1')
        self.assertEqual(e2.linked_policy_id, pol.pk)

    def test_missing_config_refuses_the_draft(self):
        models.CalcConfig.objects.all().delete()
        with self.assertRaisesMessage(adjustments.AdjustmentError, 'no TDS %'):
            self._draft()

    # -- edit ------------------------------------------------------------
    def test_edit_rederives_and_only_the_raiser_or_finance_may(self):
        e = self._draft()
        with self.assertRaises(adjustments.NotAuthorized):
            adjustments.update_draft(e.pk, self.ops2, gross_amount='20.00')
        e = adjustments.update_draft(e.pk, self.ops, gross_amount='20.00')
        self.assertEqual(e.net_payable, Decimal('23.20'))
        e = adjustments.update_draft(e.pk, self.fin, reason='a corrected reason text')
        self.assertEqual(e.reason, 'a corrected reason text')

    # -- the chain -------------------------------------------------------
    def test_submit_is_the_raisers_operations_signature(self):
        e = adjustments.submit(self._draft().pk, self.ops)
        self.assertEqual(e.status, AdjustmentStatus.IN_CHAIN)
        self.assertEqual(e.current_step, ApprovalStep.REVIEW)
        d = e.decisions.get()
        self.assertEqual((d.step, d.decision, d.decided_by),
                         (ApprovalStep.OPERATIONS, ApprovalDecision.APPROVE, self.ops))

    def test_submit_carries_the_raisers_note_for_the_next_signer(self):
        e = adjustments.submit(self._draft().pk, self.ops, note='  figures match the sheet ')
        self.assertEqual(e.decisions.get().note, 'figures match the sheet')
        f = adjustments.submit(self._draft().pk, self.ops)
        self.assertEqual(f.decisions.get().note, 'submitted to the chain')
        with self.assertRaisesMessage(adjustments.AdjustmentError, 'longer than'):
            adjustments.submit(self._draft().pk, self.ops, note='n' * 501)

    def test_a_linked_policy_carries_its_own_commission_net(self):
        pol = models.Policy.objects.create(
            policy_no='HX-9', insurer='Acme', product=models.ProductLine.HEALTH,
            partner=self.partner, net_premium=Decimal('100.00'),
            issue_date=date(2026, 6, 1))
        e = self._draft(linked_policy_no='HX-9')
        self.assertIsNone(adjustments.detail(e.pk, self.ops)['linked_policy']['commission_net'])
        models.CommissionRecord.objects.create(
            policy=pol, status=models.CommissionStatus.HOLD, hold_reason='x')
        self.assertIsNone(adjustments.detail(e.pk, self.ops)['linked_policy']['commission_net'])
        rec = pol.commission_record
        rec.status = models.CommissionStatus.CALCULATED
        rec.rate_used = Decimal('10'); rec.gross_referral = Decimal('10.00')
        rec.gst_amount = Decimal('0.00'); rec.final_referral = Decimal('10.00')
        rec.tds_pct = Decimal('1'); rec.tds_amount = Decimal('0.10')
        rec.net_payable = Decimal('9.90'); rec.hold_reason = ''
        rec.save()
        self.assertEqual(adjustments.detail(e.pk, self.ops)['linked_policy']['commission_net'], '9.90')

    def test_submit_refuses_stale_figures(self):
        e = self._draft()
        # config moved under the draft: GST 18 -> 20 for the same month
        row = models.CalcConfig.objects.get(key=models.ConfigKey.GST_PCT)
        row.value = Decimal('20')
        row.save()
        with self.assertRaisesMessage(adjustments.AdjustmentError, 'no longer follow'):
            adjustments.submit(e.pk, self.ops)

    def test_the_same_person_cannot_sign_two_consecutive_steps(self):
        e = adjustments.submit(self._draft().pk, self.ops)
        with self.assertRaisesMessage(adjustments.NotAuthorized, 'previous step'):
            adjustments.decide(e.pk, self.ops, 'APPROVE')
        e = adjustments.decide(e.pk, self.ops2, 'APPROVE')
        self.assertEqual(e.current_step, ApprovalStep.APPROVE)

    def test_the_prior_signer_may_still_reject_but_not_approve(self):
        # Refuter (s109 follow-on 6): the spec's "Reject stays, because any
        # signing role may stop an entry" and the approvals.py precedent -
        # the same-actor guard is on APPROVAL; a reject advances no money.
        # Here ops2 submitted their own draft (the Operations signature) and
        # sits at REVIEW: Approve is withheld, Reject is not.
        e = adjustments.submit(self._draft(actor=self.ops2).pk, self.ops2)
        # ops2 is ALSO the raiser, who signs nothing after submission:
        acts = adjustments.actions_for(e, self.ops2)
        self.assertFalse(acts['approve']); self.assertFalse(acts['reject'])
        self.assertIn('raised this adjustment', acts['blocked_reason'])
        # a prior signer who is NOT the raiser: ops2 signs REVIEW on ops1's
        # entry, then meets it again at APPROVE as Admin? no - as Finance at
        # APPROVE the actor differs by role; use Admin (universal) to reach
        # the same step twice in a row.
        f = adjustments.submit(self._draft(actor=self.ops).pk, self.ops)
        f = adjustments.decide(f.pk, self.admin, 'APPROVE')            # REVIEW
        acts = adjustments.actions_for(f, self.admin)                    # at APPROVE
        self.assertFalse(acts['approve']); self.assertTrue(acts['reject'])
        self.assertIn('previous step', acts['blocked_reason'])
        with self.assertRaisesMessage(adjustments.NotAuthorized, 'previous step'):
            adjustments.decide(f.pk, self.admin, 'APPROVE')
        f = adjustments.decide(f.pk, self.admin, 'REJECT', note='stopped by the reviewer')
        self.assertEqual(f.status, AdjustmentStatus.REJECTED)

    def test_raise_again_and_the_step_views_ride_the_wire(self):
        e = adjustments.submit(self._draft().pk, self.ops)
        e = adjustments.decide(e.pk, self.ops2, 'REJECT', note='duplicate of the June reward')
        self.assertTrue(adjustments.actions_for(e, self.ops2)['raise_again'])
        self.assertTrue(adjustments.actions_for(e, self.fin)['raise_again'])
        self.assertFalse(adjustments.actions_for(e, self.viewer)['raise_again'])
        d = adjustments.detail(self._draft().pk, self.ops)
        self.assertEqual(d['first_step']['step_label'], 'Operations check')
        self.assertEqual(d['after_submit'], {'step': 'REVIEW', 'step_label': 'Review',
                                             'roles': ['OPERATIONS'],
                                             'role_labels': ['Operations']})
        self.assertIsNone(adjustments.detail(e.pk, self.ops)['after_submit'])
        self.assertEqual(d['raised_by']['role_label'], 'Operations')
        page = adjustments.index('2026-07', user=self.viewer)
        self.assertEqual([k['value'] for k in page['kinds']], ['REWARD', 'CORRECTION', 'OTHER'])
        self.assertEqual(page['kinds'][0]['label'], 'Reward')

    def test_the_role_gate_is_the_chain_policy(self):
        e = adjustments.submit(self._draft().pk, self.ops)
        with self.assertRaisesMessage(adjustments.NotAuthorized, 'may not sign'):
            adjustments.decide(e.pk, self.fin, 'APPROVE')       # REVIEW is Ops
        e = adjustments.decide(e.pk, self.ops2, 'APPROVE')
        with self.assertRaisesMessage(adjustments.NotAuthorized, 'may not sign'):
            adjustments.decide(e.pk, self.ops2, 'APPROVE')      # APPROVE is Finance

    def test_reject_needs_a_note_and_ends_the_entry(self):
        e = adjustments.submit(self._draft().pk, self.ops)
        with self.assertRaisesMessage(adjustments.AdjustmentError, 'needs a note'):
            adjustments.decide(e.pk, self.ops2, 'REJECT', note='dup')
        e = adjustments.decide(e.pk, self.ops2, 'REJECT',
                               note='duplicate of the June reward')
        self.assertEqual(e.status, AdjustmentStatus.REJECTED)
        self.assertEqual(e.current_step, '')

    def test_release_is_fail_closed_until_the_advice_prints_it(self):
        # RECALIBRATED s109 follow-on 7 (build note 4): the advice now
        # prints a released entry (tests_invoices.AdjustmentLineTests), so
        # the constant is True and this test pins the MECHANISM under a
        # patch - shut the gate and the final step must refuse by name,
        # before any signature. No assertion dropped; the live-gate
        # behaviour moved to test_release_is_open_and_the_entry_awaits_a_payout.
        self.assertTrue(adjustments.ADVICE_PRINTS_ADJUSTMENTS)
        e = adjustments.submit(self._draft().pk, self.ops)
        e = adjustments.decide(e.pk, self.ops2, 'APPROVE')
        e = adjustments.decide(e.pk, self.fin, 'APPROVE')
        self.assertEqual(e.current_step, ApprovalStep.RELEASE)
        # same finance person: the same-actor guard, before the gate
        with self.assertRaisesMessage(adjustments.NotAuthorized, 'previous step'):
            adjustments.decide(e.pk, self.fin, 'APPROVE')
        with mock.patch.object(adjustments, 'ADVICE_PRINTS_ADJUSTMENTS', False):
            with self.assertRaisesMessage(adjustments.AdjustmentError,
                                          'RELEASE IS NOT OPEN'):
                adjustments.decide(e.pk, self.fin2, 'APPROVE')
            e.refresh_from_db()
            self.assertEqual(e.status, AdjustmentStatus.IN_CHAIN)
            self.assertEqual(
                e.decisions.filter(step=ApprovalStep.RELEASE).count(), 0)
            # and the actions payload says so, without pretending
            acts = adjustments.actions_for(e, self.fin2)
            self.assertFalse(acts['approve'])
            self.assertTrue(acts['reject'])
            self.assertIn('not open', acts['blocked_reason'])
            self.assertFalse(
                adjustments.index('2026-07', user=self.viewer)['release_open'])

    def test_release_is_open_and_the_entry_awaits_a_payout(self):
        # Build note 4: the gate is open, the final step signs, and the
        # released entry names its advice line while it waits for the
        # partner's next generated payout (invoices.generate_batch links it).
        e = adjustments.submit(self._draft().pk, self.ops)
        e = adjustments.decide(e.pk, self.ops2, 'APPROVE')
        e = adjustments.decide(e.pk, self.fin, 'APPROVE')
        acts = adjustments.actions_for(e, self.fin2)
        self.assertTrue(acts['approve'])
        self.assertTrue(acts['reject'])
        self.assertEqual(acts['blocked_reason'], '')
        e = adjustments.decide(e.pk, self.fin2, 'APPROVE')
        self.assertEqual(e.status, AdjustmentStatus.RELEASED)
        self.assertEqual(e.current_step, '')
        self.assertEqual(e.decisions.filter(step=ApprovalStep.RELEASE).count(), 1)
        row = adjustments.detail(e.pk, self.viewer)
        self.assertTrue(row['prints_on_advice'])
        self.assertEqual(row['advice_line_label'], 'Adjustment - Reward')
        self.assertIsNone(row['payout_batch'])
        self.assertEqual(row['actions'], {
            'edit': False, 'submit': False, 'approve': False, 'reject': False,
            'archive': False, 'raise_again': False, 'blocked_reason': ''})
        self.assertTrue(
            adjustments.index('2026-07', user=self.viewer)['release_open'])
        # released is terminal: not even Admin archives it
        with self.assertRaisesMessage(adjustments.AdjustmentError, 'RELEASED'):
            adjustments.archive(e.pk, self.admin)

    def test_the_raiser_never_releases(self):
        e = adjustments.submit(self._draft(actor=self.fin).pk, self.fin)
        e = adjustments.decide(e.pk, self.ops2, 'APPROVE')
        e = adjustments.decide(e.pk, self.fin2, 'APPROVE')
        with self.assertRaisesMessage(adjustments.NotAuthorized, 'signs nothing'):
            adjustments.decide(e.pk, self.fin, 'APPROVE')

    def test_only_the_raiser_may_submit_so_the_first_signature_is_theirs(self):
        # Refuter (s109 follow-on 4): Finance / Admin could submit an Ops
        # draft, the OPERATIONS row then carried the SUBMITTER's name, and
        # the raiser was free to sign REVIEW on their own entry.
        e = self._draft(actor=self.ops)
        for other in (self.fin, self.admin, self.ops2):
            with self.assertRaisesMessage(adjustments.NotAuthorized,
                                          'raised this adjustment'):
                adjustments.submit(e.pk, other)
        acts = adjustments.actions_for(e, self.fin)
        self.assertFalse(acts['submit'])
        self.assertTrue(acts['edit'])
        e = adjustments.submit(e.pk, self.ops)
        self.assertEqual(e.decisions.get().decided_by, e.raised_by)

    def test_the_raiser_signs_nothing_after_submission(self):
        e = adjustments.submit(self._draft(actor=self.ops).pk, self.ops)
        with self.assertRaisesMessage(adjustments.NotAuthorized, 'previous step'):
            adjustments.decide(e.pk, self.ops, 'APPROVE')          # REVIEW
        e = adjustments.decide(e.pk, self.ops2, 'APPROVE')
        e = adjustments.decide(e.pk, self.fin, 'APPROVE')           # APPROVE
        # a Finance raiser at APPROVE, past the same-actor window
        f = adjustments.submit(self._draft(actor=self.fin).pk, self.fin)
        f = adjustments.decide(f.pk, self.ops2, 'APPROVE')
        with self.assertRaisesMessage(adjustments.NotAuthorized, 'signs nothing'):
            adjustments.decide(f.pk, self.fin, 'APPROVE')
        self.assertIn('raised this adjustment',
                      adjustments.actions_for(f, self.fin)['blocked_reason'])

    def test_non_finite_and_absurd_amounts_are_refused_not_crashed(self):
        for bad, word in (('NaN', 'finite'), ('sNaN', 'finite'),
                          ('Infinity', 'finite'), ('-Infinity', 'finite'),
                          ('1e30', 'limit'), ('inf', 'finite')):
            with self.assertRaisesMessage(adjustments.AdjustmentError, word):
                self._draft(gross=bad)

    def test_non_text_inputs_are_refused_in_the_services_words(self):
        with self.assertRaisesMessage(adjustments.AdjustmentError, 'must be text'):
            adjustments.create_draft(self.ops, self.partner.pk, '2026-07',
                                     'REWARD', '10.00', ['not', 'text'])
        with self.assertRaisesMessage(adjustments.AdjustmentError, 'must be text'):
            self._draft(evidence_ref={'a': 1})
        with self.assertRaisesMessage(adjustments.AdjustmentError, 'must be text'):
            self._draft(linked_policy_no=42)
        with self.assertRaisesMessage(adjustments.AdjustmentError, 'longer than'):
            self._draft(linked_policy_no='X' * 101)
        e = adjustments.submit(self._draft().pk, self.ops)
        with self.assertRaisesMessage(adjustments.AdjustmentError, 'must be text'):
            adjustments.decide(e.pk, self.ops2, 'REJECT', note=['x'])
        with self.assertRaisesMessage(adjustments.AdjustmentError, 'longer than'):
            adjustments.decide(e.pk, self.ops2, 'REJECT', note='n' * 501)

    def test_partner_ids_and_filters_are_whole_numbers_in_range(self):
        for bad in (True, 1.5, 'abc', 10 ** 20, -1, 0, None):
            with self.assertRaises(adjustments.AdjustmentError):
                adjustments.create_draft(self.ops, bad, '2026-07', 'REWARD',
                                         '10.00', 'a reward on the June policy')
        with self.assertRaises(adjustments.AdjustmentError):
            adjustments.index('2026-07', user=self.viewer, partner_id='abc')
        with self.assertRaises(adjustments.AdjustmentError):
            adjustments.index('2026-07', user=self.viewer,
                              partner_id='99999999999999999999')
        page = adjustments.index('2026-07', user=self.viewer,
                                 partner_id=str(self.partner.pk))
        self.assertEqual(page['rows'], [])

    def test_percentages_are_stored_at_the_configs_own_precision(self):
        # Refuter: a config of 18.125 / 2.075 must survive the snapshot
        # exactly, or submit's re-derivation compare can never hold.
        models.CalcConfig.objects.all().delete()
        for key, qual, val in ((models.ConfigKey.GST_PCT, '', '18.125'),
                               (models.ConfigKey.TDS_PCT,
                                models.TdsBasis.ORGANISATION, '2.075')):
            models.CalcConfig.objects.create(key=key, qualifier=qual,
                                             value=Decimal(val), effective_month=JUL)
        e = self._draft(gross='1000.00')
        e.refresh_from_db()
        self.assertEqual(e.gst_pct, Decimal('18.1250'))
        self.assertEqual(e.tds_pct, Decimal('2.0750'))
        back = engine.compute_from_gross(Decimal('1000.00'), Decimal('2.075'),
                                         Decimal('18.125'), True)
        self.assertEqual(e.net_payable, back['net_payable'])
        self.assertEqual(e.net_payable, Decimal('1160.50'))
        adjustments.submit(e.pk, self.ops)          # the exact compare holds
        row = adjustments.detail(e.pk, self.ops)
        # the wire carries the snapshot EXACTLY - not through the money
        # quantizer (18.125 must not leave as 18.13)
        self.assertEqual(row['gst_pct'], '18.125')
        self.assertEqual(row['tds_pct'], '2.075')
        self.assertIn('GST 18.125%', row['provenance']['gst'])

    def test_admin_is_universal_as_a_role_never_as_an_identity(self):
        e = adjustments.submit(self._draft().pk, self.ops)
        e = adjustments.decide(e.pk, self.admin, 'APPROVE')     # REVIEW
        with self.assertRaisesMessage(adjustments.NotAuthorized, 'previous step'):
            adjustments.decide(e.pk, self.admin, 'APPROVE')     # APPROVE, same person

    # -- archive ---------------------------------------------------------
    def test_archive_is_admin_only_and_draft_or_rejected_only(self):
        e = self._draft()
        with self.assertRaises(adjustments.NotAuthorized):
            adjustments.archive(e.pk, self.fin)
        e2 = adjustments.submit(self._draft().pk, self.ops)
        with self.assertRaisesMessage(adjustments.AdjustmentError, 'Only a DRAFT'):
            adjustments.archive(e2.pk, self.admin)
        e = adjustments.archive(e.pk, self.admin)
        self.assertEqual(e.status, AdjustmentStatus.ARCHIVED)

    # -- read projections -----------------------------------------------
    def test_index_summarises_by_status_and_hides_archived_by_default(self):
        self._draft()
        adjustments.submit(self._draft().pk, self.ops)
        adjustments.archive(self._draft().pk, self.admin)
        page = adjustments.index('2026-07', user=self.viewer)
        self.assertEqual(page['summary']['DRAFT']['count'], 1)
        self.assertEqual(page['summary']['IN_CHAIN']['count'], 1)
        self.assertEqual(page['summary']['IN_CHAIN']['net_payable'], '11600.00')
        # RECALIBRATED at the screen build: "All" carries the archived entry
        # too (the spec: archived is shown only under All) - 3 rows; the
        # strip still counts the four live statuses (no ARCHIVED cell).
        self.assertEqual(len(page['rows']), 3)
        self.assertNotIn('ARCHIVED', page['summary'])
        self.assertFalse(page['can_raise'])
        # RECALIBRATED build note 4: the gate is open
        self.assertTrue(page['release_open'])
        only = adjustments.index('2026-07', user=self.viewer, status='ARCHIVED')
        self.assertEqual(len(only['rows']), 1)
        drafts = adjustments.index('2026-07', user=self.viewer, status='DRAFT')
        self.assertEqual(len(drafts['rows']), 1)

    def test_detail_carries_provenance_and_timeline(self):
        e = adjustments.submit(self._draft().pk, self.ops)
        d = adjustments.detail(e.pk, self.ops2)
        self.assertIn('GST 18% - partner GST-registered', d['provenance']['gst'])
        self.assertNotIn('18.0000', d['provenance']['gst'])
        self.assertIn('TDS 2% - organisation', d['provenance']['tds'])
        self.assertIn('compute_from_gross', d['provenance']['formula'])
        self.assertEqual(len(d['timeline']), 1)
        self.assertTrue(d['actions']['approve'])
        self.assertEqual(d['next'], {'step': 'REVIEW', 'step_label': 'Review',
                                     'roles': ['OPERATIONS'],
                                     'role_labels': ['Operations']})
        self.assertEqual(d['current_step_label'], 'Review')
        self.assertEqual(d['timeline'][0]['step_label'], 'Operations check')

    def test_the_service_never_imports_the_engine(self):
        assert_no_engine_import(self, adjustments)


class EndpointTests(APITestCase):
    def setUp(self):
        seed_config(JUL)
        self.partner = make_partner('Adj Partner', gst=False)
        self.ops = user('ops1', Role.OPERATIONS)
        self.viewer = user('view', Role.VIEWER)
        self.body = {'partner_id': self.partner.pk, 'cycle_month': '2026-07',
                     'kind': 'REWARD', 'gross_amount': '500.00',
                     'reason': 'a reward agreed on the June policy'}

    def test_viewer_reads_but_cannot_raise(self):
        self.client.force_login(self.viewer)
        self.assertEqual(self.client.get('/api/adjustments/?cycle=2026-07')
                         .status_code, 200)
        resp = self.client.post('/api/adjustments/', self.body, format='json')
        self.assertEqual(resp.status_code, 403)

    def test_ops_raises_submits_and_the_payload_is_explainable(self):
        self.client.force_login(self.ops)
        resp = self.client.post('/api/adjustments/', self.body, format='json')
        self.assertEqual(resp.status_code, 201, resp.data)
        pk = resp.data['id']
        self.assertEqual(resp.data['net_payable'], '495.00')     # 1% TDS, no GST
        self.assertEqual(resp.data['provenance']['gst'],
                         'No GST - partner is not GST-registered')
        resp = self.client.post('/api/adjustments/%d/submit/' % pk)
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data['status'], 'IN_CHAIN')
        self.assertEqual(resp.data['current_step'], 'REVIEW')
        # the raiser at the next step: 403 with the reason
        resp = self.client.post('/api/adjustments/%d/decide/' % pk,
                                {'decision': 'APPROVE'}, format='json')
        self.assertEqual(resp.status_code, 403)
        self.assertIn('previous step', resp.data['detail'])

    def test_bad_input_is_a_loud_400_and_unknown_is_404(self):
        self.client.force_login(self.ops)
        resp = self.client.post('/api/adjustments/',
                                dict(self.body, gross_amount='-1'), format='json')
        self.assertEqual(resp.status_code, 400)
        self.assertIn('greater than zero', resp.data['detail'])
        self.assertEqual(self.client.get('/api/adjustments/999999/').status_code, 404)

    def test_the_refuters_five_hundreds_are_now_four_hundreds(self):
        import json
        self.client.force_login(self.ops)
        for bad in ('NaN', 'Infinity', 'sNaN'):
            resp = self.client.post('/api/adjustments/',
                                    dict(self.body, gross_amount=bad), format='json')
            self.assertEqual(resp.status_code, 400, bad)
            self.assertIn('finite', resp.data['detail'])
        resp = self.client.post('/api/adjustments/', data=json.dumps([]),
                                content_type='application/json')
        self.assertEqual(resp.status_code, 400)
        self.assertIn('JSON object', resp.data['detail'])
        resp = self.client.post('/api/adjustments/',
                                dict(self.body, reason=['x']), format='json')
        self.assertEqual(resp.status_code, 400)
        self.assertIn('must be text', resp.data['detail'])
        resp = self.client.get('/api/adjustments/?cycle=2026-07&partner=99999999999999999999')
        self.assertEqual(resp.status_code, 400)
        resp = self.client.get('/api/adjustments/?cycle=2026-07&partner=abc')
        self.assertEqual(resp.status_code, 400)
        resp = self.client.get('/api/adjustments/?cycle=2026-07&status=BOGUS')
        self.assertEqual(resp.status_code, 400)
        pk = self.client.post('/api/adjustments/', self.body, format='json').data['id']
        self.client.post('/api/adjustments/%d/submit/' % pk)
        resp = self.client.post('/api/adjustments/%d/decide/' % pk,
                                data=json.dumps('APPROVE'),
                                content_type='application/json')
        self.assertEqual(resp.status_code, 400)

    def test_submit_carries_the_raisers_note_over_the_wire(self):
        # The screen's submit confirm posts {note}; the view must hand it to
        # the service (reverting views.py alone drops the note -> RED).
        self.client.force_login(self.ops)
        pk = self.client.post('/api/adjustments/', self.body, format='json').data['id']
        resp = self.client.post('/api/adjustments/%d/submit/' % pk,
                                {'note': 'figures match the sheet'}, format='json')
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data['timeline'][0]['note'], 'figures match the sheet')
        self.assertEqual(resp.data['timeline'][0]['step_label'], 'Operations check')
        self.assertEqual(resp.data['current_step_label'], 'Review')

    def test_an_anonymous_request_is_refused(self):
        self.assertIn(self.client.get('/api/adjustments/?cycle=2026-07')
                      .status_code, (401, 403))


class PayoutLinkTests(TestCase):
    """ADJ-1 build note 4: WHERE a released entry prints. select_for is the
    one selection generate_batch persists (released, unprinted, due on or
    before the cycle, oldest first); apply / unapply are audited per row;
    unapplied_for is the drift leg; the projection names the batch."""

    def setUp(self):
        seed_config(date(2026, 6, 1))
        self.partner = make_partner('Line Partner', gst=True,
                                    tds_basis=models.TdsBasis.ORGANISATION)
        self.other = make_partner('Other Line Partner', gst=True,
                                  tds_basis=models.TdsBasis.ORGANISATION)
        self.ops = user('lops', Role.OPERATIONS)
        self.ops2 = user('lops2', Role.OPERATIONS)
        self.fin = user('lfin', Role.FINANCE)
        self.fin2 = user('lfin2', Role.FINANCE)

    def _draft(self, cycle='2026-07', gross='10000.00', partner=None,
               kind='REWARD'):
        return adjustments.create_draft(
            self.ops, (partner or self.partner).pk, cycle, kind, gross,
            'reward agreed by mail for the earlier policy')

    def _released(self, **kw):
        e = adjustments.submit(self._draft(**kw).pk, self.ops)
        e = adjustments.decide(e.pk, self.ops2, 'APPROVE')
        e = adjustments.decide(e.pk, self.fin, 'APPROVE')
        return adjustments.decide(e.pk, self.fin2, 'APPROVE')

    def _in_chain(self, **kw):
        return adjustments.submit(self._draft(**kw).pk, self.ops)

    def _batch(self, month=JUL, partner=None,
               status=models.PayoutBatchStatus.GENERATED):
        return models.PayoutBatch.objects.create(
            month=month, partner=partner or self.partner, run_no=1,
            status=status, total_gross_referral=Decimal('100.00'),
            total_gst=Decimal('18.00'), total_tds=Decimal('2.00'),
            total_net_payable=Decimal('116.00'))

    def test_select_for_is_released_unprinted_due_by_the_cycle_oldest_first(self):
        jun = self._released(cycle='2026-06')
        jul = self._released(cycle='2026-07')
        self._released(cycle='2026-08')                    # a later cycle: not yet
        self._in_chain(cycle='2026-07')                    # not released: never
        self._released(cycle='2026-07', partner=self.other)  # someone else's
        printed = self._released(cycle='2026-07', gross='500.00')
        b = self._batch()
        printed.payout_batch = b
        printed.save(update_fields=['payout_batch'])       # already printed
        chosen = adjustments.select_for(self.partner.pk, JUL)
        self.assertEqual([e.pk for e in chosen], [jun.pk, jul.pk])
        self.assertEqual(adjustments.adjustments_total(chosen),
                         Decimal('23200.00'))
        # the prefetched shape agrees, in ONE query for every partner
        with self.assertNumQueries(1):
            by_partner = adjustments.open_by_partner(JUL)
        self.assertEqual([e.pk for e in by_partner[self.partner.pk]],
                         [jun.pk, jul.pk])
        self.assertEqual(
            [e.pk for e in adjustments.select_for(
                self.partner.pk, JUL, by_partner[self.partner.pk])],
            [jun.pk, jul.pk])
        # June's own cycle sees only June's; nothing to select = []
        self.assertEqual([e.pk for e in adjustments.select_for(
            self.partner.pk, date(2026, 6, 1))], [jun.pk])
        self.assertEqual(adjustments.select_for(self.partner.pk, None), [])
        self.assertEqual(adjustments.select_for(None, JUL), [])
        # a prefetched list is filtered by the cycle again - a June-only
        # view of the same list drops July's entry
        self.assertEqual(
            [e.pk for e in adjustments.select_for(
                self.partner.pk, date(2026, 6, 1), by_partner[self.partner.pk])],
            [jun.pk])
        # applied_by_batch: the printed lines of every batch in the cycle
        by_batch = adjustments.applied_by_batch(JUL)
        self.assertEqual([e.pk for e in by_batch[b.pk]], [printed.pk])
        self.assertEqual([e.pk for e in adjustments.applied_on(b, by_batch)],
                         [printed.pk])

    def test_the_advice_line_label_is_the_kind_and_names_a_carried_cycle(self):
        jun = self._released(cycle='2026-06')
        self.assertEqual(adjustments.advice_line_label(jun),
                         'Adjustment - Reward')
        self.assertEqual(adjustments.advice_line_label(jun, date(2026, 6, 1)),
                         'Adjustment - Reward')
        self.assertEqual(adjustments.advice_line_label(jun, JUL),
                         'Adjustment - Reward (for June 2026)')
        corr = self._released(cycle='2026-07', kind='CORRECTION')
        self.assertEqual(adjustments.advice_line_label(corr, JUL),
                         'Adjustment - Correction')
        other = self._released(cycle='2026-07', kind='OTHER')
        self.assertEqual(adjustments.advice_line_label(other),
                         'Adjustment - Other')

    def test_apply_links_and_audits_and_unapply_reverses_it(self):
        e = self._released()
        b = self._batch()
        applied = adjustments.apply_to_batch(b, self.fin)
        self.assertEqual([x.pk for x in applied], [e.pk])
        e.refresh_from_db()
        self.assertEqual(e.payout_batch_id, b.pk)
        self.assertEqual([x.pk for x in adjustments.applied_on(b)], [e.pk])
        # printed: no longer open for any later payout
        self.assertEqual(adjustments.select_for(self.partner.pk, JUL), [])
        row = models.AuditLog.objects.get(action='adjustment_applied')
        self.assertEqual(row.entity_id, str(e.pk))
        self.assertEqual(row.after_values['batch_id'], b.pk)
        self.assertEqual(row.after_values['batch_month'], '2026-07-01')
        self.assertEqual(row.after_values['advice_line'], 'Adjustment - Reward')
        self.assertEqual(row.after_values['net_payable'], '11600.00')
        self.assertIsNone(row.before_values['payout_batch_id'])
        self.assertEqual(row.after_values['payout_batch_id'], b.pk)
        # the projection says where it printed, and quotes the line as
        # the advice printed it (a carried entry names its cycle)
        ref = adjustments.detail(e.pk, self.fin)['payout_batch']
        self.assertEqual((ref['id'], ref['month'], ref['run_no'],
                          ref['status'], ref['status_label']),
                         (b.pk, '2026-07-01', 1, 'GENERATED', 'Generated'))
        self.assertEqual(adjustments.detail(e.pk, self.fin)['advice_line_label'],
                         'Adjustment - Reward')
        # a second apply finds nothing new; a linked entry handed in
        # explicitly is skipped, never re-linked
        self.assertEqual(adjustments.apply_to_batch(b, self.fin), [])
        self.assertEqual(adjustments.apply_to_batch(b, self.fin, entries=[e]), [])
        self.assertEqual([x.pk for x in adjustments.lock_for(self.partner.pk, JUL)], [])
        # unapply re-opens it, audited
        self.assertEqual(adjustments.unapply_from_batch(b, self.fin), 1)
        e.refresh_from_db()
        self.assertIsNone(e.payout_batch_id)
        self.assertEqual([x.pk for x in adjustments.select_for(
            self.partner.pk, JUL)], [e.pk])
        un = models.AuditLog.objects.get(action='adjustment_unapplied')
        self.assertEqual(un.after_values['reason'], 'payout batch re-generated')
        self.assertEqual(un.before_values['payout_batch_id'], b.pk)
        self.assertIsNone(adjustments.detail(e.pk, self.fin)['payout_batch'])
        self.assertEqual(adjustments.unapply_from_batch(b, self.fin), 0)
        # a carried entry quotes the line the advice printed while linked
        # ('(for June 2026)' on a July batch) and the bare label once unlinked
        jun = self._released(cycle='2026-06', gross='1000.00', kind='CORRECTION')
        self.assertEqual([x.pk for x in adjustments.apply_to_batch(b, self.fin)],
                         [jun.pk, e.pk])
        self.assertEqual(adjustments.detail(jun.pk, self.fin)['advice_line_label'],
                         'Adjustment - Correction (for June 2026)')
        self.assertEqual(adjustments.unapply_from_batch(b, self.fin), 2)
        self.assertEqual(adjustments.detail(jun.pk, self.fin)['advice_line_label'],
                         'Adjustment - Correction')
        # an explicit list links what the caller locked - the objects must
        # carry the link state the database has (generate re-reads them)
        e.refresh_from_db()
        self.assertEqual(adjustments.apply_to_batch(b, self.fin,
                                                    entries=[e]), [e])
        self.assertEqual(adjustments.unapply_from_batch(b, self.fin), 1)

    def test_unapplied_for_is_the_drift_leg(self):
        b = self._batch()
        self.assertEqual(adjustments.unapplied_for(b), [])
        e = self._released()
        self.assertEqual([x.pk for x in adjustments.unapplied_for(b)], [e.pk])
        adjustments.apply_to_batch(b, self.fin)
        self.assertEqual(adjustments.unapplied_for(b), [])
        self.assertEqual(adjustments.unapplied_for(None), [])

    def test_the_store_pins_the_link_to_released_and_the_total_non_negative(self):
        e = self._in_chain()
        b = self._batch()
        e.payout_batch = b
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                e.save(update_fields=['payout_batch'])
        b.total_adjustments = Decimal('-0.01')
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                b.save(update_fields=['total_adjustments'])
        b.total_adjustments = Decimal('0.00')
        b.save(update_fields=['total_adjustments'])
        self.assertEqual(b.amount_payable, Decimal('116.00'))
        # the lines are INSIDE the net: 'of which' never adds to what is paid,
        # and the store refuses an 'of which' larger than the net
        b.total_adjustments = Decimal('100.00')
        self.assertEqual(b.amount_payable, Decimal('116.00'))
        b.total_adjustments = Decimal('116.01')
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                b.save(update_fields=['total_adjustments'])

    def test_every_audit_action_is_declared_once(self):
        # the tuple is the single source the audit SCOPE docstring is
        # pinned against (tests_audit_coverage); the line module's pair
        # joins it from the module that writes them
        from core import adjustment_lines
        self.assertEqual(len(set(adjustments.ADJUSTMENT_AUDIT_ACTIONS)),
                         len(adjustments.ADJUSTMENT_AUDIT_ACTIONS))
        for action in ('adjustment_applied', 'adjustment_unapplied',
                       'adjustment_decided', 'adjustment_created'):
            self.assertIn(action, adjustments.ADJUSTMENT_AUDIT_ACTIONS)
        for action in adjustment_lines.LINE_AUDIT_ACTIONS:
            self.assertIn(action, adjustments.ADJUSTMENT_AUDIT_ACTIONS)
        # the service re-exports the line module's API, one definition
        self.assertIs(adjustments.select_for, adjustment_lines.select_for)
        self.assertIs(adjustments.apply_to_batch, adjustment_lines.apply_to_batch)
        assert_no_engine_import(self, adjustment_lines)
