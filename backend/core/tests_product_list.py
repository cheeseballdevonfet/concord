"""PRODUCT-LIST-1: the insurer and product list for IT.

Names only, read from the latest live grid tables. Fixtures are SYNTHETIC.
"""
from datetime import date

from django.test import TestCase

from core import grid_parse_specs, models, motor_vehicle_rows, product_list

H, M, L, S, T = (models.ProductLine.HEALTH, models.ProductLine.MOTOR,
                 models.ProductLine.LIFE, models.ProductLine.SME,
                 models.ProductLine.TRAVEL)
JUL = date(2026, 7, 1)


def table(product, name, entries, month=JUL, archived=False, source='insurer'):
    tab = models.MembershipTable.objects.create(
        product=product, name=name, source_field=source, effective_month=month,
        is_archived=archived)
    for key, attrs in entries:
        models.MembershipEntry.objects.create(
            table=tab, source_key=key, match_attrs=attrs, member_value='X')
    return tab


class ListBase(TestCase):
    def setUp(self):
        self.care = models.Insurer.objects.create(
            canonical_name='Care Health Insurance Ltd')
        self.tata = models.Insurer.objects.create(
            canonical_name='Tata AIG General Insurance Company Limited')
        self.hdfc = models.Insurer.objects.create(
            canonical_name='HDFC ERGO General Insurance Company Limited')
        models.InsurerAlias.objects.create(insurer=self.care,
                                           raw_name='Care (Religare)')

    def _insurers(self):
        return {r[0]: r for r in product_list.insurer_rows()}

    def _products(self, line):
        return [r for r in product_list.product_rows() if r[0] == line]


class TheInsurers(ListBase):
    def test_each_insurer_shows_its_lines_and_spellings(self):
        table(H, 'health_rate_row', [('Care', {}), ('Tata AIG', {})])
        table(M, 'motor_insurer_category',
              [('Tata AIG General Insurance Company Limited', {})])
        rows = self._insurers()
        care = rows['Care Health Insurance Ltd']
        self.assertEqual(care[1], 'Care (Religare)')
        self.assertEqual(care[2:7], ['Yes', '', '', '', 'Yes'])
        self.assertEqual(care[7], '')                 # for IT to fill
        tata = rows['Tata AIG General Insurance Company Limited']
        self.assertEqual(tata[2:6], ['Yes', 'Yes', '', ''])
        self.assertEqual(rows['HDFC ERGO General Insurance Company Limited'][2:6],
                         ['', '', '', ''])

    def test_a_grid_name_with_no_match_is_listed_and_marked_no(self):
        table(M, 'motor_insurer_category', [('Reliance', {})])
        row = self._insurers()['Reliance']
        self.assertEqual(row[3], 'Yes')
        self.assertEqual(row[6], 'No')

    def test_our_own_book_spellings_are_not_put_to_it_as_questions(self):
        for name in ('Future Generali India Insurance Company Limited',
                     'Cholamandalam MS General Insurance Company Limited',
                     'Niva Bupa Health Insurance Company Limited'):
            models.Insurer.objects.create(canonical_name=name)
        table(H, 'health_rate_row', [('Chola', {}), ('Nivabupa', {})])
        table(M, 'motor_insurer_category', [('Future Genarali', {})])
        rows = self._insurers()
        self.assertEqual(
            rows['Cholamandalam MS General Insurance Company Limited'][2], 'Yes')
        self.assertEqual(rows['Niva Bupa Health Insurance Company Limited'][2], 'Yes')
        self.assertEqual(
            rows['Future Generali India Insurance Company Limited'][3], 'Yes')
        self.assertEqual([k for k, r in rows.items() if r[6] == 'No'], [])

    def test_two_spellings_of_one_missing_insurer_are_one_row(self):
        table(H, 'health_rate_row', [('United', {})])
        table(S, 'sme_insurer_category', [('United India', {}), ('SBI', {}),
                                          ('Sbi General', {})])
        rows = self._insurers()
        self.assertEqual(rows['United India'][2:5], ['Yes', '', 'Yes'])
        self.assertEqual(rows['SBI General'][6], 'No')
        self.assertNotIn('United', rows)
        self.assertNotIn('Sbi General', rows)

    def test_a_short_name_that_fits_two_insurers_is_not_guessed(self):
        models.Insurer.objects.create(canonical_name='HDFC Second Insurer')
        table(T, 'travel_insurer_allowlist', [('HDFC', {})])
        self.assertEqual(self._insurers()['HDFC'][6], 'No')

    def test_a_life_company_is_never_the_match_for_a_short_name(self):
        models.Insurer.objects.create(canonical_name='HDFC Life')
        table(M, 'motor_insurer_category', [('HDFC', {})])
        rows = self._insurers()
        self.assertEqual(rows['HDFC ERGO General Insurance Company Limited'][3], 'Yes')
        self.assertEqual(rows['HDFC Life'][3], '')
        self.assertNotIn('HDFC', rows)

    def test_an_alias_places_a_grid_name(self):
        table(S, 'sme_insurer_category', [('Care (Religare)', {})])
        self.assertEqual(self._insurers()['Care Health Insurance Ltd'][4], 'Yes')

    def test_an_inactive_insurer_is_left_out(self):
        models.Insurer.objects.create(canonical_name='Old Insurer', is_active=False)
        self.assertNotIn('Old Insurer', self._insurers())

    def test_only_the_latest_live_table_counts(self):
        table(T, 'travel_insurer_allowlist', [('Tata AIG', {})], month=date(2026, 5, 1))
        table(T, 'travel_insurer_allowlist', [('Care', {})])
        table(M, 'motor_insurer_category', [('Tata AIG', {})], archived=True)
        rows = self._insurers()
        self.assertEqual(rows['Care Health Insurance Ltd'][5], 'Yes')
        tata = rows['Tata AIG General Insurance Company Limited']
        self.assertEqual(tata[2:6], ['', '', '', ''])


class TheProducts(ListBase):
    def test_health_is_one_row_per_insurer_plus_its_plans_and_pa(self):
        name = 'HDFC ERGO General Insurance Company Limited'
        table(H, 'health_rate_row', [
            ('Care', {}), ('Care Health Insurance Ltd', {}),
            (name, {}), (name, {'plan_name': 'Optima Secure'}),
            (name, {'health_pa_segment': True}),
            (name, {'business_type': 'RENEWAL', 'deductible_plan': False})])
        rows = [(r[1], r[2], r[3]) for r in self._products('Health')]
        self.assertEqual(rows, [
            ('Care Health Insurance Ltd', 'All plans', product_list.DECIDES_HEALTH),
            (name, 'All plans', product_list.DECIDES_HEALTH),
            (name, 'Optima Secure', product_list.DECIDES_HEALTH_PLAN),
            (name, 'Personal accident', product_list.DECIDES_PA)])

    def test_life_lists_the_plan_names_with_their_insurer(self):
        table(L, 'life_plan_alias', [('HDFC Life Term Plan', {}),
                                     ('Unknown Life Plan', {})], source='plan_name')
        rows = {r[2]: r[1] for r in self._products('Life')}
        self.assertEqual(rows, {'HDFC Life Term Plan': 'HDFC Life',
                                'Unknown Life Plan': ''})

    def test_motor_and_sme_come_from_the_declared_lists(self):
        motor = [r[2] for r in self._products('Motor')]
        self.assertEqual(len(motor), len(motor_vehicle_rows.RAW_VEHICLE_TYPES)
                         + len(motor_vehicle_rows.RAW_POLICY_TYPES))
        self.assertIn('Vehicle type: PVT - 4W', motor)
        sme = [r[2] for r in self._products('SME')]
        self.assertEqual(len(sme), len(grid_parse_specs._SME_ROWS) + 1)
        self.assertIn('Fire (Preferred/Referred)', sme)

    def test_travel_lists_each_insurer_once(self):
        table(T, 'travel_insurer_allowlist',
              [('Care', {}), ('Care Health Insurance Ltd', {})])
        self.assertEqual([r[1] for r in self._products('Travel')],
                         ['Care Health Insurance Ltd'])

    def test_every_id_column_is_left_for_it(self):
        table(T, 'travel_insurer_allowlist', [('Care', {})])
        self.assertEqual({r[4] for r in product_list.product_rows()}, {''})


class TheFile(ListBase):
    def test_the_workbook_has_three_sheets_and_says_what_is_needed(self):
        table(T, 'travel_insurer_allowlist', [('Care', {})])
        book = product_list.build_workbook(today=date(2026, 10, 31))
        self.assertEqual(book.sheetnames, ['Read me', 'Insurers', 'Products'])
        text = ' '.join(str(c.value) for c in book['Read me']['A'] if c.value)
        self.assertIn('fill the two ID columns', text)
        self.assertIn('Date: 2026-10-31', text)
        self.assertEqual(book['Insurers'].max_column, len(product_list.INSURER_HEADERS))
        self.assertEqual(book['Products']['A1'].value, 'Line')

    def test_it_reads_no_rate_policy_or_partner(self):
        source = open(product_list.__file__, encoding='ascii').read()
        code = source.split('"""', 2)[2]
        for table_name in ('models.RateGridCell', 'models.CommissionRecord',
                           'models.Policy', 'models.Partner', 'models.PayoutBatch',
                           'rate_used', 'net_payable'):
            self.assertNotIn(table_name, code)
