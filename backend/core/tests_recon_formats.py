"""DR-1c on-disk MIS format behavior tests (runs in the preship gate).

The real insurer statements arrive in THREE on-disk containers
(docs/INSURER_MIS_FORMATS.md section 3.3): real XLSX (Care / Go Digit /
TATA AIG), TAB-SEPARATED TEXT despite the .xls name (HDFC Ergo), and CSV
(ICICI Lombard). parse_mis_workbook byte-SNIFFS the container - it never
trusts the filename - and reads all three through the one shared
header/row pipeline. Anything else (OLE2 legacy Excel binary, UTF-16
text, NUL-bearing binaries, undelimited prose) is a LOUD ValueError that
FAILS the run - never a guessed parse (NO SILENT WRONG PAYOUT applied to
file reading).

Fixtures are SYNTHETIC (fake values, real headers) - seam (c) untouched.
"""
import io
from datetime import date
from decimal import Decimal

from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import TestCase
from rest_framework.test import APITestCase

from core import misfile, models, recon
from core.tests_recon import (make_calc_record, make_insurer, make_partner,
                              make_policy, make_run)

JUL = date(2026, 7, 1)

# The real HDFC / ICICI source-column labels the seeded mappings read
# (docs/INSURER_MIS_FORMATS.md section 2 / seed_mis_mappings).
HDFC_HEADERS = ('Policy_Num', 'Premium_For_Commission', 'TOTAL_COMM')
ICICI_HEADERS = ('POLICY_NUMBER', 'PREMIUM_FOR_PAYOUTS', 'ACTUAL_COMMISSION')


def text_file(lines, newline='\n', encoding='utf-8'):
    """BytesIO of encoded text `lines` (the on-disk delimited-text builder)."""
    return io.BytesIO((newline.join(lines) + newline).encode(encoding))


def tsv_file(headers, rows):
    """A synthetic HDFC-style statement: TAB-separated text, bare-LF endings
    (the real files' exact shape - probed s40)."""
    lines = ['\t'.join(headers)]
    lines += ['\t'.join(str(c) for c in r) for r in rows]
    return text_file(lines)


def csv_file(headers, rows, newline='\r\n'):
    """A synthetic ICICI-style statement: CSV with CRLF endings (the real
    file's exact shape - probed s40)."""
    lines = [','.join(headers)]
    lines += [','.join(str(c) for c in r) for r in rows]
    return text_file(lines, newline=newline)


# ---------------------------------------------------------------------------
# misfile - the pure sniff/decode/split layer (no DB)
# ---------------------------------------------------------------------------

class SniffTests(TestCase):
    def test_zip_magic_is_xlsx(self):
        self.assertEqual(misfile.sniff_kind(b'PK\x03\x04' + b'rest'),
                         misfile.KIND_XLSX)

    def test_ole2_magic_is_ole2(self):
        self.assertEqual(
            misfile.sniff_kind(b'\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1' + b'rest'),
            misfile.KIND_OLE2)

    def test_anything_else_is_text(self):
        self.assertEqual(misfile.sniff_kind(b'Month\tParent'),
                         misfile.KIND_TEXT)

    def test_tsv_rows_roundtrip(self):
        raw = tsv_file(('A', 'B'), [('1', '2'), ('3', '4')]).getvalue()
        self.assertEqual(misfile.rows_from_delimited_text(raw),
                         [('A', 'B'), ('1', '2'), ('3', '4')])

    def test_csv_crlf_and_bom_roundtrip(self):
        raw = b'\xef\xbb\xbf' + csv_file(('A', 'B'), [('1', '2')]).getvalue()
        self.assertEqual(misfile.rows_from_delimited_text(raw),
                         [('A', 'B'), ('1', '2')])

    def test_csv_quoted_comma_stays_one_cell(self):
        raw = b'A,B,C\r\n"Doe, Jane",2,3\r\n'
        self.assertEqual(misfile.rows_from_delimited_text(raw),
                         [('A', 'B', 'C'), ('Doe, Jane', '2', '3')])

    def test_blank_line_keeps_row_numbering(self):
        # A blank interior line stays a (blank) row so downstream 1-based
        # source_row_numbers keep matching the physical file line.
        raw = b'A,B\r\n\r\n1,2\r\n'
        rows = misfile.rows_from_delimited_text(raw)
        self.assertEqual(len(rows), 3)
        self.assertEqual(rows[0], ('A', 'B'))
        self.assertEqual(rows[1], ())
        self.assertEqual(rows[2], ('1', '2'))

    def test_delimiter_is_majority_vote_not_first_line(self):
        # A banner line with no delimiter must not blind the sniffer to the
        # tab-separated table under it.
        raw = b'Statement for June\nA\tB\n1\t2\n3\t4\n'
        self.assertEqual(misfile.rows_from_delimited_text(raw),
                         [('Statement for June',), ('A', 'B'),
                          ('1', '2'), ('3', '4')])

    def test_tab_wins_a_tie(self):
        # Every line carries BOTH delimiters -> tie -> TAB wins (a
        # tab-separated header may contain commas, never vice versa), so the
        # comma stays inside the cell value.
        raw = b'A\tB,C\n1\t2,3\n'
        self.assertEqual(misfile.rows_from_delimited_text(raw),
                         [('A', 'B,C'), ('1', '2,3')])

    def test_comma_majority_beats_a_stray_tab(self):
        # One line contains a tab but the file is comma-majority -> CSV.
        raw = b'A,B\r\n1,2\r\nnote\twith tab,3\r\n4,5\r\n'
        rows = misfile.rows_from_delimited_text(raw)
        self.assertEqual(rows[0], ('A', 'B'))
        self.assertEqual(rows[1], ('1', '2'))
        self.assertEqual(rows[2], ('note\twith tab', '3'))

    def test_cp1252_fallback_decodes_non_utf8_bytes(self):
        # A Windows-exported name column with a cp1252-only byte (0xE9,
        # e-acute - invalid as a UTF-8 start byte) falls down the decode
        # ladder without corrupting any ASCII digit around it.
        raw = b'A,B\r\nRen\xe9e,10000.00\r\n'
        rows = misfile.rows_from_delimited_text(raw)
        self.assertEqual(rows[1], ('Ren\xe9e', '10000.00'))

    def test_utf16_is_loud(self):
        raw = 'A,B\n1,2\n'.encode('utf-16')
        with self.assertRaisesMessage(ValueError, 'UTF-16'):
            misfile.rows_from_delimited_text(raw)

    def test_nul_binary_is_loud(self):
        # The fixture CONTAINS commas, so without the NUL guard it would
        # decode via cp1252 and csv-parse "plausibly" - the assertion pins
        # the BINARY message to prove the guard itself fired.
        with self.assertRaisesMessage(ValueError, 'binary'):
            misfile.rows_from_delimited_text(b'A,B\x00\r\n1,2\r\n')

    def test_undelimited_prose_is_loud(self):
        with self.assertRaises(ValueError):
            misfile.rows_from_delimited_text(b'this is not a statement at all')

    def test_empty_file_is_loud(self):
        with self.assertRaisesMessage(ValueError, 'empty'):
            misfile.rows_from_delimited_text(b'')

    def test_read_bytes_accepts_a_path_string(self):
        import tempfile
        import os
        with tempfile.TemporaryDirectory() as td:
            path = os.path.join(td, 'mis.csv')
            with open(path, 'wb') as fh:
                fh.write(b'A,B\r\n1,2\r\n')
            self.assertEqual(misfile.read_bytes(path), b'A,B\r\n1,2\r\n')

    def test_read_bytes_rejects_a_text_mode_stream(self):
        with self.assertRaisesMessage(ValueError, 'BINARY'):
            misfile.read_bytes(io.StringIO('A,B\n1,2\n'))


# ---------------------------------------------------------------------------
# Text statements through the full parse -> stage -> reconcile chain
# ---------------------------------------------------------------------------

class TextFormatReconcileTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command('seed_reference_data')
        call_command('seed_mis_mappings')

    def _record(self, insurer_name, policy_no):
        insurer = models.Insurer.objects.get(canonical_name=insurer_name)
        partner = make_partner(name='P-%s' % policy_no)
        policy = make_policy(partner, insurer, policy_no=policy_no,
                             net_premium='10000.00')
        return make_calc_record(policy, net_payable='1960.00')

    def test_hdfc_tsv_named_xls_reconciles_via_mapping(self):
        # The real HDFC ".xls" is tab-separated text - the name lies, the
        # bytes decide.
        rec = self._record('HDFC ERGO General Insurance Company Limited',
                           'POL-HDFC-TSV')
        mapping = models.MisColumnMapping.objects.get(
            name='HDFC Ergo - Commission statement')
        fileobj = tsv_file(HDFC_HEADERS,
                           [('POL-HDFC-TSV', '10000.00', '5000.00')])
        run = make_run()
        report = recon.reconcile_workbook(run, fileobj, [rec], mapping=mapping)
        self.assertEqual(report['matched'], 1)
        item = rec.reconciliations.get()
        self.assertEqual(item.match_result, models.MatchResult.MATCHED)
        # String amounts staged as the exact Decimal written in the file.
        self.assertEqual(item.insurer_premium, Decimal('10000.00'))
        self.assertEqual(item.incoming_commission, Decimal('5000.00'))

    def test_icici_csv_reconciles_via_mapping(self):
        rec = self._record('ICICI Lombard General Insurance Company Limited',
                           'POL-ICICI-CSV')
        mapping = models.MisColumnMapping.objects.get(
            name='ICICI Lombard - Cycle statement')
        fileobj = csv_file(ICICI_HEADERS,
                           [('POL-ICICI-CSV', '10000.00', '5000.00')])
        run = make_run()
        report = recon.reconcile_workbook(run, fileobj, [rec], mapping=mapping)
        self.assertEqual(report['matched'], 1)
        self.assertEqual(rec.reconciliations.get().match_result,
                         models.MatchResult.MATCHED)

    def test_unmapped_quoted_comma_column_does_not_shift(self):
        # An unmapped CSV column whose value contains a quoted comma (a real
        # customer-name shape) must not shift the mapped columns.
        rec = self._record('ICICI Lombard General Insurance Company Limited',
                           'POL-ICICI-Q')
        mapping = models.MisColumnMapping.objects.get(
            name='ICICI Lombard - Cycle statement')
        raw = (b'POLICY_NUMBER,INSURED_CUSTOMER_NAME,PREMIUM_FOR_PAYOUTS,'
               b'ACTUAL_COMMISSION\r\n'
               b'POL-ICICI-Q,"Doe, Jane",10000.00,5000.00\r\n')
        run = make_run()
        report = recon.reconcile_workbook(run, io.BytesIO(raw), [rec],
                                          mapping=mapping)
        self.assertEqual(report['matched'], 1)
        self.assertEqual(rec.reconciliations.get().insurer_premium,
                         Decimal('10000.00'))

    def test_text_header_row_index_applies(self):
        # A banner line above the header works exactly as on a sheet.
        ins = make_insurer()
        partner = make_partner()
        policy = make_policy(partner, ins, policy_no='POL-BANNER',
                             net_premium='10000.00')
        rec = make_calc_record(policy, net_payable='1960.00')
        fileobj = text_file([
            'Statement for June',
            '\t'.join(('Policy No', 'Insurer', 'Premium', 'Commission')),
            '\t'.join(('POL-BANNER', ins.canonical_name, '10000.00',
                       '5000.00')),
        ])
        run = make_run()
        report = recon.reconcile_workbook(run, fileobj, [rec],
                                          header_row_index=1)
        self.assertEqual(report['matched'], 1)

    def test_text_with_pinned_sheet_mapping_is_loud(self):
        # Picking a sheet-pinned layout (Care) for a sheetless text file is a
        # wrong pairing - LOUD error naming both sides, run FAILED, never a
        # silent first-sheet-style guess.
        mapping = models.MisColumnMapping.objects.get(
            name='Care Health - PolicyWise')
        fileobj = csv_file(('Policy No', 'Premium', 'Commission'),
                           [('POL-X', '1', '1')])
        run = make_run()
        with self.assertRaisesMessage(ValueError, 'PolicyWise'):
            recon.reconcile_workbook(run, fileobj, [], mapping=mapping)
        run.refresh_from_db()
        self.assertEqual(run.status, models.ReconciliationRunStatus.FAILED)


# ---------------------------------------------------------------------------
# Unsupported containers stay LOUD failures
# ---------------------------------------------------------------------------

class FormatErrorTests(TestCase):
    def _fails(self, raw, *fragments):
        run = make_run()
        with self.assertRaises(ValueError) as ctx:
            recon.reconcile_workbook(run, io.BytesIO(raw), [])
        for fragment in fragments:
            self.assertIn(fragment, str(ctx.exception))
        run.refresh_from_db()
        self.assertEqual(run.status, models.ReconciliationRunStatus.FAILED)

    def test_ole2_legacy_xls_is_loud(self):
        # A GENUINE binary .xls (OLE2) is unsupported: name the remedy, never
        # feed it to a guessed parser.
        self._fails(b'\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1' + b'\x00' * 32,
                    'legacy', '.xlsx')

    def test_utf16_text_is_loud(self):
        self._fails('A,B\n1,2\n'.encode('utf-16'), 'UTF-16')

    def test_nul_binary_is_loud(self):
        # Comma-bearing NUL fixture: only the NUL guard makes this fail.
        self._fails(b'A,B\x00\r\n1,2\r\n', 'binary')

    def test_undelimited_prose_is_loud(self):
        self._fails(b'this is not an insurer statement')


# ---------------------------------------------------------------------------
# The HTTP surface end-to-end (the view stays extension-blind; bytes decide)
# ---------------------------------------------------------------------------

class FormatApiTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        call_command('seed_reference_data')
        call_command('seed_mis_mappings')

    def setUp(self):
        self.user = models.User.objects.create_user(
            'finance', password='x', role=models.Role.FINANCE)
        self.client.force_authenticate(self.user)
        self.batch = models.IngestionBatch.objects.create(
            cycle_month=JUL, source=models.PolicySource.UPLOAD)

    def _record(self, insurer_name, policy_no):
        insurer = models.Insurer.objects.get(canonical_name=insurer_name)
        partner = make_partner(name='P-%s' % policy_no)
        policy = make_policy(partner, insurer, policy_no=policy_no,
                             net_premium='10000.00', batch=self.batch)
        return make_calc_record(policy, net_payable='1960.00')

    def test_csv_upload_reconciles_via_mapping(self):
        self._record('ICICI Lombard General Insurance Company Limited',
                     'POL-API-CSV')
        buf = csv_file(ICICI_HEADERS, [('POL-API-CSV', '10000.00', '5000.00')])
        f = SimpleUploadedFile('icici cycle 1.csv', buf.getvalue(),
                               content_type='text/csv')
        resp = self.client.post('/api/recon/upload/', {
            'file': f, 'cycle_month': '2026-07',
            'mapping': 'ICICI Lombard - Cycle statement'}, format='multipart')
        self.assertEqual(resp.status_code, 201)
        self.assertEqual(resp.data['report']['matched'], 1)

    def test_tsv_named_xls_upload_reconciles_via_mapping(self):
        # The real HDFC drop: a .xls NAME over tab-separated text bytes.
        self._record('HDFC ERGO General Insurance Company Limited',
                     'POL-API-TSV')
        buf = tsv_file(HDFC_HEADERS, [('POL-API-TSV', '10000.00', '5000.00')])
        f = SimpleUploadedFile('202606_189_BC100104.xls', buf.getvalue(),
                               content_type='application/vnd.ms-excel')
        resp = self.client.post('/api/recon/upload/', {
            'file': f, 'cycle_month': '2026-07',
            'mapping': 'HDFC Ergo - Commission statement'},
            format='multipart')
        self.assertEqual(resp.status_code, 201)
        self.assertEqual(resp.data['report']['matched'], 1)
