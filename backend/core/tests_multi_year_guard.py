"""s101 / C-04: the multi-year premium BASE the platform cannot yet stand
behind - the guard, and what it must never touch.

D-25 settles that a multi-year policy is FRESH; what the rate MULTIPLIES is
CONTESTED (11 Aug: divide by tenure; 25 Aug: full premium for one policy,
"as we have received the commission on the entire net premium"). The moment
normalize reads 'Fresh Multi-Year' as FRESH, the frozen engine prices such a
policy on the full net premium - right for the one she confirmed, a plausible
number with nothing to look at for the next one. These tests pin the guard
AND the two things it must leave alone: an annual policy, and a policy whose
base the client confirmed (the audited per-policy attribute).

All fixtures SYNTHETIC.
"""
from datetime import date
from decimal import Decimal

from django.test import TestCase

from core import calc_runs, ingestion, models, multi_year_guard
from core.tests_recon import make_calc_record, make_partner, make_policy

JUL = date(2026, 7, 1)


def make_insurer(name='Acme Health Insurance Company Ltd'):
    return models.Insurer.objects.create(canonical_name=name)


def make_batch(cycle=JUL):
    return models.IngestionBatch.objects.create(
        cycle_month=cycle, source=models.PolicySource.UPLOAD,
        status=models.IngestionBatchStatus.CONSOLIDATED)


class MultiYearGuardPredicateTests(TestCase):
    def setUp(self):
        self.partner = make_partner('Multi Partner')
        self.insurer = make_insurer()
        self.n = 0

    def _record(self, plan_type='Fresh Multi-Year', attrs=None,
                status=None):
        self.n += 1
        policy = make_policy(self.partner, self.insurer,
                             policy_no='MY-%d' % self.n)
        policy.plan_type = plan_type
        policy.product_attributes = dict(attrs or {})
        policy.save(update_fields=['plan_type', 'product_attributes'])
        return make_calc_record(policy, status=status)

    def test_multi_year_plan_type_priced_at_full_is_a_finding(self):
        flag = multi_year_guard.flag_for(self._record())
        self.assertIsNotNone(flag)
        self.assertIsNone(flag['confirmed_base'])
        self.assertIn('MULTI-YEAR', flag['note'])
        # RECALIBRATED 2026-10-12 (MY-FULL-1): the note named C-04 as an
        # open question. It is settled (D-40) and the note now says what is
        # true - the rule divides, Concord does not, and where finance
        # confirms the full premium.
        self.assertIn('D-40', flag['note'])
        # RECALIBRATED 2026-10-14 (MY-1): it named only the full premium;
        # it now names both bases Finance confirms on the record.
        self.assertIn('premium divided by its term', flag['note'])
        self.assertNotIn('not settled', flag['note'])

    def test_unlisted_multi_year_spellings_still_flag(self):
        # s101 review: the flag FAILS SAFE. A spelling nobody listed must
        # hold, never pay - 'Multi Year (3 Yrs)', an en-dash, 'MultiYear'.
        for sub in ('Multi Year (3 Yrs)', 'MULTI' + chr(0x2013) + 'YEAR',
                    'MultiYear', 'multi year policy', 'Multi'):
            flag = multi_year_guard.flag_for(
                self._record(plan_type='Fresh', attrs={'plan_sub_type': sub}))
            self.assertIsNotNone(flag, sub)

    def test_multi_year_sub_type_beside_a_plain_fresh_is_a_finding(self):
        # The 25-Aug book carries the flag in Plan Sub Type on a plain
        # 'Fresh' row (7700057776). Same predicate, same finding.
        flag = multi_year_guard.flag_for(
            self._record(plan_type='Fresh',
                         attrs={'plan_sub_type': 'MULTI- YEAR '}))
        self.assertIsNotNone(flag)
        self.assertEqual(flag['plan_sub_type'], 'MULTI- YEAR ')

    def test_confirmed_full_premium_base_is_not_a_finding(self):
        # The one policy she confirmed (2800000046893900 000): the act
        # writes the audited per-policy attribute, and the guard steps back.
        flag = multi_year_guard.flag_for(self._record(attrs={
            multi_year_guard.CONFIRMED_BASE_ATTR:
                multi_year_guard.FULL_PREMIUM}))
        self.assertIsNone(flag)

    def test_an_unknown_confirmation_token_still_holds(self):
        # A base token nobody defined is not a confirmation - fail safe.
        flag = multi_year_guard.flag_for(self._record(attrs={
            multi_year_guard.CONFIRMED_BASE_ATTR: 'DIVIDED_BY_TENURE'}))
        self.assertIsNotNone(flag)
        self.assertEqual(flag['confirmed_base'], 'DIVIDED_BY_TENURE')

    def test_annual_policies_are_never_touched(self):
        for plan_type, sub in (('Fresh', 'Annually'), ('Renewal', None),
                               ('Fresh', ''), ('Port', None)):
            attrs = {'plan_sub_type': sub} if sub is not None else {}
            self.assertIsNone(multi_year_guard.flag_for(
                self._record(plan_type=plan_type, attrs=attrs)),
                (plan_type, sub))

    def test_a_hold_is_not_a_finding(self):
        # A HOLD is already loud; only records asserting a payable figure
        # are guarded.
        record = self._record(status=models.CommissionStatus.HOLD)
        self.assertIsNone(multi_year_guard.flag_for(record))

    def test_sweep_lists_findings_only(self):
        finding = self._record()
        self._record(plan_type='Fresh')
        result = multi_year_guard.sweep(
            models.CommissionRecord.objects.select_related(
                'policy', 'policy__partner'))
        self.assertEqual(result['totals']['policies'], 1)
        self.assertEqual(result['rows'][0]['record_id'], finding.id)


class RunSiteMultiYearHoldTests(TestCase):
    """calc_runs turns a finding into a HOLD at the ONLY production run site
    - the engine's arithmetic is untouched (seam (a)); what changes is what
    the platform does with a figure whose base is contested."""

    def setUp(self):
        from core.tests_engine import seed_d2_cell, seed_full_config
        seed_full_config()
        self.partner = make_partner('Run Partner',
                                    partner_type=models.PartnerType.TYPE_1,
                                    gst=True,
                                    tds_basis=models.TdsBasis.ORGANISATION)
        slab, _ = models.PartnerSlab.objects.get_or_create(
            code='TYPE_1', defaults=dict(label='Slab TYPE_1'))
        self.partner.partner_slab = slab
        self.partner.save(update_fields=['partner_slab'])
        seed_d2_cell(models.ProductLine.HEALTH, 'TYPE_1', 'S',
                     'Acme Health Insurance Company Ltd', '17.5')
        self.insurer = make_insurer()
        self.batch = make_batch()

    def _policy(self, policy_no, plan_type, attrs=None):
        policy = make_policy(self.partner, self.insurer, policy_no=policy_no,
                             net_premium='62221.00', batch=self.batch)
        policy.plan_type = plan_type
        policy.segment = 'S'
        policy.product_attributes = dict(attrs or {})
        policy.save(update_fields=['plan_type', 'segment',
                                   'product_attributes'])
        return policy

    def test_unconfirmed_multi_year_is_held_with_money_nulled(self):
        policy = self._policy('MY-RUN-1', 'Fresh Multi-Year')
        summary = calc_runs.run_cycle(JUL)
        record = policy.commission_record
        record.refresh_from_db()
        self.assertEqual(record.status, models.CommissionStatus.HOLD)
        self.assertTrue(record.hold_reason.startswith(
            calc_runs.MULTI_YEAR_HOLD_PREFIX))
        self.assertIsNone(record.net_payable)
        self.assertIsNone(record.rate_used)
        # applied_rules is KEPT so the cell that produced the figure is
        # still named for whoever triages.
        self.assertEqual(record.applied_rules['cell']['rate'], '17.5000')
        self.assertEqual(summary.multi_year_held, 1)
        self.assertEqual(summary.multi_year_held_ids, [record.pk])
        self.assertEqual(summary.as_dict()['multi_year_held'], 1)

    def test_confirmed_multi_year_prices_at_full_premium(self):
        # The July policy: her 25-Aug figure, 17.5% on the FULL premium.
        policy = self._policy('MY-RUN-2', 'Fresh Multi-Year', attrs={
            multi_year_guard.CONFIRMED_BASE_ATTR:
                multi_year_guard.FULL_PREMIUM})
        summary = calc_runs.run_cycle(JUL)
        record = policy.commission_record
        record.refresh_from_db()
        self.assertEqual(record.status, models.CommissionStatus.CALCULATED)
        self.assertEqual(record.rate_used, Decimal('17.5000'))
        self.assertEqual(record.net_payable, Decimal('10704.12'))
        self.assertEqual(summary.multi_year_held, 0)

    def test_annual_fresh_is_untouched_by_the_guard(self):
        policy = self._policy('MY-RUN-3', 'Fresh')
        calc_runs.run_cycle(JUL)
        record = policy.commission_record
        record.refresh_from_db()
        self.assertEqual(record.status, models.CommissionStatus.CALCULATED)


class PlatformAttributeSignatureTests(TestCase):
    """ingestion.client_attributes: the platform's own `concord:` note on a
    policy is never part of the client's row content, so a re-upload of the
    same book stages the confirmed policy as a DUPLICATE, not as an identity
    conflict against our own note."""

    def test_platform_keys_are_stripped_from_the_signature(self):
        attrs = {'type_of_policy': 'Family', 'plan_name': 'X',
                 multi_year_guard.CONFIRMED_BASE_ATTR: 'FULL_PREMIUM'}
        self.assertEqual(ingestion.client_attributes(attrs),
                         {'type_of_policy': 'Family', 'plan_name': 'X'})
        self.assertEqual(ingestion.client_attributes(None), {})

    def test_the_front_door_never_writes_a_platform_key(self):
        for name in ingestion.ATTRIBUTE_FIELDS:
            self.assertFalse(name.startswith(ingestion.PLATFORM_ATTR_PREFIX))
        self.assertTrue(multi_year_guard.CONFIRMED_BASE_ATTR.startswith(
            ingestion.PLATFORM_ATTR_PREFIX))

    def test_a_confirmed_policy_still_compares_equal_to_its_own_row(self):
        partner = make_partner('Sig Partner')
        insurer = make_insurer()
        policy = make_policy(partner, insurer, policy_no='SIG-1')
        policy.product_attributes = {'plan_name': 'X'}
        policy.save(update_fields=['product_attributes'])
        # Compare the two signature builders directly on the same content.
        row_fields = dict(
            product=policy.product, segment='', plan_type='',
            net_premium=policy.net_premium, sum_insured=None,
            vehicle_type='', ppt=None,
            product_attributes={'plan_name': 'X'},
            od_amount=None, tp_amount=None, gst_amount=None,
            customer_name='', login_date=None, ncb='', pt=None,
            lead_status='', remark='')
        before = ingestion._content_sig(partner.id, row_fields)
        self.assertEqual(before, ingestion._policy_sig(policy))
        policy.product_attributes[multi_year_guard.CONFIRMED_BASE_ATTR] = (
            multi_year_guard.FULL_PREMIUM)
        policy.save(update_fields=['product_attributes'])
        self.assertEqual(before, ingestion._policy_sig(policy),
                         'the platform note must not change the signature')
