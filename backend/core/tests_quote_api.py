"""GRID-API-1 behaviour tests: the commission estimate for a quote.

What these prove:
  - PARITY: a quote prices to the same rate and the same five figures the
    engine gives the saved policy with the same inputs (the run's figures);
  - it WRITES NOTHING: no row in any table, proven by the SQL it issues;
  - bad input is refused field by field, never priced and never a 500;
  - what the run would hold comes back NOT_AVAILABLE with a reason code;
  - the key: shown once, stored only as a hash, Admin-only, audited,
    revocable, rate-limited, and useless on every staff endpoint;
  - no customer detail goes in or comes out.
"""
import datetime
import json
from decimal import Decimal
from unittest import mock

from django.core.cache import cache
from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from rest_framework.test import APIClient

from core import (api_clients, approvals, beyond_leads, engine, models,
                  motor_basis, quote_api)
from core.tests_motor_release import TATA, motor_grid
from core.tests_rate_resolver import (CYCLE, MONTH, make_cell, make_dim,
                                      make_partner, make_policy, make_scheme,
                                      make_slab, make_table, make_version,
                                      seed_config)

H = models.ProductLine.HEALTH
M = models.ProductLine.MOTOR
ACME = 'Acme Health Insurance Limited'
TODAY = datetime.date(2026, 6, 20)
URL = '/api/quote/estimate/'

RATES = {   # (business_type, sa_band) -> rate
    ('FRESH', 'SA_GTE_10L'): '24',
    ('FRESH', 'SA_LT_10L'): '22',
    ('RENEWAL', 'SA_GTE_10L'): '10',
    ('RENEWAL', 'SA_LT_10L'): '8.5',
    ('PORTABILITY', 'SA_GTE_10L'): '0',
    ('PORTABILITY', 'SA_LT_10L'): '0',
}


def health_grid(slab):
    version = make_version(product=H, slab=slab)
    make_dim(product=H, name='business_type', source_ref='business_type',
             weight=1)
    make_dim(product=H, name='rate_row',
             kind=models.DimensionMatchKind.MEMBERSHIP,
             source_ref='health_rate_row', weight=4)
    make_dim(product=H, name='sa_band',
             kind=models.DimensionMatchKind.BAND, source_ref='', weight=2)
    make_table(product=H, name='health_rate_row', source_field='insurer',
               entries=((ACME, 'ROW_ACME'),))
    make_scheme(product=H, dimension_name='sa_band',
                source_field='sum_insured', intervals=(
                    ('SA_GTE_10L', '1000000', True, None, False),
                    ('SA_LT_10L', '0', True, '1000000', False)))
    for (business, band), rate in RATES.items():
        make_cell(version, {'business_type': business, 'sa_band': band,
                            'rate_row': 'ROW_ACME'}, rate)
    return version


class QuoteCase(TestCase):
    def setUp(self):
        cache.clear()
        seed_config()
        self.slab = make_slab()
        self.partner = make_partner(name='Synthetic SaaS', slab=self.slab)
        self.partner.partner_code = 'XLNC'
        self.partner.save(update_fields=['partner_code'])
        health_grid(self.slab)
        motor_grid(slab=self.slab)
        motor_basis.load_motor_basis_matrix(MONTH)
        self.acme = models.Insurer.objects.create(canonical_name=ACME)
        models.InsurerAlias.objects.create(
            insurer=self.acme, raw_name='Acme Health Insurance Co Ltd')
        self.tata = models.Insurer.objects.create(canonical_name=TATA)

    def quote(self, **over):
        body = {'partner_code': 'XLNC', 'product': 'HEALTH',
                'insurer': ACME, 'business_type': 'FRESH',
                'net_premium': '10000.00', 'sum_insured': '1000000',
                'policy_date': CYCLE.isoformat()}
        body.update(over)
        return {k: v for k, v in body.items() if v is not None}

    def ask(self, **over):
        return quote_api.estimate(self.quote(**over), today=TODAY)


# ---------------------------------------------------------------------------
# Parity with the run
# ---------------------------------------------------------------------------

class ParityTests(QuoteCase):
    FIGURES = (('before_gst', 'gross_referral'), ('gst', 'gst_amount'),
               ('with_gst', 'final_referral'), ('tds', 'tds_amount'),
               ('net_payable', 'net_payable'))

    def assertSameAsEngine(self, answer, policy):
        result = engine.calculate_for_policy(policy)
        self.assertEqual(result.status, models.CommissionStatus.CALCULATED)
        self.assertEqual(answer['status'], quote_api.OK, answer)
        self.assertEqual(Decimal(answer['rate_pct']), result.rate_used)
        for public, field in self.FIGURES:
            self.assertEqual(Decimal(answer['commission'][public]),
                             getattr(result, field), public)
        self.assertEqual(Decimal(answer['tds_pct']), result.tds_pct)

    def test_health_quotes_price_exactly_as_the_saved_policy_does(self):
        for business, sum_insured, net in (
                ('FRESH', '1000000', '19316.21'),
                ('FRESH', '999999.99', '11813.00'),
                ('RENEWAL', '2500000', '45210.37'),
                ('RENEWAL', '300000', '7001.01'),
                ('Fresh', '1000000', '0.01'),
                ('renewal', '500000', '999999.99')):
            with self.subTest(business=business, si=sum_insured, net=net):
                saved = make_policy(self.partner, insurer=ACME, net=net,
                                    plan_type=business,
                                    sum_insured=sum_insured)
                answer = self.ask(business_type=business,
                                  sum_insured=sum_insured, net_premium=net)
                self.assertSameAsEngine(answer, saved)
                self.assertEqual(answer['base'],
                                 {'field': 'net_premium',
                                  'amount': str(Decimal(net))})

    def test_a_hand_worked_figure(self):
        """10,000 x 24% / 1.18 = 2033.898... -> 2033.90; GST 18% = 366.10;
        2400.00 with GST; TDS 2% of 2033.898 = 40.68; net 2359.32."""
        answer = self.ask()
        self.assertEqual(answer['rate_pct'], '24.00')
        self.assertEqual(answer['commission'], {
            'before_gst': '2033.90', 'gst': '366.10', 'with_gst': '2400.00',
            'tds': '40.68', 'net_payable': '2359.32'})
        self.assertIs(answer['estimated'], True)
        self.assertEqual(answer['grid']['slab'], self.slab.code)
        self.assertEqual(answer['grid']['effective_month'],
                         MONTH.isoformat())

    def test_a_partner_not_registered_for_gst_gets_no_gst(self):
        self.partner.gst_registered = False
        self.partner.save(update_fields=['gst_registered'])
        answer = self.ask()
        self.assertEqual(answer['commission']['gst'], '0.00')
        self.assertEqual(answer['commission']['with_gst'], '2033.90')
        saved = make_policy(self.partner, insurer=ACME,
                            sum_insured='1000000')
        self.assertSameAsEngine(answer, saved)

    def test_a_private_car_package_pays_on_the_od_premium(self):
        saved = make_policy(self.partner, product=M, insurer=TATA,
                            net='12000.00', od_amount='5000.00',
                            attrs={'type_of_policy': 'Comprehensive'})
        saved.vehicle_type = 'PVT - 4W'
        saved.save(update_fields=['vehicle_type'])
        for vehicle, policy_type in (('PVT_4W', 'COMPREHENSIVE'),
                                     ('pvt-4w', 'comprehensive'),
                                     ('Four Wheeler', 'Package'),
                                     ('PVT - 4W', 'Comprehensive')):
            with self.subTest(vehicle=vehicle, policy_type=policy_type):
                answer = self.ask(product='MOTOR', insurer=TATA,
                                  net_premium='12000.00',
                                  od_premium='5000.00', sum_insured=None,
                                  vehicle_type=vehicle,
                                  policy_type=policy_type)
                self.assertSameAsEngine(answer, saved)
                self.assertEqual(answer['base'], {'field': 'od_premium',
                                                  'amount': '5000.00'})
                # 5000 x 16% / 1.18 = 677.97 - never the 12,000 net
                self.assertEqual(answer['commission']['before_gst'],
                                 '677.97')

    def test_the_grid_for_the_policy_date_is_the_one_used(self):
        later = make_version(product=H, slab=self.slab,
                             month=datetime.date(2026, 9, 1))
        make_cell(later, {'business_type': 'FRESH', 'sa_band': 'SA_GTE_10L',
                          'rate_row': 'ROW_ACME'}, '30')
        self.assertEqual(self.ask()['rate_pct'], '24.00')
        self.assertEqual(self.ask(policy_date='2026-09-02')['rate_pct'],
                         '30.00')
        self.assertEqual(
            self.ask(policy_date='2026-09-02')['grid']['effective_month'],
            '2026-09-01')

    def test_no_policy_date_means_today(self):
        answer = quote_api.estimate(self.quote(policy_date=None),
                                    today=TODAY)
        self.assertEqual(answer['as_of'], TODAY.isoformat())
        self.assertEqual(answer['status'], quote_api.OK)

    def test_a_zero_rate_is_reported_as_zero_and_flagged(self):
        answer = self.ask(business_type='PORTABILITY')
        self.assertEqual(answer['status'], quote_api.OK)
        self.assertEqual(answer['rate_pct'], '0.00')
        self.assertIs(answer['zero_rate'], True)
        self.assertEqual(answer['commission']['net_payable'], '0.00')
        self.assertIn('The grid rate for this quote is zero.',
                      answer['warnings'])


class MultiYearTests(QuoteCase):
    def test_a_multi_year_health_quote_is_priced_on_premium_over_term(self):
        """30,000 over 3 years -> base 10,000 -> the hand-worked figures
        of ParityTests. It is the derivation the run uses for a confirmed
        multi-year policy (approvals.formula_set)."""
        answer = self.ask(net_premium='30000.00', policy_term_years=3)
        self.assertEqual(answer['status'], quote_api.OK)
        self.assertEqual(answer['multi_year'], {
            'term_years': 3, 'full_base': '30000.00',
            'divided_base': '10000.00'})
        self.assertEqual(answer['base']['amount'], '10000.00')
        self.assertEqual(answer['commission']['before_gst'], '2033.90')
        self.assertEqual(answer['commission']['net_payable'], '2359.32')

    def test_it_equals_the_runs_own_multi_year_derivation(self):
        from core import policy_facts
        saved = make_policy(self.partner, insurer=ACME, net='62221.00',
                            plan_type='Fresh Multi-Year',
                            sum_insured='1000000')
        saved.pt = 3
        saved.product_attributes = {
            policy_facts.MULTI_YEAR_BASE:
                '%s:3' % policy_facts.MULTI_YEAR_DIVIDE}
        saved.save()
        result = engine.calculate_for_policy(saved)
        record = mock.Mock(policy=saved, rate_used=result.rate_used,
                           tds_pct=result.tds_pct,
                           applied_rules=result.applied_rules)
        expected, problem = approvals.formula_set(record)
        self.assertIsNone(problem)
        answer = self.ask(net_premium='62221.00', policy_term_years=3,
                          business_type='Fresh Multi-Year')
        self.assertEqual(answer['status'], quote_api.OK, answer)
        self.assertEqual(Decimal(answer['commission']['before_gst']),
                         expected['gross_referral'])
        self.assertEqual(Decimal(answer['commission']['net_payable']),
                         expected['net_payable'])

    def test_a_one_year_term_changes_nothing(self):
        answer = self.ask(policy_term_years=1)
        self.assertIsNone(answer['multi_year'])
        self.assertEqual(answer['commission']['before_gst'], '2033.90')

    def test_multi_year_without_a_term_is_not_priced(self):
        answer = self.ask(business_type='Fresh Multi-Year')
        self.assertEqual(answer['reason_code'], 'MULTI_YEAR_TERM_NEEDED')

    def test_a_term_outside_the_range_is_not_priced(self):
        answer = self.ask(policy_term_years=11)
        self.assertEqual(answer['reason_code'],
                         'MULTI_YEAR_TERM_OUT_OF_RANGE')

    def test_a_motor_term_does_not_divide_the_premium(self):
        answer = self.ask(product='MOTOR', insurer=TATA,
                          net_premium='12000.00', od_premium='5000.00',
                          sum_insured=None, vehicle_type='PVT_4W',
                          policy_type='BUNDLE', policy_term_years=3)
        self.assertEqual(answer['status'], quote_api.OK)
        self.assertIsNone(answer['multi_year'])
        self.assertEqual(answer['commission']['before_gst'], '677.97')
        self.assertTrue(any('only used for health' in w
                            for w in answer['warnings']))


# ---------------------------------------------------------------------------
# It writes nothing
# ---------------------------------------------------------------------------

class NoWriteTests(QuoteCase):
    WRITE_WORDS = ('INSERT', 'UPDATE', 'DELETE', 'REPLACE', 'CREATE',
                   'ALTER', 'DROP')

    def _writes(self, captured):
        return [q['sql'] for q in captured
                if q['sql'].lstrip().upper().startswith(self.WRITE_WORDS)]

    def test_pricing_issues_no_write_statement(self):
        for over in ({}, {'business_type': 'RENEWAL'},
                     {'insurer': 'Nobody Insurance'},
                     {'sum_insured': None},
                     {'policy_term_years': 3},
                     {'product': 'MOTOR', 'insurer': TATA,
                      'vehicle_type': 'PVT_4W', 'policy_type': 'OD',
                      'od_premium': '4000'}):
            with self.subTest(over=over):
                with CaptureQueriesContext(connection) as ctx:
                    quote_api.estimate(self.quote(**over), today=TODAY)
                self.assertEqual(self._writes(ctx.captured_queries), [])

    def test_no_policy_record_or_audit_row_appears(self):
        before = (models.Policy.objects.count(),
                  models.CommissionRecord.objects.count(),
                  models.AuditLog.objects.count())
        for _ in range(3):
            self.assertEqual(self.ask()['status'], quote_api.OK)
        after = (models.Policy.objects.count(),
                 models.CommissionRecord.objects.count(),
                 models.AuditLog.objects.count())
        self.assertEqual(before, after)

    def test_even_a_write_inside_pricing_is_rolled_back(self):
        """The belt: pricing runs in a transaction that is always rolled
        back, so a future change that wrote a row could not keep it."""
        def writes_then_prices(policy, as_of=None, config=None):
            models.Insurer.objects.create(canonical_name='Leaked row')
            return real(policy, as_of=as_of, config=config)
        real = engine.calculate_for_policy
        with mock.patch.object(engine, 'calculate_for_policy',
                               writes_then_prices):
            self.assertEqual(self.ask()['status'], quote_api.OK)
        self.assertFalse(models.Insurer.objects.filter(
            canonical_name='Leaked row').exists())

    def test_a_crash_inside_pricing_is_not_a_guess(self):
        with mock.patch.object(engine, 'calculate_for_policy',
                               side_effect=RuntimeError('boom')):
            with self.assertLogs('core.quote_api', level='ERROR'):
                answer = self.ask()
        self.assertEqual(answer['status'], quote_api.NOT_AVAILABLE)
        self.assertEqual(answer['reason_code'], 'ERROR')
        self.assertNotIn('commission', answer)


# ---------------------------------------------------------------------------
# Input that cannot be read
# ---------------------------------------------------------------------------

class InvalidInputTests(QuoteCase):
    def assertInvalid(self, field, **over):
        answer = self.ask(**over)
        self.assertEqual(answer['status'], quote_api.INVALID, answer)
        self.assertIn(field, answer['errors'], answer)
        self.assertNotIn('commission', answer)
        return answer

    def test_each_required_field_is_required(self):
        for field in ('partner_code', 'product', 'insurer', 'business_type',
                      'net_premium'):
            with self.subTest(field=field):
                answer = self.assertInvalid(field, **{field: None})
                self.assertEqual(answer['errors'][field], 'Required.')
                answer = self.assertInvalid(field, **{field: '   '})

    def test_every_missing_field_is_named_at_once(self):
        answer = quote_api.estimate({}, today=TODAY)
        self.assertEqual(sorted(answer['errors']),
                         ['business_type', 'insurer', 'net_premium',
                          'partner_code', 'product'])

    def test_a_premium_that_is_not_a_usable_number_is_refused(self):
        for bad in ('abc', '-1', -5, 'NaN', 'Infinity', '-Infinity', True,
                    [1], {'a': 1}, '1e400', '1000000000000', float('inf'),
                    float('nan'), '12,34x'):
            with self.subTest(bad=bad):
                self.assertInvalid('net_premium', net_premium=bad)

    def test_the_number_spellings_a_caller_really_sends_are_read(self):
        for sent, want in (('19316.21', '19316.21'), (19316.21, '19316.21'),
                           (11813, '11813.00'), ('11,813', '11813.00'),
                           (' 2989 ', '2989.00'), ('1e3', '1000.00')):
            with self.subTest(sent=sent):
                answer = self.ask(net_premium=sent)
                self.assertEqual(answer['status'], quote_api.OK, answer)
                self.assertEqual(answer['base']['amount'], want)

    def test_more_than_two_decimals_is_rounded_and_said(self):
        answer = self.ask(net_premium='10000.005')
        self.assertEqual(answer['base']['amount'], '10000.01')
        self.assertIn('net_premium was rounded to 2 decimals.',
                      answer['warnings'])

    def test_bad_optional_numbers_are_refused_not_ignored(self):
        self.assertInvalid('sum_insured', sum_insured='ten lakh')
        self.assertInvalid('od_premium', od_premium=-1)
        self.assertInvalid('insured_age', insured_age=121)
        self.assertInvalid('insured_age', insured_age=-1)
        self.assertInvalid('insured_age', insured_age='45.5')
        self.assertInvalid('insured_age', insured_age=45.5)
        self.assertInvalid('insured_age', insured_age=True)
        self.assertInvalid('passengers', passengers='six')
        self.assertInvalid('premium_paying_term', premium_paying_term=101)
        self.assertInvalid('policy_term_years', policy_term_years=0)

    def test_a_bad_date_is_refused(self):
        for bad in ('14-12-2026', '2026/12/14', '2026-13-01', '2026-02-30',
                    'today', 20261214, '2019-12-31', '2028-01-01',
                    '2026-06-15; DROP TABLE'):
            with self.subTest(bad=bad):
                self.assertInvalid('policy_date', policy_date=bad)

    def test_a_date_with_a_time_is_read(self):
        for good in ('2026-06-15 23:48:13', '2026-06-15T23:48:13',
                     '2026-06-15T23:48:13Z', '2026-06-15T23:48:13+05:30'):
            with self.subTest(good=good):
                self.assertEqual(self.ask(policy_date=good)['as_of'],
                                 '2026-06-15')

    def test_text_fields_refuse_the_wrong_type_and_long_or_odd_text(self):
        self.assertInvalid('partner_code', partner_code=61)
        self.assertInvalid('insurer', insurer=['Acme'])
        self.assertInvalid('insurer', insurer='x' * 201)
        self.assertInvalid('plan_name', plan_name='Plan\x00Name')
        self.assertInvalid('ref', ref='r' * 101)

    def test_a_quote_that_is_not_an_object_is_refused(self):
        for bad in ([], 'text', 5, None, True):
            with self.subTest(bad=bad):
                answer = quote_api.estimate(bad, today=TODAY)
                self.assertEqual(answer['status'], quote_api.INVALID)
                self.assertIn('_', answer['errors'])

    def test_unknown_fields_are_ignored_and_said(self):
        answer = self.ask(customer_name='A Person', mobile='9999999999',
                          zzz=1)
        self.assertEqual(answer['status'], quote_api.OK)
        note = [w for w in answer['warnings'] if w.startswith('Ignored')]
        self.assertEqual(len(note), 1)
        self.assertIn('customer_name', note[0])
        dumped = json.dumps(answer)
        self.assertNotIn('A Person', dumped)
        self.assertNotIn('9999999999', dumped)

    def test_hostile_text_is_data_not_a_query(self):
        for text in ("' OR 1=1 --", '<script>alert(1)</script>',
                     '%s%s%s%n', '../../etc/passwd', '{{7*7}}',
                     'Robert"); DROP TABLE core_partner;--'):
            with self.subTest(text=text):
                self.assertEqual(self.ask(partner_code=text[:50])
                                 ['reason_code'], 'PARTNER_UNKNOWN')
                self.assertEqual(self.ask(insurer=text)['reason_code'],
                                 'INSURER_UNKNOWN')
        self.assertTrue(models.Partner.objects.filter(
            partner_code='XLNC').exists())


# ---------------------------------------------------------------------------
# Readable, but not priceable
# ---------------------------------------------------------------------------

class NotAvailableTests(QuoteCase):
    def assertNo(self, code, **over):
        answer = self.ask(**over)
        self.assertEqual(answer['status'], quote_api.NOT_AVAILABLE, answer)
        self.assertEqual(answer['reason_code'], code, answer)
        self.assertEqual(answer['reason'], quote_api.REASONS[code])
        self.assertNotIn('commission', answer)
        self.assertNotIn('rate_pct', answer)
        # nothing was estimated, so the answer does not say it was
        self.assertNotIn('estimated', answer)
        return answer

    def test_a_product_with_no_grid(self):
        self.assertNo('PRODUCT_NOT_COVERED', product='POCKET')

    def test_an_unknown_partner(self):
        self.assertNo('PARTNER_UNKNOWN', partner_code='MIGHTY')

    def test_missing_fields_are_named_only_when_they_could_be_why(self):
        # an unknown partner is not cured by sending the insured's age
        self.assertEqual(
            self.ask(partner_code='MIGHTY')['fields_not_sent'], [])
        self.assertEqual(
            self.ask(product='POCKET')['fields_not_sent'], [])

    def test_the_rate_text_rounds_half_up_never_half_even(self):
        # D-06: a half rounds UP. Decimal's default would give 18.0000.
        self.assertEqual(quote_api._rate_text(Decimal('18.00005')),
                         '18.0001')
        self.assertEqual(quote_api._rate_text(Decimal('18.0000')), '18.00')
        self.assertEqual(quote_api._rate_text(Decimal('33.3540')), '33.354')

    def test_a_reason_that_names_its_field_lists_only_that_field(self):
        answer = self.ask(business_type='Fresh Multi-Year')
        self.assertEqual(answer['reason_code'], 'MULTI_YEAR_TERM_NEEDED')
        self.assertEqual(answer['fields_not_sent'], ['policy_term_years'])
        self.assertEqual(
            quote_api._fields_not_sent('OD_PREMIUM_NEEDED', 'MOTOR', {}),
            ['od_premium'])
        self.assertEqual(
            quote_api._fields_not_sent(
                'OD_PREMIUM_NEEDED', 'MOTOR', {'od_premium': '1'}), [])

    def test_the_partner_code_is_matched_whatever_its_case(self):
        self.assertEqual(self.ask(partner_code='xlnc')['status'],
                         quote_api.OK)
        self.assertEqual(self.ask(partner_code=' Xlnc ')['partner_code'],
                         'XLNC')

    def test_a_code_two_partners_share_is_not_guessed(self):
        other = make_partner(name='Another partner', slab=self.slab)
        other.partner_code = 'xlnc'
        other.save(update_fields=['partner_code'])
        self.assertNo('PARTNER_UNKNOWN')

    def test_a_partner_that_is_not_paid(self):
        self.partner.is_payable = False
        self.partner.non_payable_reason = 'In-house.'
        self.partner.save(update_fields=['is_payable',
                                         'non_payable_reason'])
        self.assertNo('PARTNER_NOT_PAYABLE')

    def test_an_unknown_insurer_and_a_known_alias(self):
        self.assertNo('INSURER_UNKNOWN', insurer='Acme Health')
        answer = self.ask(insurer='ACME health insurance co ltd')
        self.assertEqual(answer['status'], quote_api.OK)
        self.assertEqual(answer['insurer'], ACME)

    def test_an_insurer_on_the_list_but_not_on_this_grid(self):
        self.assertNo('NOT_IN_GRID', insurer=TATA)

    def test_a_zero_premium(self):
        self.assertNo('ZERO_PREMIUM', net_premium='0')
        self.assertNo('ZERO_PREMIUM', net_premium=0.001)

    def test_a_business_type_concord_does_not_know(self):
        self.assertNo('BUSINESS_TYPE_UNKNOWN', business_type='NBM')

    def test_a_missing_sum_insured_is_named(self):
        answer = self.assertNo('DETAIL_NEEDED', sum_insured=None)
        self.assertIn('sum_insured', answer['fields_not_sent'])

    def test_a_date_before_any_grid(self):
        seed_config(month=datetime.date(2026, 1, 1))
        self.assertNo('NO_GRID_FOR_DATE', policy_date='2026-05-31')

    def test_a_date_before_gst_and_tds_are_set_up(self):
        self.assertNo('CONFIG_MISSING', policy_date='2026-05-31')

    def test_a_partner_with_no_slab(self):
        bare = make_partner(name='No slab partner', slab=None)
        bare.partner_code = 'BARE'
        bare.save(update_fields=['partner_code'])
        self.assertNo('PARTNER_SLAB_MISSING', partner_code='BARE')

    def test_renewals_held_for_a_partner(self):
        self.partner.renewal_hold_flag = True
        self.partner.save(update_fields=['renewal_hold_flag'])
        self.assertNo('RENEWAL_ON_HOLD', business_type='RENEWAL')
        self.assertEqual(self.ask()['status'], quote_api.OK)

    def motor(self, **over):
        body = dict(product='MOTOR', insurer=TATA, net_premium='12000.00',
                    od_premium='5000.00', sum_insured=None,
                    vehicle_type='PVT_4W', policy_type='COMPREHENSIVE')
        body.update(over)
        return body

    def test_a_car_package_without_its_od_premium(self):
        answer = self.assertNo('OD_PREMIUM_NEEDED',
                               **self.motor(od_premium=None))
        self.assertIn('od_premium', answer['fields_not_sent'])
        self.assertNo('OD_PREMIUM_NEEDED', **self.motor(od_premium='0'))

    def test_an_od_premium_above_the_net_premium(self):
        self.assertNo('OD_ABOVE_NET', **self.motor(od_premium='12000.01'))

    def test_a_motor_quote_without_its_vehicle_or_policy_type(self):
        for over in ({'vehicle_type': None}, {'policy_type': None},
                     {'vehicle_type': 'Tractor'},
                     {'policy_type': 'Liability only'}):
            with self.subTest(over=over):
                answer = self.ask(**self.motor(**over))
                self.assertEqual(answer['status'], quote_api.NOT_AVAILABLE)
                self.assertIn(answer['reason_code'],
                              ('DETAIL_NEEDED', 'MOTOR_DETAILS_NEEDED'))

    def test_the_engines_own_words_are_shown_only_when_asked(self):
        plain = self.ask(sum_insured=None)
        self.assertNotIn('detail', plain)
        detailed = quote_api.estimate(self.quote(sum_insured=None),
                                      show_detail=True, today=TODAY)
        self.assertIn('sum_insured', detailed['detail'])

    def test_every_hold_category_has_a_public_code(self):
        for category in models.ResolveHoldCategory.values:
            if category == 'PLATFORM':        # retired with motor's release
                continue
            self.assertIn(category, quote_api._CATEGORY_CODES)
        for code in quote_api._CATEGORY_CODES.values():
            self.assertIn(code, quote_api.REASONS)


# ---------------------------------------------------------------------------
# The key and the endpoint
# ---------------------------------------------------------------------------

class HttpCase(QuoteCase):
    def setUp(self):
        super().setUp()
        self.admin = models.User.objects.create_user(
            'grid.admin', password='x', role=models.Role.ADMIN)
        self.ops = models.User.objects.create_user(
            'grid.ops', password='x', role=models.Role.OPERATIONS)
        self.api_client, self.key = api_clients.create(
            'Beyond platform', self.admin)
        self.http = APIClient()

    def post(self, body, key=None, header='x', **extra):
        headers = {}
        key = self.key if key is None else key
        if key:
            if header == 'x':
                headers['HTTP_X_API_KEY'] = key
            else:
                headers['HTTP_AUTHORIZATION'] = 'Bearer %s' % key
        headers.update(extra)
        return self.http.post(URL, body, format='json', **headers)


class KeyTests(HttpCase):
    def test_a_valid_key_prices_a_quote(self):
        for header in ('x', 'bearer'):
            with self.subTest(header=header):
                resp = self.post(self.quote(), header=header)
                self.assertEqual(resp.status_code, 200, resp.content)
                self.assertEqual(resp.json()['commission']['before_gst'],
                                 '2033.90')

    def test_no_key_a_wrong_key_and_a_revoked_key_are_refused(self):
        self.assertIn(self.post(self.quote(), key='').status_code,
                      (401, 403))
        for bad in ('cq_' + 'a' * 43, self.key[:-1], self.key.upper(),
                    'not-a-key', self.key + 'x', 'cq_'):
            with self.subTest(bad=bad[:8]):
                resp = self.post(self.quote(), key=bad)
                self.assertEqual(resp.status_code, 401)
                self.assertNotIn('commission', resp.json())
        api_clients.revoke(self.api_client, self.admin)
        self.assertEqual(self.post(self.quote()).status_code, 401)

    def test_the_key_is_stored_only_as_a_hash(self):
        row = models.ApiClient.objects.get(pk=self.api_client.pk)
        self.assertTrue(self.key.startswith('cq_'))
        self.assertGreaterEqual(len(self.key), 40)
        for field in models.ApiClient._meta.fields:
            self.assertNotEqual(getattr(row, field.name), self.key)
        self.assertEqual(row.key_hash, api_clients.hash_key(self.key))
        self.assertEqual(row.key_prefix, self.key[:10])
        audit = models.AuditLog.objects.get(action='api_client_created')
        self.assertNotIn(self.key, json.dumps(audit.after_values))

    def test_two_keys_are_never_the_same(self):
        _c, other = api_clients.create('Second system', self.admin)
        self.assertNotEqual(other, self.key)

    def test_a_staff_login_is_not_a_key(self):
        self.http.force_login(self.admin)
        self.assertIn(self.post(self.quote(), key='').status_code,
                      (401, 403))

    def test_a_key_opens_no_staff_endpoint(self):
        for path in ('/api/payouts/', '/api/partners/', '/api/api-clients/',
                     '/api/quote/beyond-leads/', '/api/auth/me/'):
            with self.subTest(path=path):
                resp = self.http.get(path, HTTP_X_API_KEY=self.key)
                if path == '/api/auth/me/':
                    self.assertNotIn('grid.admin', resp.content.decode())
                else:
                    self.assertIn(resp.status_code, (401, 403))
        resp = self.http.post('/api/quote/preview/', self.quote(),
                              format='json', HTTP_X_API_KEY=self.key)
        self.assertIn(resp.status_code, (401, 403))

    def test_only_post_is_allowed(self):
        for method in ('get', 'put', 'patch', 'delete'):
            resp = getattr(self.http, method)(URL, HTTP_X_API_KEY=self.key)
            self.assertEqual(resp.status_code, 405, method)

    def test_the_rate_limit_is_the_keys_own(self):
        self.api_client.rate_limit_per_min = 3
        self.api_client.save(update_fields=['rate_limit_per_min'])
        codes = [self.post(self.quote()).status_code for _ in range(5)]
        self.assertEqual(codes, [200, 200, 200, 429, 429])
        _c, other = api_clients.create('Second system', self.admin)
        self.assertEqual(self.post(self.quote(), key=other).status_code,
                         200)

    def test_calls_are_counted_and_nothing_else_is_kept(self):
        self.post(self.quote())
        self.post(self.quote(insurer='Nobody'))
        self.post(self.quote(net_premium='x'))
        self.post({'quotes': [self.quote(), self.quote(product='POCKET'),
                              {'ref': 'bad'}]})
        day = models.ApiUsageDay.objects.get(client=self.api_client)
        self.assertEqual((day.calls, day.quotes_ok,
                          day.quotes_not_available, day.quotes_invalid),
                         (4, 2, 2, 2))
        self.assertEqual(models.Policy.objects.count(), 0)
        self.assertEqual(
            [f.name for f in models.ApiUsageDay._meta.fields],
            ['id', 'client', 'day', 'calls', 'quotes_ok',
             'quotes_not_available', 'quotes_invalid'])


class EndpointTests(HttpCase):
    def test_an_unreadable_single_quote_is_a_400_naming_the_fields(self):
        resp = self.post(self.quote(net_premium='abc', product=None))
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(resp.json()['status'], quote_api.INVALID)
        self.assertEqual(sorted(resp.json()['errors']),
                         ['net_premium', 'product'])

    def test_not_available_is_a_200(self):
        resp = self.post(self.quote(insurer='Nobody'))
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()['reason_code'], 'INSURER_UNKNOWN')

    def test_a_body_that_is_not_json_is_refused(self):
        resp = self.http.post(URL, 'not json',
                              content_type='application/json',
                              HTTP_X_API_KEY=self.key)
        self.assertEqual(resp.status_code, 400)
        resp = self.http.post(URL, 'a=1', content_type='text/plain',
                              HTTP_X_API_KEY=self.key)
        self.assertEqual(resp.status_code, 415)
        resp = self.http.post(URL, '[1, 2]',
                              content_type='application/json',
                              HTTP_X_API_KEY=self.key)
        self.assertEqual(resp.status_code, 400)

    def test_a_batch_answers_each_quote_in_order(self):
        resp = self.post({'quotes': [
            self.quote(ref='a'), self.quote(ref='b', insurer='Nobody'),
            self.quote(ref='c', net_premium=None),
            self.quote(ref='d', business_type='RENEWAL')]})
        self.assertEqual(resp.status_code, 200)
        body = resp.json()
        self.assertEqual(body['count'], 4)
        self.assertEqual([(r['ref'], r['status']) for r in body['results']],
                         [('a', 'OK'), ('b', 'NOT_AVAILABLE'),
                          ('c', 'INVALID'), ('d', 'OK')])
        self.assertEqual(body['results'][3]['rate_pct'], '10.00')

    def test_a_batch_has_a_size_limit_and_a_shape(self):
        too_many = [self.quote()] * (quote_api.MAX_BATCH + 1)
        self.assertEqual(self.post({'quotes': too_many}).status_code, 400)
        self.assertEqual(self.post({'quotes': []}).status_code, 400)
        self.assertEqual(self.post({'quotes': 'x'}).status_code, 400)
        full = [self.quote()] * quote_api.MAX_BATCH
        resp = self.post({'quotes': full})
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()['count'], quote_api.MAX_BATCH)

    def test_the_reason_detail_follows_the_keys_own_setting(self):
        resp = self.post(self.quote(sum_insured=None))
        self.assertNotIn('detail', resp.json())
        self.api_client.include_detail = True
        self.api_client.save(update_fields=['include_detail'])
        resp = self.post(self.quote(sum_insured=None))
        self.assertIn('detail', resp.json())

    def test_the_reference_lists_what_may_be_sent(self):
        resp = self.http.get('/api/quote/reference/',
                             HTTP_X_API_KEY=self.key)
        self.assertEqual(resp.status_code, 200)
        body = resp.json()
        self.assertEqual([f['name'] for f in body['fields']],
                         list(quote_api.FIELD_NAMES))
        self.assertEqual(body['products'],
                         sorted(models.ProductLine.values))
        self.assertIn(ACME, body['insurers'])
        self.assertIn('INSURER_UNKNOWN', body['reason_codes'])
        self.assertIn(self.http.get('/api/quote/reference/').status_code,
                      (401, 403))
        self.http.force_login(self.ops)
        self.assertEqual(
            self.http.get('/api/quote/reference/').status_code, 200)

    def test_staff_preview_shows_the_provenance(self):
        self.http.force_login(self.ops)
        resp = self.http.post('/api/quote/preview/', self.quote(),
                              format='json')
        self.assertEqual(resp.status_code, 200)
        body = resp.json()
        self.assertEqual(body['commission']['before_gst'], '2033.90')
        self.assertEqual(body['detail']['rate_cell']['key']['rate_row'],
                         'ROW_ACME')
        self.assertFalse(models.ApiUsageDay.objects.exists())

    def test_a_signed_out_browser_cannot_preview(self):
        resp = self.http.post('/api/quote/preview/', self.quote(),
                              format='json')
        self.assertIn(resp.status_code, (401, 403))


class KeyAdminTests(HttpCase):
    def test_only_admin_sees_makes_or_revokes_a_key(self):
        self.http.force_login(self.ops)
        self.assertEqual(self.http.get('/api/api-clients/').status_code,
                         403)
        self.assertEqual(self.http.post(
            '/api/api-clients/', {'name': 'X'}, format='json').status_code,
            403)
        self.assertEqual(self.http.post(
            '/api/api-clients/%d/revoke/' % self.api_client.pk).status_code,
            403)
        self.assertTrue(models.ApiClient.objects.get(
            pk=self.api_client.pk).is_active)

    def test_admin_makes_a_key_and_sees_it_once(self):
        self.http.force_login(self.admin)
        resp = self.http.post('/api/api-clients/', {
            'name': '  Beyond   staging ', 'rate_limit_per_min': 30},
            format='json')
        self.assertEqual(resp.status_code, 201, resp.content)
        created = resp.json()['created']
        self.assertEqual(created['name'], 'Beyond staging')
        self.assertEqual(self.post(self.quote(),
                                   key=created['key']).status_code, 200)
        listing = self.http.get('/api/api-clients/').json()
        self.assertNotIn(created['key'], json.dumps(listing))
        self.assertNotIn('key_hash', json.dumps(listing))
        row = [c for c in listing['clients']
               if c['name'] == 'Beyond staging'][0]
        self.assertEqual(row['rate_limit_per_min'], 30)
        self.assertEqual(row['today']['calls'], 1)
        self.assertEqual(row['created_by'], 'grid.admin')

    def test_a_bad_name_or_limit_is_refused(self):
        self.http.force_login(self.admin)
        for body in ({'name': ''}, {'name': 'x' * 101},
                     {'name': 'beyond PLATFORM'},
                     {'name': 'N', 'rate_limit_per_min': 0},
                     {'name': 'N', 'rate_limit_per_min': '60'},
                     {'name': 'N', 'rate_limit_per_min': True},
                     {'name': 'N', 'include_detail': 'yes'}, {}):
            with self.subTest(body=body):
                resp = self.http.post('/api/api-clients/', body,
                                      format='json')
                self.assertEqual(resp.status_code, 400, resp.content)
        self.assertEqual(models.ApiClient.objects.count(), 1)

    def test_revoking_is_audited_once_and_final(self):
        self.http.force_login(self.admin)
        url = '/api/api-clients/%d/revoke/' % self.api_client.pk
        self.assertEqual(self.http.post(url).status_code, 200)
        self.assertEqual(self.http.post(url).status_code, 200)
        self.assertEqual(models.AuditLog.objects.filter(
            action='api_client_revoked').count(), 1)
        row = models.ApiClient.objects.get(pk=self.api_client.pk)
        self.assertFalse(row.is_active)
        self.assertEqual(row.revoked_by, self.admin)
        self.assertEqual(self.post(self.quote()).status_code, 401)
        self.assertEqual(self.http.post(
            '/api/api-clients/999999/revoke/').status_code, 404)


# ---------------------------------------------------------------------------
# The Beyond lead check
# ---------------------------------------------------------------------------

def lead(**over):
    row = {
        'id': 'opaque', 'unique_code': 'HE00003-CUS2917-XLNC-NB',
        'saas_code': 61, 'saas_short_code': 'XLNC',
        'customer_name': 'Private Person', 'customer_contact': '9876543210',
        'email': 'person@example.com', 'gender': 'Male',
        'dob': '1980-06-16', 'pan_number': 'ABCDE1234F',
        'product_category': 'health', 'plan_name': 'Acme Gold',
        'net_premium': '10000.00', 'total_premium': '11800.00',
        'sum_insured': '1000000', 'lead_status': 'Quote Viewed',
        'insurer': {'id': 1, 'name': ACME, 'short_name': 'Acme'},
        'product_type': {'id': 1, 'name': 'Health Insurance',
                         'product_code': 'HE'},
        'vechile_number': None, 'inception_date': None,
        'created_at': '2026-06-15 23:48:13',
    }
    row.update(over)
    return row


PRIVATE = ('Private Person', '9876543210', 'person@example.com',
           'ABCDE1234F', '1980-06-16')


class BeyondLeadTests(HttpCase):
    def test_a_lead_becomes_the_request_their_server_would_send(self):
        quote, why = beyond_leads.to_quote(lead())
        self.assertEqual(why, '')
        self.assertEqual(quote, {
            'ref': 'HE00003-CUS2917-XLNC-NB', 'partner_code': 'XLNC',
            'product': 'HEALTH', 'insurer': ACME, 'business_type': 'FRESH',
            'net_premium': '10000.00', 'policy_date': '2026-06-15',
            'plan_name': 'Acme Gold', 'sum_insured': '1000000',
            'insured_age': 45})
        self.assertEqual(quote_api.estimate(quote, today=TODAY)['status'],
                         quote_api.OK)

    def test_the_age_is_the_age_on_the_day_not_a_year_count(self):
        self.assertEqual(beyond_leads._age('1980-06-15', CYCLE), 46)
        self.assertEqual(beyond_leads._age('1980-06-16', CYCLE), 45)
        self.assertIsNone(beyond_leads._age('not a date', CYCLE))
        self.assertIsNone(beyond_leads._age('2030-01-01', CYCLE))

    def test_a_motor_lead_maps_its_vehicle_and_policy_type(self):
        quote, _why = beyond_leads.to_quote(lead(
            unique_code='CR00005-CUS1-XLNC-NB', product_category='motor',
            plan_name='tp_only', sum_insured=None, dob=None,
            insurer={'name': TATA, 'short_name': 'Tata AIG'},
            product_type={'name': 'Four Wheeler', 'product_code': 'CR'}))
        self.assertEqual(quote['vehicle_type'], 'Four Wheeler')
        self.assertEqual(quote['policy_type'], 'tp_only')
        self.assertNotIn('plan_name', quote)

    def test_the_business_type_is_read_only_where_the_code_shows_it(self):
        self.assertEqual(beyond_leads.business_type('HE1-SIBL0001-RN'),
                         'RENEWAL')
        self.assertEqual(beyond_leads.business_type('HE1-CUS1-XLNC-NB'),
                         'FRESH')
        self.assertEqual(beyond_leads.business_type('HE1-CUS1-XLNC-NBM'),
                         'NBM')
        quote, _why = beyond_leads.to_quote(
            lead(unique_code='HE1-CUS1-XLNC-NBM'))
        self.assertEqual(quote_api.estimate(quote, today=TODAY)
                         ['reason_code'], 'BUSINESS_TYPE_UNKNOWN')

    def test_a_lead_with_no_plan_picked_is_not_priced(self):
        for over in ({'insurer': None}, {'net_premium': None},
                     {'insurer': {'name': ''}}):
            with self.subTest(over=over):
                quote, why = beyond_leads.to_quote(lead(**over))
                self.assertIsNone(quote)
                self.assertIn('not picked a plan', why)

    def test_no_customer_detail_leaves_the_module(self):
        row = lead()
        quote, _why = beyond_leads.to_quote(row)
        dumped = json.dumps([quote, beyond_leads.summary(row)])
        for secret in PRIVATE:
            self.assertNotIn(secret, dumped)

    def test_a_broken_lead_never_raises(self):
        for row in ({}, {'insurer': 'text', 'net_premium': 5},
                    {'insurer': {'name': ACME}, 'net_premium': '1',
                     'product_type': [], 'created_at': 5,
                     'unique_code': None}):
            with self.subTest(row=row):
                beyond_leads.summary(row)
                quote, _why = beyond_leads.to_quote(row)
                if quote is not None:
                    quote_api.estimate(quote, today=TODAY)

    def _opener(self, payload, seen):
        def opener(request, timeout=None):
            seen.append((request.full_url, dict(request.header_items())))
            body = mock.MagicMock()
            body.read.return_value = payload
            ctx = mock.MagicMock()
            ctx.__enter__.return_value = body
            return ctx
        return opener

    def test_the_fetch_sends_the_token_as_a_bearer_and_reads_a_page(self):
        seen = []
        payload = json.dumps({'data': [lead(), 'junk'],
                              'pagination': {'last_page': 3}}).encode()
        with mock.patch.dict('os.environ', {'BEYOND_API_TOKEN': 'tok-1',
                                            'BEYOND_API_BASE':
                                                'https://example.test/api'}):
            rows, pagination = beyond_leads.fetch_leads(
                datetime.date(2026, 6, 1), datetime.date(2026, 6, 15), 2,
                opener=self._opener(payload, seen))
        self.assertEqual(len(rows), 1)
        self.assertEqual(pagination, {'last_page': 3})
        url, headers = seen[0]
        self.assertEqual(url, 'https://example.test/api/leads?'
                              'from=2026-06-01&upto=2026-06-15&page=2')
        self.assertEqual(headers['Authorization'], 'Bearer tok-1')

    def test_an_answer_that_is_not_a_lead_list_is_an_error(self):
        with mock.patch.dict('os.environ', {'BEYOND_API_TOKEN': 'tok-1'}):
            for payload in (b'<html>', b'[]', b'{"data": "x"}'):
                with self.subTest(payload=payload):
                    with self.assertRaises(beyond_leads.BeyondError):
                        beyond_leads.fetch_leads(
                            CYCLE, CYCLE, 1,
                            opener=self._opener(payload, []))

    def test_the_view_says_so_when_no_token_is_set(self):
        self.http.force_login(self.ops)
        with mock.patch.object(beyond_leads, 'token', return_value=''):
            resp = self.http.get('/api/quote/beyond-leads/')
        self.assertEqual(resp.status_code, 200)
        self.assertIs(resp.json()['configured'], False)

    def test_the_view_prices_a_page_and_shows_no_customer_detail(self):
        self.http.force_login(self.ops)
        rows = [lead(), lead(unique_code='HE2-CUS2-XLNC-NB', insurer=None),
                lead(unique_code='HE3-CUS3-MIGHTY-NB',
                     saas_short_code='MIGHTY')]
        with mock.patch.object(beyond_leads, 'token',
                               return_value='tok-secret'), \
                mock.patch.object(beyond_leads, 'fetch_leads',
                                  return_value=(rows, {'last_page': 9,
                                                       'total': 130})):
            resp = self.http.get('/api/quote/beyond-leads/'
                                 '?from=2026-06-01&upto=2026-06-15')
        self.assertEqual(resp.status_code, 200, resp.content)
        body = resp.json()
        self.assertEqual(body['counts'], {'priced': 1, 'not_available': 1,
                                          'not_ready': 1})
        self.assertEqual(body['last_page'], 9)
        self.assertEqual(body['rows'][0]['estimate']['rate_pct'], '24.00')
        self.assertEqual(body['rows'][2]['estimate']['reason_code'],
                         'PARTNER_UNKNOWN')
        text = resp.content.decode()
        for secret in PRIVATE + ('tok-secret',):
            self.assertNotIn(secret, text)
        self.assertEqual(models.Policy.objects.count(), 0)

    def test_the_view_refuses_a_bad_range_and_reports_a_dead_api(self):
        self.http.force_login(self.ops)
        with mock.patch.object(beyond_leads, 'token', return_value='t'):
            for query in ('?from=x', '?from=2026-06-10&upto=2026-06-01',
                          '?from=2026-01-01&upto=2026-06-01'):
                self.assertEqual(self.http.get(
                    '/api/quote/beyond-leads/' + query).status_code, 400)
            with mock.patch.object(
                    beyond_leads, 'fetch_leads',
                    side_effect=beyond_leads.BeyondError('No answer.')):
                resp = self.http.get('/api/quote/beyond-leads/')
            self.assertEqual(resp.status_code, 502)
            self.assertEqual(resp.json()['detail'], 'No answer.')
