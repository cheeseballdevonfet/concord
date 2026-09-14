"""ADJ-1 (D-39) partner adjustments - behavior suite (preship behavior gate).

Covers: the figures are the blessed back-half on the gross finance enters
(digit-equal to engine.compute_from_gross; GST-registered and non-GST; the
config-missing refusal), the DB constraints (gross > 0, reason present,
step iff in chain), the LOUD-at-entry validation, the chain (submit = the
raiser's Operations signature; the same-actor guard; the raiser-never-
releases guard; the role gate; reject needs a note), the FAIL-CLOSED release
gate, archive (Admin, DRAFT/REJECTED only), the audit rows, the endpoints
and their status codes, and the seam: adjustments.py never imports engine.
"""
from datetime import date
from decimal import Decimal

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
        self.assertFalse(adjustments.ADVICE_PRINTS_ADJUSTMENTS)
        e = adjustments.submit(self._draft().pk, self.ops)
        e = adjustments.decide(e.pk, self.ops2, 'APPROVE')
        e = adjustments.decide(e.pk, self.fin, 'APPROVE')
        self.assertEqual(e.current_step, ApprovalStep.RELEASE)
        # same finance person: the same-actor guard, before the gate
        with self.assertRaisesMessage(adjustments.NotAuthorized, 'previous step'):
            adjustments.decide(e.pk, self.fin, 'APPROVE')
        with self.assertRaisesMessage(adjustments.AdjustmentError,
                                      'RELEASE IS NOT OPEN'):
            adjustments.decide(e.pk, self.fin2, 'APPROVE')
        e.refresh_from_db()
        self.assertEqual(e.status, AdjustmentStatus.IN_CHAIN)
        self.assertEqual(e.decisions.filter(step=ApprovalStep.RELEASE).count(), 0)
        # and the actions payload says so, without pretending
        acts = adjustments.actions_for(e, self.fin2)
        self.assertFalse(acts['approve'])
        self.assertTrue(acts['reject'])
        self.assertIn('not open', acts['blocked_reason'])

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
        self.assertEqual(len(page['rows']), 2)
        self.assertFalse(page['can_raise'])
        self.assertFalse(page['release_open'])
        both = adjustments.index('2026-07', user=self.viewer, status='ARCHIVED')
        self.assertEqual(len(both['rows']), 1)

    def test_detail_carries_provenance_and_timeline(self):
        e = adjustments.submit(self._draft().pk, self.ops)
        d = adjustments.detail(e.pk, self.ops2)
        self.assertIn('GST 18', d['provenance']['gst'])
        self.assertIn('compute_from_gross', d['provenance']['formula'])
        self.assertEqual(len(d['timeline']), 1)
        self.assertTrue(d['actions']['approve'])
        self.assertEqual(d['next'], {'step': 'REVIEW', 'roles': ['OPERATIONS']})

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

    def test_an_anonymous_request_is_refused(self):
        self.assertIn(self.client.get('/api/adjustments/?cycle=2026-07')
                      .status_code, (401, 403))
