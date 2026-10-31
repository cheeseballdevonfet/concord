"""STMT-SEP-1 (2026-10-31) - statement layouts for Chola, HDFC Life and
Universal Sompo, from the files that came on 31 October.

Each column was measured on the real file against hosted's book (the notes in
recon_statement_maps carry what was found). These tests pin the declarations
and prove each reads a sheet of that shape through the real parser and, where
the shape is the point, through a real reconcile.

Fixtures are SYNTHETIC (invented numbers in the real files' shapes).
"""
from datetime import date
from decimal import Decimal

from django.test import SimpleTestCase, TestCase

from core import models, recon, recon_statement_maps
from core.tests_recon import make_calc_record, make_partner, make_policy
from core.tests_recon_aug_layouts import money, workbook

LAYOUTS = recon_statement_maps.STATEMENT_LAYOUTS
JUL = date(2026, 7, 1)


class TheDeclarations(SimpleTestCase):
    def test_chola_reads_the_base_commission(self):
        decl = LAYOUTS['CHOLA']
        self.assertEqual(decl['insurer'],
                         'Cholamandalam MS General Insurance Company Limited')
        self.assertEqual(decl['column_map'], {
            'policy_no': 'POLICY_NO', 'premium': 'NET_PREMIUM',
            'incoming_commission': 'IRDA'})

    def test_hdfc_life_reads_the_data_sheet_and_sums_nothing_yet(self):
        decl = LAYOUTS['HDFC_LIFE']
        self.assertEqual(decl['insurer'], 'HDFC Life')
        self.assertEqual(decl['sheet_name'], 'Master data')
        self.assertNotIn('posting_ref_column', decl)

    def test_universal_sompo_keys_on_the_number_the_book_carries(self):
        decl = LAYOUTS['UNIVERSAL_SOMPO']
        self.assertEqual(decl['column_map']['policy_no'], 'ilpos_Policy_Number')
        self.assertEqual(decl['column_map']['premium'], 'net_Premium')

    def test_max_life_is_not_declared_until_it_has_an_insurer_and_policies(self):
        self.assertNotIn('MAX_LIFE', LAYOUTS)


class EachReadsASheetOfItsShape(TestCase):
    def read(self, layout, raw):
        models.Insurer.objects.get_or_create(
            canonical_name=LAYOUTS[layout]['insurer'])
        mapping, insurer = recon_statement_maps.build_mapping(layout)
        self.assertIsNotNone(insurer)
        return [cell for _n, cell in
                recon.parse_mis_workbook(_bytes(raw), mapping=mapping)]

    def test_chola_takes_the_premium_and_base_and_its_total_line_has_no_key(self):
        raw = workbook(
            'Sheet1', [],
            ['POLICY_NO', 'NET_PREMIUM', 'NET PREMIUM', 'IRDA %', 'IRDA',
             'Slab B AMT'],
            [['CH-1', 5019, 5019, 12.5, 627.38, 376.42],
             [None, None, None, None, 627.38, 376.42]])
        rows = [r for r in self.read('CHOLA', raw) if r.get('policy_no')]
        self.assertEqual([r['policy_no'] for r in rows], ['CH-1'])
        self.assertEqual(money(rows[0]['premium']), Decimal('5019.00'))
        self.assertEqual(money(rows[0]['incoming_commission']), Decimal('627.38'))

    def test_universal_sompo_copes_with_repeated_headings(self):
        raw = workbook(
            'Sheet1', [],
            ['policyNo', 'customer_Name', 'final_Policy_No', 'ilpos_Policy_Number',
             'customer_Name', 'usgiNetPremium', 'usgiNetPremium', 'net_Premium',
             'gwp', 'total_amount'],
            [['OWN-1/00/B00', 'A', 'OWN-1/00/B00', 'BOOK-1/00/000', 'A', 939, 939,
              939, 2172, 23.475]])
        rows = self.read('UNIVERSAL_SOMPO', raw)
        self.assertEqual(rows[0]['policy_no'], 'BOOK-1/00/000')
        self.assertEqual(money(rows[0]['premium']), Decimal('939.00'))
        self.assertEqual(Decimal(str(rows[0]['incoming_commission'])), Decimal('23.475'))


class ThroughAReconcile(TestCase):
    def setUp(self):
        self.partner = make_partner()
        self.batch = models.IngestionBatch.objects.create(
            cycle_month=JUL, source=models.PolicySource.UPLOAD)

    def _run(self, layout, raw):
        ins = models.Insurer.objects.get(canonical_name=LAYOUTS[layout]['insurer'])
        mapping, _ = recon_statement_maps.build_mapping(layout)
        mapping.save()
        run = models.ReconciliationRun.objects.create(
            cycle_month=JUL, original_filename='s.xlsx')
        recon.reconcile_workbook(run, _bytes(raw), recon.scope_for_run(JUL, mapping),
                                 mapping=mapping)
        return run, ins

    def test_hdfc_life_two_lines_hold_until_finance_says_both_count(self):
        ins = models.Insurer.objects.create(canonical_name='HDFC Life')
        rec = make_calc_record(make_policy(
            self.partner, ins, policy_no='HL-1', net_premium='9915.00',
            batch=self.batch, product=models.ProductLine.LIFE))
        raw = workbook(
            'Master data', [],
            ['ORIGAMT', 'Commission Type', 'Policy No', 'Premium amt'],
            [[3470.25, 'BC', 'HL-1', 9915.0], [1983.0, 'PC', 'HL-1', 9915.0]])
        self._run('HDFC_LIFE', raw)
        rec.refresh_from_db()
        self.assertIn('ambiguous', rec.reconciliations.first().hold_reason)
        self.assertIsNone(rec.incoming_commission)

    def test_hdfc_life_one_line_on_a_policy_reads_as_it_stands(self):
        ins = models.Insurer.objects.create(canonical_name='HDFC Life')
        rec = make_calc_record(make_policy(
            self.partner, ins, policy_no='HL-3', net_premium='15000.00',
            batch=self.batch, product=models.ProductLine.LIFE), net_payable='100.00')
        raw = workbook(
            'Master data', [],
            ['ORIGAMT', 'Commission Type', 'Policy No', 'Premium amt'],
            [[450.0, 'RP', 'HL-3', 15000.0]])
        self._run('HDFC_LIFE', raw)
        rec.refresh_from_db()
        self.assertEqual(rec.incoming_commission, Decimal('450.00'))

    def test_hdfc_life_reads_past_its_summary_sheet(self):
        from openpyxl import load_workbook
        book = load_workbook(_bytes(workbook(
            'Master data', [],
            ['ORIGAMT', 'Commission Type', 'Policy No', 'Premium amt'],
            [[450.0, 'RP', 'HL-2', 15000.0]])))
        summary = book.create_sheet('Summary', 0)
        summary.append(['VendorCode', 'NetAmount'])
        out = _bytes_of(book)
        models.Insurer.objects.create(canonical_name='HDFC Life')
        mapping, _ = recon_statement_maps.build_mapping('HDFC_LIFE')
        cells = [c for _n, c in recon.parse_mis_workbook(out, mapping=mapping)]
        self.assertEqual([c['policy_no'] for c in cells], ['HL-2'])

    def test_universal_sompo_matches_on_the_book_number_not_its_own(self):
        ins = models.Insurer.objects.create(
            canonical_name=LAYOUTS['UNIVERSAL_SOMPO']['insurer'])
        rec = make_calc_record(make_policy(
            self.partner, ins, policy_no='USGI/WEB/86/00/000', net_premium='939.00',
            batch=self.batch), net_payable='10.00')
        raw = workbook(
            'Sheet1', [],
            ['final_Policy_No', 'ilpos_Policy_Number', 'net_Premium', 'gwp',
             'total_amount'],
            [['USGI/WEB/97/00/B00', 'USGI/WEB/86/00/000', 939, 2172, 23.48]])
        self._run('UNIVERSAL_SOMPO', raw)
        rec.refresh_from_db()
        self.assertEqual(rec.incoming_commission, Decimal('23.48'))
        self.assertEqual(rec.reconciliations.first().match_result,
                         models.MatchResult.MATCHED)


def _bytes(raw):
    from io import BytesIO
    return BytesIO(raw)


def _bytes_of(book):
    from io import BytesIO
    buf = BytesIO()
    book.save(buf)
    buf.seek(0)
    return buf
