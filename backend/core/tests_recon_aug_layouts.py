"""STMT-AUG-1 (2026-10-07) - three insurers whose first statement came with
the August package get a declared layout: National, Shriram, Future
Generali.

WHY. A statement Concord has no layout for cannot be loaded, so its
policies sit as "no statement" although the file is in hand. Each column
below was measured against the book on the real file (the notes in
recon_statement_maps carry the figures); these tests pin the declarations
and prove each one reads a sheet of that shape - headings on the declared
row, the declared labels - into the policy, the premium and the commission.

Fixtures are SYNTHETIC (invented numbers in the real files' shapes).
"""
from decimal import Decimal
from io import BytesIO

from django.test import SimpleTestCase, TestCase
from openpyxl import Workbook

from core import models, recon, recon_statement_maps

LAYOUTS = recon_statement_maps.STATEMENT_LAYOUTS


def workbook(sheet, lead_rows, headings, rows):
    wb = Workbook()
    ws = wb.active
    ws.title = sheet
    for lead in lead_rows:
        ws.append(lead)
    ws.append(headings)
    for row in rows:
        ws.append(row)
    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()


class TheThreeDeclarations(SimpleTestCase):
    def test_national(self):
        self.assertEqual(LAYOUTS['NATIONAL'], {
            'insurer': 'National Insurance Company Limited',
            'sheet_name': 'Sheet1', 'header_row_index': 4,
            'column_map': {'policy_no': 'Policy No',
                           'premium': 'Premium Amount',
                           'incoming_commission': 'Commission Amount'}})

    def test_shriram_reads_the_premium_not_the_commissionable_base(self):
        decl = LAYOUTS['SHRIRAM']
        self.assertEqual(decl['insurer'],
                         'Shriram General Insurance Company Limited')
        self.assertEqual(decl['sheet_name'], 'COMMISSION_MAILTRIGGER')
        self.assertEqual(decl['header_row_index'], 0)
        self.assertEqual(decl['column_map'], {
            'policy_no': 'Dpollno', 'premium': 'GrossAmt',
            'incoming_commission': 'TotalCommAmt'})

    def test_future_generali_reads_the_base_commission(self):
        """Base or total is finance's per-insurer call (D-80) and is not
        answered for this insurer; the base can only add a hold."""
        decl = LAYOUTS['FUTURE_GENERALI']
        self.assertEqual(decl['insurer'],
                         'Future Generali India Insurance Company Limited')
        self.assertEqual(decl['header_row_index'], 6)
        self.assertEqual(decl['column_map'], {
            'policy_no': 'POLICY_NO', 'premium': 'GWP',
            'incoming_commission': 'COMMISSION'})

    def test_zuno_is_declared_after_all(self):
        """RECALIBRATED 2026-10-08 (D-86). This asserted that Zuno had no
        layout because 'its policy rows have no heading row'. That was a
        misreading of the file: the headings are on its fourth row. The
        layout is declared and pinned in tests_d86_august_answers."""
        self.assertEqual([n for n in LAYOUTS if 'ZUNO' in n.upper()],
                         ['ZUNO'])
        self.assertEqual(LAYOUTS['ZUNO']['header_row_index'], 3)

    def test_every_key_is_a_canonical_statement_column(self):
        for name in ('NATIONAL', 'SHRIRAM', 'FUTURE_GENERALI'):
            for key in LAYOUTS[name]['column_map']:
                self.assertIn(key, recon.MIS_COLUMNS, (name, key))


def money(value):
    return Decimal(str(value)).quantize(Decimal('0.01'))


class EachLayoutReadsASheetOfItsShape(TestCase):
    """Through the real parser: recon.parse_mis_workbook with the mapping
    built from the declaration (the one constructor)."""

    def read(self, layout, raw):
        models.Insurer.objects.get_or_create(
            canonical_name=LAYOUTS[layout]['insurer'])
        mapping, insurer = recon_statement_maps.build_mapping(layout)
        self.assertIsNotNone(insurer)
        return [cell for _n, cell in
                recon.parse_mis_workbook(BytesIO(raw), mapping=mapping)]

    def test_national_skips_its_four_lead_rows(self):
        raw = workbook(
            'Sheet1',
            [[None], [None], ['SALES_CHANNNEL_CODE:1'], [None]],
            ['Office Code', 'Policy No', 'Insured Name', 'Premium Amount',
             'Commission Amount', 'OD/Other Premium'],
            [['100', 'NAT-1', 'A', 44187.0, 3314.03, 44187.0],
             ['100', 'NAT-2', 'B', 17109.0, 1283.18, 17109.0]])
        rows = self.read('NATIONAL', raw)
        self.assertEqual([r['policy_no'] for r in rows], ['NAT-1', 'NAT-2'])
        self.assertEqual(money(rows[0]['premium']), Decimal('44187.00'))
        self.assertEqual(money(rows[0]['incoming_commission']),
                         Decimal('3314.03'))
        self.assertEqual(money(rows[1]['incoming_commission']),
                         Decimal('1283.18'))

    def test_shriram_takes_the_whole_premium_and_the_total_commission(self):
        raw = workbook(
            'COMMISSION_MAILTRIGGER', [],
            ['DivisionName', 'Dpollno', 'GrossAmt', 'OD_TOTAL', 'TP_TOTAL',
             'PremiumForComm', 'ODCommAmt', 'TPCommAmt', 'TotalCommAmt'],
            [['D', 'SHR-1', 18547, 2338, 16209, 2338, 1379.42, 9563.31,
              10942.73]])
        rows = self.read('SHRIRAM', raw)
        self.assertEqual(rows[0]['policy_no'], 'SHR-1')
        self.assertEqual(money(rows[0]['premium']), Decimal('18547.00'))
        self.assertEqual(money(rows[0]['incoming_commission']),
                         Decimal('10942.73'))

    def test_future_generali_finds_its_headings_on_the_seventh_row(self):
        raw = workbook(
            'Sheet1',
            [['Month', 'Discription'], ['04_Brokerage_Jul-26', 'Comm'],
             [None], [None], [None], [None]],
            ['PRId', 'POLICY_NO', 'GWP', 'COMMISSION', 'IRDA1', 'IRDA2',
             'Total Com'],
            [[1, 'FG-1', 15387.45, 1761.22, 1761.22, 528, 2289.22]])
        rows = self.read('FUTURE_GENERALI', raw)
        self.assertEqual(rows[0]['policy_no'], 'FG-1')
        self.assertEqual(money(rows[0]['premium']), Decimal('15387.45'))
        self.assertEqual(money(rows[0]['incoming_commission']),
                         Decimal('1761.22'))
