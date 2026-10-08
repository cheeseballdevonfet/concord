"""D-86 (2026-10-08) - finance's answers to the 15-point August message.

What her answers needed, each pinned here:
  * six name pairs (the travel list, the health PSU row for National, the
    HDFC My-Health Medisure plan, the HDFC Life term plan, Shriram's
    "Fire and burglary Insurance", Shriram's motor category);
  * the health PSU row's AGE-and-sum-assured band, derived from the AGE
    column the August file is the first to carry (core.health_age_band);
  * the passenger-vehicle rows, picked by the passenger count
    (core.motor_vehicle_rows);
  * the August file's upload layout, with its AGE column and its described
    Remark ('Passengers' / 4);
  * the Zuno statement layout - which was wrongly left undeclared the day
    before on a misreading of the file.

Fixtures are SYNTHETIC: invented numbers in the real shapes.
"""
import io
from datetime import date
from decimal import Decimal
from types import SimpleNamespace

import openpyxl
from django.test import SimpleTestCase, TestCase

from core import (grid_membership, grid_name_maps, health_age_band, ingestion,
                  models, motor_vehicle_rows, rate_resolver, recon,
                  recon_statement_maps, source_templates)
from core.tests_rate_resolver import (CYCLE, PRIOR, make_cell, make_dim,
                                      make_partner, make_policy, make_slab,
                                      make_table, make_version, seed_config)

H = models.ProductLine.HEALTH
L = models.ProductLine.LIFE
M = models.ProductLine.MOTOR
S = models.ProductLine.SME
T = models.ProductLine.TRAVEL
SHRIRAM = 'Shriram General Insurance Company Limited'
NATIONAL = 'National Insurance Company Limited'
HDFC = 'HDFC ERGO General Insurance Company Limited'
BAJAJ = 'Bajaj Allianz General Insurance Company Limited'


def declared_key(product, table, source_key, member_value, attrs=None):
    return ((str(product), table, source_key)
            + grid_membership.alias_signature(
                source_key, member_value, (), attrs or {}))


class TheSixDeclaredPairs(TestCase):
    def setUp(self):
        self.declared = grid_membership.declared_signatures(
            grid_name_maps.PAIRS)

    def test_bajaj_allianz_is_on_the_travel_list(self):
        self.assertIn(declared_key(T, 'travel_insurer_allowlist', BAJAJ,
                                   'ALLOWED'), self.declared)

    def test_national_is_on_the_health_psu_row(self):
        self.assertIn(declared_key(H, 'health_rate_row', NATIONAL,
                                   'ROW_SBI_NI_UNITED'), self.declared)

    def test_national_gets_its_personal_accident_pair_like_every_insurer(self):
        self.assertIn(declared_key(H, 'health_rate_row', NATIONAL, 'ROW_PA',
                                   {'health_pa_segment': True}),
                      self.declared)

    def test_my_health_medisure_takes_other_than_optima_secure(self):
        self.assertIn(declared_key(H, 'health_rate_row', HDFC,
                                   'ROW_HDFC_OTHER_THAN_OS',
                                   {'plan_name': 'My-Health Medisure'}),
                      self.declared)

    def test_hdfc_life_click_2_protect_supreme_is_the_term_row(self):
        self.assertIn(declared_key(L, 'life_plan_alias',
                                   'HDFC Life Click 2 Protect Supreme',
                                   'HDFC_LIFE_TERM'), self.declared)

    def test_shriram_fire_and_burglary_takes_the_fire_row(self):
        self.assertIn(
            declared_key(S, 'sme_sub_line_map', SHRIRAM,
                         'FIRE_PREFERRED_REFERRED',
                         {'type_of_policy': 'Fire and burglary Insurance'}),
            self.declared)

    def test_shriram_motor_is_category_a(self):
        self.assertIn(declared_key(M, 'motor_insurer_category', SHRIRAM,
                                   'CAT_A'), self.declared)

    def test_every_new_token_is_one_the_books_already_carry(self):
        """A pair may only point at a token the grid specs already define -
        nothing here invents a row."""
        from core import grid_parse_specs
        text = open(grid_parse_specs.__file__, encoding='ascii').read()
        for pair in grid_name_maps.PAIRS:
            if pair.provenance.startswith('D-86'):
                self.assertIn("'%s'" % pair.member_value, text,
                              pair.member_value)


def health_policy(sum_insured, age=None):
    attrs = {} if age is None else {'age': age}
    return SimpleNamespace(sum_insured=sum_insured, product_attributes=attrs)


class TheAgeAndSumAssuredBand(SimpleTestCase):
    """The three headings of the PSU row, read exactly."""

    def band(self, sum_insured, age=None):
        return health_age_band.derive(health_policy(sum_insured, age))

    def test_below_ten_lakh_needs_no_age(self):
        self.assertEqual(self.band(Decimal('500000')),
                         (True, 'AGE_GT60_OR_SA_LT_10L', ''))
        self.assertEqual(self.band(Decimal('999999.99'), '30')[1],
                         'AGE_GT60_OR_SA_LT_10L')

    def test_ten_lakh_and_above_is_picked_by_the_age(self):
        ten = Decimal('1000000')
        for age, want in (('44', 'AGE_LT45_SA_GTE_10L'),
                          ('18', 'AGE_LT45_SA_GTE_10L'),
                          ('45', 'AGE_45_59_SA_GTE_10L'),
                          ('59', 'AGE_45_59_SA_GTE_10L'),
                          ('61', 'AGE_GT60_OR_SA_LT_10L'),
                          ('75', 'AGE_GT60_OR_SA_LT_10L'),
                          (38, 'AGE_LT45_SA_GTE_10L')):
            self.assertEqual(self.band(ten, age), (True, want, ''), age)

    def test_exactly_sixty_is_in_no_band_and_holds(self):
        present, band, why = self.band(Decimal('1500000'), '60')
        self.assertFalse(present)
        self.assertIsNone(band)
        self.assertIn('NO band', why)

    def test_finances_own_spelling_of_the_lowest_band_is_read(self):
        """Her August cells read '<= 45' - the band, not a number."""
        self.assertEqual(self.band(Decimal('1000000'), '<= 45'),
                         (True, 'AGE_LT45_SA_GTE_10L', ''))
        self.assertEqual(self.band(Decimal('1000000'), '<=45')[1],
                         'AGE_LT45_SA_GTE_10L')

    def test_a_blank_or_unknown_age_holds_and_says_why(self):
        present, band, why = self.band(Decimal('1000000'))
        self.assertFalse(present)
        self.assertIn('AGE column is blank', why)
        for cell in ('young', '45-59', '> 60', '37.5', '0', '-3'):
            present, band, why = self.band(Decimal('1000000'), cell)
            self.assertFalse(present, cell)
            self.assertIsNone(band)
            self.assertTrue(why)

    def test_no_sum_assured_holds(self):
        present, band, why = self.band(None, '40')
        self.assertFalse(present)
        self.assertIn('sum assured is absent', why)


class ANationalRenewalPricesOnThePsuRow(TestCase):
    """End to end through the resolver: the row by membership, the band by
    core.health_age_band, the rate from the cell."""

    def setUp(self):
        seed_config(month=PRIOR)
        self.slab = make_slab()
        self.partner = make_partner(slab=self.slab)
        version = make_version(product=H, slab=self.slab)
        make_dim(product=H, name='business_type', source_ref='business_type',
                 weight=1, required=True)
        make_dim(product=H, name='rate_row',
                 kind=models.DimensionMatchKind.MEMBERSHIP,
                 source_ref='health_rate_row', weight=4)
        make_dim(product=H, name='age_sa_band',
                 kind=models.DimensionMatchKind.BAND, source_ref='', weight=2)
        make_table(product=H, name='health_rate_row', entries=[
            (NATIONAL, 'ROW_SBI_NI_UNITED')])
        for band, rate in (('AGE_LT45_SA_GTE_10L', '6'),
                           ('AGE_45_59_SA_GTE_10L', '5'),
                           ('AGE_GT60_OR_SA_LT_10L', '2.5')):
            make_cell(version, {'rate_row': 'ROW_SBI_NI_UNITED',
                                'business_type': 'RENEWAL',
                                'age_sa_band': band}, rate)

    def policy(self, sum_insured, age=None):
        attrs = {} if age is None else {'age': age}
        return make_policy(self.partner, product=H, insurer=NATIONAL,
                           plan_type='Renewal', sum_insured=sum_insured,
                           attrs=attrs)

    def resolve(self, policy):
        return rate_resolver.resolve_rate(policy, as_of=CYCLE)

    def test_ten_lakh_under_45_takes_the_first_heading(self):
        result = self.resolve(self.policy('1000000', '<= 45'))
        self.assertFalse(result.is_hold, result.hold_reason)
        self.assertEqual(result.rate, Decimal('6'))

    def test_a_numeric_age_in_the_middle_band(self):
        result = self.resolve(self.policy('2500000', '52'))
        self.assertFalse(result.is_hold, result.hold_reason)
        self.assertEqual(result.rate, Decimal('5'))

    def test_below_ten_lakh_prices_without_an_age(self):
        result = self.resolve(self.policy('500000'))
        self.assertFalse(result.is_hold, result.hold_reason)
        self.assertEqual(result.rate, Decimal('2.5'))

    def test_ten_lakh_with_no_age_holds_naming_the_column(self):
        result = self.resolve(self.policy('1000000'))
        self.assertTrue(result.is_hold)
        self.assertIn('AGE column is blank', result.hold_reason)


class PassengerVehicleRows(TestCase):
    def setUp(self):
        self.partner = make_partner()

    def policy(self, vehicle_type, passengers=None, top='Comprehensive'):
        attrs = {'type_of_policy': top}
        if passengers is not None:
            attrs['total_passengers'] = passengers
        p = make_policy(self.partner, product=M, insurer=SHRIRAM, attrs=attrs)
        p.vehicle_type = vehicle_type
        p.save(update_fields=['vehicle_type'])
        return p

    def test_both_august_spellings_are_passenger_vehicles(self):
        for spelling in ('CV - PCV', 'PCV', 'cv - pcv'):
            vt, pt, why = motor_vehicle_rows.derive_matrix_cell(
                self.policy(spelling, '4'))
            self.assertEqual(vt, 'MISD_PCV', why)

    def test_four_and_five_take_the_four_to_six_row(self):
        for count in ('4', '5', 4, '4.0'):
            self.assertEqual(
                motor_vehicle_rows.derive_vehicle_row(
                    self.policy('CV - PCV', count)),
                (True, 'CV_PCV_4_6_PAX', ''), count)
        self.assertEqual(
            motor_vehicle_rows.derive_vehicle_row(
                self.policy('PCV', '4', top='TP')),
            (True, 'CV_PCV_4_6_PAX', ''))

    def test_seven_and_more_take_the_six_and_above_row(self):
        for count in ('7', '12', '52'):
            self.assertEqual(
                motor_vehicle_rows.derive_vehicle_row(
                    self.policy('CV - PCV', count)),
                (True, 'CV_PCV_6PLUS_PAX', ''), count)

    def test_exactly_six_is_offered_as_both_rows_never_picked(self):
        policy = self.policy('CV - PCV', '6')
        present, token, why = motor_vehicle_rows.derive_vehicle_row(policy)
        self.assertFalse(present)
        self.assertIsNone(token)
        self.assertIn('exactly 6', why)
        rows, why_set = motor_vehicle_rows.vehicle_row_candidates(policy)
        self.assertEqual(rows, ('CV_PCV_4_6_PAX', 'CV_PCV_6PLUS_PAX'))

    def test_no_count_a_word_or_a_fraction_holds_naming_the_column(self):
        for count, fragment in ((None, 'Total Passengers figure is missing'),
                                ('', 'Total Passengers figure is missing'),
                                ('four', 'is not a number'),
                                ('4.5', 'not a whole number')):
            present, token, why = motor_vehicle_rows.derive_vehicle_row(
                self.policy('PCV', count))
            self.assertFalse(present, count)
            self.assertIn(fragment, why)
            self.assertEqual(
                motor_vehicle_rows.vehicle_row_candidates(
                    self.policy('PCV', count)), ((), ''))

    def test_under_four_fits_no_passenger_row(self):
        present, token, why = motor_vehicle_rows.derive_vehicle_row(
            self.policy('CV - PCV', '3'))
        self.assertFalse(present)
        self.assertIn('fits no passenger row', why)

    def test_a_three_wheeler_spelling_is_not_declared(self):
        self.assertFalse([s for s in motor_vehicle_rows.RAW_VEHICLE_TYPES
                          if '3' in s])

    def test_a_shriram_passenger_vehicle_prices_as_category_a(self):
        """Through the resolver, on a synthetic book wired like production:
        the category by membership, the row by the passenger count."""
        seed_config()
        slab = make_slab()
        partner = make_partner(name='Synthetic taxi partner', slab=slab)
        version = make_version(product=M, slab=slab)
        make_dim(product=M, name='vehicle_row', source_ref='vehicle_row',
                 weight=2)
        make_dim(product=M, name='category',
                 kind=models.DimensionMatchKind.SCOPE,
                 source_ref='motor_insurer_category', weight=3,
                 group_weight=1)
        make_table(product=M, name='motor_insurer_category',
                   source_field='insurer', entries=((SHRIRAM, 'CAT_A'),))
        make_cell(version, {'category': 'CAT_A',
                            'vehicle_row': 'CV_PCV_4_6_PAX'}, '12')
        make_cell(version, {'category': 'CAT_A',
                            'vehicle_row': 'CV_PCV_6PLUS_PAX'}, '7')

        def resolve(passengers):
            policy = make_policy(partner, product=M, insurer=SHRIRAM,
                                 attrs={'type_of_policy': 'Comprehensive',
                                        'total_passengers': passengers})
            policy.vehicle_type = 'CV - PCV'
            policy.save(update_fields=['vehicle_type'])
            return rate_resolver.resolve_rate(policy, as_of=CYCLE)

        four = resolve('4')
        self.assertFalse(four.is_hold, four.hold_reason)
        self.assertEqual(four.rate, Decimal('12'))
        nine = resolve('9')
        self.assertFalse(nine.is_hold, nine.hold_reason)
        self.assertEqual(nine.rate, Decimal('7'))
        # exactly six: the two rows disagree (12 against 7), so it holds
        # and names both readings - it is never picked.
        six = resolve('6')
        self.assertTrue(six.is_hold)
        self.assertIn('CV_PCV_4_6_PAX', six.hold_reason)
        self.assertIn('CV_PCV_6PLUS_PAX', six.hold_reason)


AUG_HEADERS = ['Segment', 'Partner Name Cleaned', 'Policy Issue Date',
               'Policy No.', 'Type Of Policy', 'Plan Type', 'Company Name',
               'Vehicle Type', 'Sum Assured', 'Net Premium Paid',
               'Discription', 'Remark', 'AGE',
               'Discription', 'Remark', 'AGE']


def august_book(rows):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = 'For use'
    ws.append(AUG_HEADERS)
    for r in rows:
        ws.append(r)
    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return buf


class TheAugustUploadLayout(TestCase):
    def test_it_is_tracked_and_reads_the_for_use_sheet(self):
        spec = source_templates.spec_for(
            'Client closure export (August 2026 file)')
        self.assertIsNotNone(spec)
        self.assertEqual(spec['sheet_name'], 'For use')
        self.assertEqual(spec['header_row_index'], 0)
        self.assertEqual(spec['date_format'], 'DAY_FIRST')

    def test_it_is_the_25_aug_map_plus_the_two_new_columns(self):
        aug = source_templates.AUG26_HEADERS
        base = source_templates.AUG25_HEADERS
        self.assertEqual({k: aug[k] for k in base}, base)
        self.assertEqual({k: aug[k] for k in set(aug) - set(base)},
                         {'age': 'AGE', 'remark_description': 'Discription'})
        self.assertNotIn('customer_name', aug)
        for key in aug:
            self.assertIn(key, ingestion.CANONICAL_FIELDS)

    def _stage(self, rows):
        models.Insurer.objects.create(canonical_name=SHRIRAM)
        models.Insurer.objects.create(canonical_name=NATIONAL)
        models.Partner.objects.create(
            name='Synthetic Referrals', partner_type=models.PartnerType.TYPE_1,
            gst_registered=True, tds_basis=models.TdsBasis.ORGANISATION)
        spec = source_templates.AUG26_TEMPLATE
        template = models.SourceTemplate.objects.create(
            name=spec['name'], source=models.PolicySource.UPLOAD,
            sheet_name=spec['sheet_name'],
            header_row_index=spec['header_row_index'],
            column_map=dict(spec['column_map']),
            date_format=spec['date_format'])
        batch = models.IngestionBatch.objects.create(
            cycle_month=date(2026, 8, 1), source=models.PolicySource.UPLOAD,
            source_template=template)
        ingestion.ingest_workbook(batch, august_book(rows))
        return {r.policy_no: r for r in batch.rows.all()}

    def test_the_age_and_the_described_passenger_count_are_staged(self):
        blank = ['', '', '']
        staged = self._stage([
            ['Motor', 'Synthetic Referrals', '05-08-2026', 'SYN/PCV/1',
             'Comprehensive', 'Fresh', SHRIRAM, 'CV - PCV', 570000, 18547]
            + blank + ['Passengers', 4, ''],
            ['Health', 'Synthetic Referrals', '06-08-2026', 'SYN-NAT-1',
             'Individual', 'Renewal', NATIONAL, '', 1000000, 17109]
            + blank + ['', '', '<= 45'],
            ['Motor', 'Synthetic Referrals', '07-08-2026', 'SYN/GCV/1',
             'TP', 'Fresh', SHRIRAM, 'CV - GCV', '', 4907]
            + blank + ['Colour', 'white', ''],
        ])
        pcv = staged['SYN/PCV/1']
        self.assertEqual(pcv.status, models.IngestionRowStatus.VALID,
                         pcv.reason)
        self.assertEqual(pcv.product_attributes['total_passengers'], '4')
        self.assertEqual(pcv.product_attributes['remark_description'],
                         'Passengers')
        nat = staged['SYN-NAT-1']
        self.assertEqual(nat.product_attributes['age'], '<= 45')
        self.assertNotIn('total_passengers', nat.product_attributes)
        # any other description leaves the remark a remark
        other = staged['SYN/GCV/1']
        self.assertNotIn('total_passengers', other.product_attributes)
        self.assertEqual(other.remark, 'white')

    def test_a_template_that_does_not_map_them_stages_nothing_new(self):
        """No earlier layout maps the two fields, so no earlier book's rows
        gain an attribute (and with it a new content signature)."""
        for name in ('Client closure export (25-Aug 2026 July book)',
                     'Client closure export (July 2026 headers)'):
            spec = source_templates.spec_for(name)
            self.assertNotIn('age', spec['column_map'])
            self.assertNotIn('remark_description', spec['column_map'])


def zuno_sheet():
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = 'Sheet1'
    ws.append(['Intermediary Code', 'State Name', 'Commission', 'Total'])
    ws.append(['X1', 'West Bengal', 999, 999])
    ws.append([])
    ws.append(['Posting Date', 'Policy_Number', 'Premium_Before_GST',
               'Total', 'IRDA', 'Reward'])
    ws.append(['2026-08-05', '00000000610308452', 979.15, 171.35, 171.35, 0])
    ws.append(['2026-08-06', '00000000610308458', 5214.47, 1825.06, 1564.34,
               260.72])
    ws.append(['', '', '', '', 1735.69, ''])
    ws.append([])
    ws.append(['2026-08-09', '00000001000373808', 9047.04, 1457.75, 1457.75,
               0])
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


class TheZunoStatementLayout(TestCase):
    def test_it_is_declared_with_its_headings_on_the_fourth_row(self):
        decl = recon_statement_maps.STATEMENT_LAYOUTS['ZUNO']
        self.assertEqual(decl['insurer'], 'Zuno General Insurance Ltd')
        self.assertEqual(decl['sheet_name'], 'Sheet1')
        self.assertEqual(decl['header_row_index'], 3)
        self.assertEqual(decl['column_map'], {
            'policy_no': 'Policy_Number', 'premium': 'Premium_Before_GST',
            'incoming_commission': 'IRDA'})

    def test_it_reads_the_base_commission_not_the_total(self):
        """Base or total is finance's per-insurer call (D-80); Zuno is not
        on her list, and the base can only add a hold."""
        models.Insurer.objects.create(
            canonical_name='Zuno General Insurance Ltd')
        mapping, _insurer = recon_statement_maps.build_mapping('ZUNO')
        rows = recon.parse_mis_workbook(io.BytesIO(zuno_sheet()),
                                        mapping=mapping)
        cells = [cell for _n, cell in rows]
        by_policy = {str(c.get('policy_no')): c for c in cells
                     if c.get('policy_no')}
        self.assertEqual(sorted(by_policy), ['00000000610308452',
                                             '00000000610308458',
                                             '00000001000373808'])
        second = by_policy['00000000610308458']
        self.assertEqual(Decimal(str(second['incoming_commission'])),
                         Decimal('1564.34'))
        self.assertEqual(Decimal(str(second['premium'])), Decimal('5214.47'))

    def test_padded_and_bare_policy_numbers_meet(self):
        models.Insurer.objects.create(
            canonical_name='Zuno General Insurance Ltd')
        mapping, _insurer = recon_statement_maps.build_mapping('ZUNO')
        rule = recon.policy_no_match_rule_of(mapping)
        zuno = 'Zuno General Insurance Ltd'
        self.assertEqual(
            recon.policy_key_under(rule, recon.BOOK, zuno, '610308452'),
            recon.policy_key_under(rule, recon.STATEMENT, zuno,
                                   '00000000610308452'))
        self.assertEqual(
            recon.policy_key_under(rule, recon.BOOK, zuno,
                                   '00000001000373808'),
            recon.policy_key_under(rule, recon.STATEMENT, zuno,
                                   '00000001000373808'))
        self.assertNotEqual(
            recon.policy_key_under(rule, recon.BOOK, zuno, '610308452'),
            recon.policy_key_under(rule, recon.STATEMENT, zuno,
                                   '00000000610308453'))
