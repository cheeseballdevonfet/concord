"""STMT-COLS-1: a statement file the chosen layout cannot read is refused.

The incident (hosted, 2026-10-21): fourteen statement files from twelve
insurers went up in ONE upload under ONE insurer's layout. None of the
files had that layout's policy-number column, so every row (679) staged as
an ERROR "Missing policy_no." and the run completed RECONCILED - the
screen said the statement was imported. Nothing was read, and nothing said
so.

The rule: a file with no policy-number column under the chosen layout
(or, with no layout, under any generic header) is the wrong file or the
wrong layout, and is refused whole, naming what was looked for. With
several files, every file is read first and each misfit is named in one
refusal; nothing is staged and no hold is touched.

Fixtures are SYNTHETIC.
"""
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from rest_framework.test import APITestCase

from core import models, recon
from core.tests_recon import build_mis_xlsx, make_run
from core.tests_recon_scope import JUL, stmt, two_insurer_book

XLSX_CT = ('application/vnd.openxmlformats-officedocument.'
           'spreadsheetml.sheet')


def other_insurers_file(rows=3):
    """A statement of some OTHER insurer: real-looking, but none of the
    pinned layout's columns."""
    return build_mis_xlsx(
        [('CERT-%d' % n, 1000 + n, 100 + n) for n in range(rows)],
        headers=('Certificate No', 'Gross Premium', 'Brokerage'))


class ParserRefusalTests(TestCase):

    def setUp(self):
        (self.ins_a, _b, _ra, _rb, self.map_a, _mb) = two_insurer_book()

    def test_layout_file_without_its_policy_column_is_refused(self):
        with self.assertRaises(ValueError) as cm:
            recon.parse_mis_workbook(other_insurers_file(),
                                     mapping=self.map_a)
        msg = str(cm.exception)
        self.assertIn('no policy number column', msg)
        self.assertIn("'map-a'", msg)               # the layout picked
        self.assertIn("'Policy Number'", msg)       # what it looks for
        self.assertIn('Certificate No', msg)        # what the file has

    def test_generic_file_without_any_policy_header_is_refused(self):
        with self.assertRaises(ValueError) as cm:
            recon.parse_mis_workbook(other_insurers_file())
        self.assertIn('no policy number column found', str(cm.exception))
        self.assertIn('Certificate No', str(cm.exception))

    def test_header_row_set_on_a_banner_is_refused(self):
        # The real header sits under two banner rows; read from row 1, the
        # "header" is a banner and holds no policy column.
        buf = build_mis_xlsx([('POL-A1', 10000, 2500)],
                             headers=('Policy Number', 'Premium',
                                      'Incoming Commission'),
                             header_row_index=2)
        with self.assertRaises(ValueError) as cm:
            recon.parse_mis_workbook(buf, mapping=self.map_a,
                                     header_row_index=0)
        self.assertIn('no policy number column', str(cm.exception))

    # -- adjacent inputs: what still reads ---------------------------------

    def test_the_right_file_still_reads(self):
        rows = recon.parse_mis_workbook(stmt('POL-A1', 10000, 2500),
                                        mapping=self.map_a)
        self.assertEqual([c['policy_no'] for _n, c in rows], ['POL-A1'])

    def test_a_header_differing_only_in_case_still_reads(self):
        buf = build_mis_xlsx([('POL-A1', 10000, 2500)],
                             headers=('POLICY NUMBER', 'premium',
                                      'Incoming Commission'))
        rows = recon.parse_mis_workbook(buf, mapping=self.map_a)
        self.assertEqual(rows[0][1]['policy_no'], 'POL-A1')

    def test_a_blank_policy_cell_is_still_a_row_error_not_a_refusal(self):
        # The column exists; one row left it empty. That is one bad row,
        # not a wrong file - it stages as an ERROR and the rest reads.
        buf = build_mis_xlsx([('POL-A1', 10000, 2500), ('', 500, 50)],
                             headers=('Policy Number', 'Premium',
                                      'Incoming Commission'))
        run = make_run(JUL)
        recon.stage_mis_run(run, recon.parse_mis_workbook(
            buf, mapping=self.map_a), default_insurer=self.ins_a)
        by_status = {r.status: r.reason for r in run.mis_rows.all()}
        self.assertEqual(by_status[models.InsurerMisRowStatus.ERROR],
                         'Missing policy_no.')
        self.assertEqual(run.mis_rows.count(), 2)


class MixedUploadTests(TestCase):

    def setUp(self):
        (self.ins_a, _b, self.rec_a, _rb, self.map_a, _mb) = \
            two_insurer_book()

    def test_every_misfit_is_named_and_nothing_is_staged(self):
        run = make_run(JUL)
        records = recon.scope_for_run(JUL, self.map_a)
        sources = [('acme sep.xlsx', stmt('POL-A1', 10000, 2500), self.map_a),
                   ('care.xlsx', other_insurers_file(), self.map_a),
                   ('chola.xlsx', other_insurers_file(5), self.map_a)]
        with self.assertRaises(ValueError) as cm:
            recon.reconcile_statement_sources(run, sources, records)
        msg = str(cm.exception)
        self.assertIn('2 of 3 file(s) do not fit layout', msg)
        self.assertIn('care.xlsx: no policy number column', msg)
        self.assertIn('chola.xlsx: no policy number column', msg)
        self.assertNotIn('acme sep.xlsx:', msg)      # the fitting file
        run.refresh_from_db()
        self.assertEqual(run.status, models.ReconciliationRunStatus.FAILED)
        self.assertEqual(run.mis_rows.count(), 0)
        self.assertEqual(run.items.count(), 0)

    def test_a_carried_hold_is_not_touched_by_a_refused_upload(self):
        # A hold carried from July for this insurer. Before the rule the
        # mis-fit run reconciled anyway and re-held it under the new month.
        first = make_run(JUL)
        recon.reconcile_statement_sources(
            first, [('acme jul.xlsx', stmt('POL-OTHER', 1, 1), self.map_a)],
            recon.scope_for_run(JUL, self.map_a))
        held = self.rec_a.reconciliations.get()
        self.assertEqual(held.hold_state, models.HoldState.OPEN)
        sep = make_run(JUL.replace(month=9))
        with self.assertRaises(ValueError):
            recon.reconcile_statement_sources(
                sep, [('care.xlsx', other_insurers_file(), self.map_a)],
                recon.scope_for_run(sep.cycle_month, self.map_a))
        self.assertEqual(self.rec_a.reconciliations.count(), 1)
        held.refresh_from_db()
        self.assertEqual(held.hold_state, models.HoldState.OPEN)


class UploadRouteTests(APITestCase):

    def setUp(self):
        (self.ins_a, _b, self.rec_a, _rb, self.map_a, _mb) = \
            two_insurer_book()
        self.client.force_authenticate(models.User.objects.create_user(
            'ops-cols', password='x', role=models.Role.OPERATIONS))

    def _post(self, files):
        return self.client.post(
            '/api/recon/upload/',
            {'file': files, 'cycle_month': '2026-07', 'mapping': 'map-a'},
            format='multipart')

    def test_one_wrong_file_is_a_400_with_the_reason(self):
        resp = self._post(SimpleUploadedFile(
            'care.xlsx', other_insurers_file().getvalue(),
            content_type=XLSX_CT))
        self.assertEqual(resp.status_code, 400)
        self.assertIn('no policy number column', resp.data['detail'])
        self.assertEqual(resp.data['run']['status'], 'FAILED')
        self.assertFalse(models.InsurerMisRow.objects.exists())

    def test_the_import_reply_splits_row_errors(self):
        # A total line (no policy number) is not the same as a value that
        # could not be read; the screen only turns red for the second.
        buf = build_mis_xlsx(
            [('POL-A1', 10000, 2500), ('', 10000, 2500), ('POL-X', 'abc', 10)],
            headers=('Policy Number', 'Premium', 'Incoming Commission'))
        resp = self._post(SimpleUploadedFile('acme.xlsx', buf.getvalue(),
                                             content_type=XLSX_CT))
        self.assertEqual(resp.status_code, 201, resp.data)
        self.assertEqual(resp.data['mis_counts']['ERROR'], 2)
        self.assertEqual(resp.data['mis_errors'],
                         {'no_policy_no': 1, 'other': 1})

    def test_the_multi_file_reply_splits_row_errors_too(self):
        total_line = build_mis_xlsx(
            [('', 14000, 3500)],
            headers=('Policy Number', 'Premium', 'Incoming Commission'))
        resp = self._post([
            SimpleUploadedFile('week1.xlsx', stmt('POL-A1', 10000, 2500)
                               .getvalue(), content_type=XLSX_CT),
            SimpleUploadedFile('week2.xlsx', total_line.getvalue(),
                               content_type=XLSX_CT)])
        self.assertEqual(resp.status_code, 201, resp.data)
        self.assertEqual(resp.data['mis_errors'],
                         {'no_policy_no': 1, 'other': 0})

    def test_a_mixed_upload_is_a_400_naming_the_files(self):
        resp = self._post([
            SimpleUploadedFile('acme.xlsx', stmt('POL-A1', 10000, 2500)
                               .getvalue(), content_type=XLSX_CT),
            SimpleUploadedFile('care.xlsx', other_insurers_file().getvalue(),
                               content_type=XLSX_CT)])
        self.assertEqual(resp.status_code, 400)
        self.assertIn('1 of 2 file(s)', resp.data['detail'])
        self.assertIn('care.xlsx', resp.data['detail'])
        self.assertFalse(models.InsurerMisRow.objects.exists())
        self.assertEqual(self.rec_a.reconciliations.count(), 0)
