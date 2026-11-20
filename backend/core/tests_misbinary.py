"""XLS-XLSB-1: old binary Excel statements read exactly like their .xlsx save.

Until 2026-11-20 a genuine legacy .xls (Shriram, Manipal Cigna) and an .xlsb
(Go Digit) were refused, and the client was told to save each as .xlsx. It
stopped their reconciliation three times. They are read now, by
core.misbinary, under ONE rule: the same workbook saved as .xlsx, .xls and
.xlsb must give reconciliation the same rows, value AND type.

The three fixtures in testdata/ are ONE synthetic workbook written by Excel
itself and saved in the three formats (fake values; seam (c) untouched). It
carries the cases that separate the formats: policy numbers as text and as a
number, leading zeros, kept spaces, float noise, negatives, a 16-digit
number on each side of Excel's 1e16 boundary, dates, booleans, two kinds of
error cell, text that looks like an .xlsb error code, a blank row, a banner
row above the header and a second sheet.

Measured the same way on the six real statements held locally, each against
its Excel save, through its own declared layout (2026-11-20): identical.
"""
import io
import os
import types
import zipfile
from datetime import date, datetime
from decimal import Decimal
from unittest import mock

import openpyxl
from django.test import SimpleTestCase, TestCase

from core import misbinary, misfile, models, recon
from core.tests_recon import (make_calc_record, make_insurer, make_partner,
                              make_policy, make_run)

HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'testdata')
OLE2 = b'\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1'


def sample(ext):
    with open(os.path.join(HERE, 'statement_formats_sample.' + ext),
              'rb') as fh:
        return fh.read()


def xlsx_rows(sheet):
    wb = openpyxl.load_workbook(io.BytesIO(sample('xlsx')), read_only=True,
                                data_only=True)
    try:
        return trim(tuple(r) for r in wb[sheet].iter_rows(values_only=True))
    finally:
        wb.close()


def trim(rows):
    """Rows without trailing empty cells and trailing empty rows - what the
    shared pipeline is indifferent to."""
    out = []
    for row in rows:
        row = list(row)
        while row and row[-1] is None:
            row.pop()
        out.append(tuple(row))
    while out and not out[-1]:
        out.pop()
    return out


def typed(rows):
    return [tuple((type(v).__name__, v) for v in row) for row in rows]


LAYOUT = types.SimpleNamespace(
    name='Synthetic layout', sheet_name='Statement', header_row_index=2,
    column_map={'policy_no': 'Policy Number', 'premium': 'Premium',
                'incoming_commission': 'Commission'},
    posting_ref_column='Posting Ref',
    policy_no_book_pattern='', policy_no_statement_pattern='')


class SniffTests(SimpleTestCase):

    def test_each_container_is_told_apart_by_its_bytes(self):
        self.assertEqual(misfile.sniff_kind(sample('xlsx')), misfile.KIND_XLSX)
        self.assertEqual(misfile.sniff_kind(sample('xlsb')), misfile.KIND_XLSB)
        self.assertEqual(misfile.sniff_kind(sample('xls')), misfile.KIND_OLE2)

    def test_a_broken_zip_is_left_to_the_xlsx_reader(self):
        self.assertEqual(misfile.sniff_kind(b'PK\x03\x04 not a zip'),
                         misfile.KIND_XLSX)


class SameRowsAsXlsxTests(SimpleTestCase):

    def test_the_fixture_carries_the_cases_that_matter(self):
        rows = xlsx_rows('Statement')
        flat = [v for row in rows for v in row]
        self.assertIn('0007654321', flat)             # leading zeros, text
        self.assertIn('  SYN 77  ', flat)             # spaces kept
        self.assertIn(9876543210, flat)               # a policy no AS a number
        self.assertIn(9999999999999990, flat)         # largest int in .xlsx
        self.assertIn(1e16, flat)                     # ...and the first float
        self.assertIn('#N/A', flat)
        self.assertIn('#DIV/0!', flat)
        self.assertIn('0x2a', flat)                   # text, not an error
        self.assertIn(True, flat)
        self.assertTrue(any(isinstance(v, datetime) for v in flat))
        self.assertTrue(any(isinstance(v, float) and v != round(v, 10)
                            for v in flat))           # float noise
        self.assertEqual(rows[7], ())                 # the blank row

    def test_legacy_xls_gives_the_same_cells_as_xlsx(self):
        for sheet in ('Statement', 'Other sheet'):
            self.assertEqual(
                typed(trim(misbinary.rows_from_xls(sample('xls'), sheet))),
                typed(xlsx_rows(sheet)), sheet)

    def test_xlsb_gives_the_same_cells_as_xlsx_but_for_dates(self):
        want = xlsx_rows('Statement')
        got = trim(misbinary.rows_from_xlsb(sample('xlsb'), 'Statement'))
        self.assertEqual(len(got), len(want))
        dates = 0
        for row_w, row_g in zip(want, got):
            self.assertEqual(len(row_g), len(row_w))
            for w, g in zip(row_w, row_g):
                if isinstance(w, datetime):
                    # THE ONE DIFFERENCE, pinned: an .xlsb date arrives as
                    # Excel's serial number (days since 1899-12-30).
                    self.assertIsInstance(g, int)
                    self.assertEqual(g, (w.date() - date(1899, 12, 30)).days)
                    dates += 1
                else:
                    self.assertEqual((type(g).__name__, g),
                                     (type(w).__name__, w))
        self.assertEqual(dates, 5)
        self.assertEqual(
            typed(trim(misbinary.rows_from_xlsb(sample('xlsb'),
                                                'Other sheet'))),
            typed(xlsx_rows('Other sheet')))

    def test_reconciliation_sees_the_same_rows_from_all_three(self):
        # What is compared and stored: row number, policy number, the two
        # amounts and the posting reference - value AND type.
        parsed = {ext: recon.parse_mis_workbook(sample(ext), mapping=LAYOUT)
                  for ext in ('xlsx', 'xls', 'xlsb')}
        self.assertEqual(len(parsed['xlsx']), 8)
        for ext in ('xls', 'xlsb'):
            self.assertEqual(
                [(n, sorted((k, type(v).__name__, v) for k, v in c.items()))
                 for n, c in parsed[ext]],
                [(n, sorted((k, type(v).__name__, v) for k, v in c.items()))
                 for n, c in parsed['xlsx']], ext)
        numbers = dict((c['policy_no'], n) for n, c in parsed['xls'])
        self.assertEqual(numbers[9876543210], 9)      # an int, not 9876543210.0
        self.assertEqual(numbers['0007654321'], 5)

    def test_the_first_sheet_is_read_when_none_is_named(self):
        for reader, ext in ((misbinary.rows_from_xls, 'xls'),
                            (misbinary.rows_from_xlsb, 'xlsb')):
            self.assertEqual(trim(reader(sample(ext)))[0][0],
                             xlsx_rows('Statement')[0][0], ext)


class WholeNumberBoundaryTests(SimpleTestCase):
    """Measured on Excel 2026-11-20: a whole number is written into .xlsx as
    plain digits (openpyxl: int) up to 9999999999999990 and as 1E+16
    (openpyxl: float) from there on."""

    def test_below_the_boundary_is_an_int(self):
        for value in (0.0, 100.0, -3.0, 9876543210.0, 9999999999999990.0,
                      -9999999999999990.0):
            got = misbinary._number(value)
            self.assertIsInstance(got, int, value)
            self.assertEqual(got, value)

    def test_at_or_above_it_and_fractions_stay_floats(self):
        for value in (1e16, -1e16, 1.23456789012345e19, 0.5, 15084.78,
                      3.3000000000000003):
            self.assertIsInstance(misbinary._number(value), float, value)

    def test_a_boolean_is_not_a_number(self):
        self.assertIs(misbinary._number(True), True)


class RefusalTests(TestCase):
    """What cannot be read is refused whole and says what to do."""

    def refused(self, raw, *fragments, **kwargs):
        with self.assertRaises(ValueError) as ctx:
            recon.parse_mis_workbook(raw, **kwargs)
        for fragment in fragments:
            self.assertIn(fragment, str(ctx.exception))

    def test_something_that_only_looks_like_an_xls(self):
        self.refused(OLE2 + b'\x00' * 64, 'legacy binary Excel',
                     'could not be read', '.xlsx')

    def test_a_cut_off_xls(self):
        self.refused(sample('xls')[:3000], 'could not be read', '.xlsx')

    def test_a_cut_off_xlsb_part(self):
        buf = io.BytesIO()
        with zipfile.ZipFile(io.BytesIO(sample('xlsb'))) as src, \
                zipfile.ZipFile(buf, 'w') as dst:
            for info in src.infolist():
                data = src.read(info.filename)
                if info.filename.startswith('xl/worksheets/'):
                    data = data[:40]
                dst.writestr(info.filename, data)
        with self.assertRaises(ValueError):
            recon.parse_mis_workbook(buf.getvalue(), mapping=LAYOUT)

    def test_a_missing_sheet_names_the_sheets_there_are(self):
        for ext in ('xls', 'xlsb'):
            self.refused(sample(ext), "sheet 'Nope' not found", 'Statement',
                         'Other sheet', sheet_name='Nope')

    def test_an_xlsb_that_would_expand_too_far(self):
        with mock.patch.object(misbinary, 'MAX_EXPANDED_BYTES', 1000):
            self.refused(sample('xlsb'), 'expands past', 'refusing')

    def test_a_refused_file_fails_the_run_and_stages_nothing(self):
        run = make_run()
        with self.assertRaises(ValueError):
            recon.reconcile_workbook(run, io.BytesIO(OLE2 + b'\x00' * 64), [])
        run.refresh_from_db()
        self.assertEqual(run.status, models.ReconciliationRunStatus.FAILED)
        self.assertEqual(run.mis_rows.count(), 0)


class ImportTests(TestCase):
    """End to end: an old-format statement reconciles like its .xlsx."""

    def setUp(self):
        self.ins = make_insurer()
        partner = make_partner()
        policy = make_policy(partner, self.ins, policy_no='SYN/2026/000123',
                             net_premium='10000.00')
        self.rec = make_calc_record(policy, net_payable='1960.00')
        self.mapping = models.MisColumnMapping.objects.create(
            name='Synthetic layout', insurer=self.ins,
            sheet_name='Statement', header_row_index=2,
            column_map=dict(LAYOUT.column_map))

    def run_for(self, ext):
        run = make_run()
        report = recon.reconcile_workbook(run, io.BytesIO(sample(ext)),
                                          [self.rec], mapping=self.mapping)
        rows = [(r.source_row_number, r.policy_no, r.insurer_premium,
                 r.incoming_commission, r.status)
                for r in run.mis_rows.order_by('source_row_number')]
        return report, rows

    def test_all_three_formats_reconcile_alike(self):
        report_x, rows_x = self.run_for('xlsx')
        self.assertEqual(report_x['matched'], 1)
        self.assertIn((4, 'SYN/2026/000123', Decimal('10000.00'),
                       Decimal('2500.00'),
                       models.InsurerMisRowStatus.MATCHED), rows_x)
        for ext in ('xls', 'xlsb'):
            self.rec.reconciliations.all().delete()
            report, rows = self.run_for(ext)
            self.assertEqual(rows, rows_x, ext)
            self.assertEqual(report['matched'], report_x['matched'], ext)


class PinnedReaderTests(SimpleTestCase):
    """misbinary walks pyxlsb's record stream (see _xlsb_rows) and was proven
    against these exact versions. An upgrade must repeat the proof, not ride
    in unseen."""

    def test_the_versions_the_proof_was_run_on(self):
        import pyxlsb
        import xlrd
        self.assertEqual(xlrd.__version__, '2.0.1')
        self.assertEqual(pyxlsb.__version__, '1.0.10')

    def test_requirements_pin_them(self):
        path = os.path.join(os.path.dirname(HERE), os.pardir,
                            'requirements.txt')
        text = open(path, encoding='ascii').read()
        self.assertIn('xlrd==2.0.1', text)
        self.assertIn('pyxlsb==1.0.10', text)
