"""RECON-MULTI-1 (s109 follow-on 14) - several statement files of ONE insurer
uploaded together reconcile as ONE run. Runs in the preship gate.

THE DEFECT (measured through the real upload API on a copy of hosted): the
Reconciliation screen took one file per upload, and each upload re-evaluates
the insurer's whole slice - so a record that is in the insurer's OTHER file
went NOT_FOUND and was held. ICICI's two July files: 12 matched -> 1;
Royal Sundaram's three weekly files: 5 matched -> 0. The merged service
(recon.reconcile_statement_sources) existed; only a script could reach it.

Fixtures are SYNTHETIC; no client data. Seam (a) untouched.
"""
from django.core.files.uploadedfile import SimpleUploadedFile
from rest_framework.test import APITestCase

from core import models
from core.tests_recon import make_calc_record, make_policy
from core.tests_recon_scope import JUL, stmt, two_insurer_book

XLSX_CT = ('application/vnd.openxmlformats-officedocument.'
           'spreadsheetml.sheet')


def upload(name, workbook):
    return SimpleUploadedFile(name, workbook.getvalue(), content_type=XLSX_CT)


class MultiFileUploadTests(APITestCase):

    def setUp(self):
        (self.ins_a, self.ins_b, self.rec_a, self.rec_b,
         self.map_a, self.map_b) = two_insurer_book()
        # A second record of insurer A, listed only in A's second file.
        self.rec_a2 = make_calc_record(make_policy(
            self.rec_a.policy.partner, self.ins_a, policy_no='POL-A2',
            net_premium='4000.00', batch=self.rec_a.policy.ingestion_batch),
            net_payable='700.00')
        self.client.force_authenticate(models.User.objects.create_user(
            'ops-multi', password='x', role=models.Role.OPERATIONS))

    def _post(self, files, mapping='map-a', **extra):
        body = dict({'file': files, 'cycle_month': '2026-07',
                     'mapping': mapping}, **extra)
        return self.client.post('/api/recon/upload/', body,
                                format='multipart')

    def _latest(self, record):
        return record.reconciliations.order_by('-id').first()

    def test_two_files_together_are_one_run_and_both_match(self):
        resp = self._post([upload('week1.xlsx', stmt('POL-A1', 10000, 2500)),
                           upload('week2.xlsx', stmt('POL-A2', 4000, 1000))])
        self.assertEqual(resp.status_code, 201, resp.data)
        self.assertEqual(resp.data['original_filename'],
                         'week1.xlsx; week2.xlsx')
        self.assertEqual((resp.data['report']['total'],
                          resp.data['report']['matched'],
                          resp.data['report']['not_found']), (2, 2, 0))
        self.assertEqual(models.ReconciliationRun.objects.count(), 1)
        self.assertEqual(self._latest(self.rec_a).match_result,
                         models.MatchResult.MATCHED)
        self.assertEqual(self._latest(self.rec_a2).match_result,
                         models.MatchResult.MATCHED)
        # Insurer B is outside the pinned slice - not touched.
        self.assertEqual(self.rec_b.reconciliations.count(), 0)

    def test_one_file_at_a_time_is_what_broke(self):
        """The CONTROL: the same two files as two single uploads leave the
        first file's record NOT_FOUND - the reason this change exists."""
        self._post(upload('week1.xlsx', stmt('POL-A1', 10000, 2500)))
        self._post(upload('week2.xlsx', stmt('POL-A2', 4000, 1000)))
        self.assertEqual(self._latest(self.rec_a).match_result,
                         models.MatchResult.NOT_FOUND)

    def test_several_files_need_a_pinned_layout(self):
        files = [upload('a.xlsx', stmt('POL-A1', 10000, 2500)),
                 upload('b.xlsx', stmt('POL-A2', 4000, 1000))]
        resp = self._post(files, mapping='')
        self.assertEqual(resp.status_code, 400)
        self.assertIn('insurer layout', resp.data['detail'])
        unpinned = models.MisColumnMapping.objects.create(
            name='unpinned', column_map=dict(self.map_a.column_map))
        resp = self._post([upload('a.xlsx', stmt('POL-A1', 10000, 2500)),
                           upload('b.xlsx', stmt('POL-A2', 4000, 1000))],
                          mapping=unpinned.name)
        self.assertEqual(resp.status_code, 400)
        self.assertFalse(models.ReconciliationRun.objects.exists())

    def test_sheet_or_header_options_are_refused_with_several_files(self):
        for extra in ({'sheet_name': 'Sheet9'}, {'header_row_index': '2'}):
            resp = self._post([upload('a.xlsx', stmt('POL-A1', 10000, 2500)),
                               upload('b.xlsx', stmt('POL-A2', 4000, 1000))],
                              **extra)
            self.assertEqual(resp.status_code, 400, extra)
            self.assertIn('apply to one file', resp.data['detail'])
        self.assertFalse(models.ReconciliationRun.objects.exists())

    def test_one_file_still_takes_the_single_path(self):
        resp = self._post(upload('only.xlsx', stmt('POL-A1', 10000, 2500)))
        self.assertEqual(resp.status_code, 201)
        self.assertEqual(resp.data['original_filename'], 'only.xlsx')
        self.assertEqual(resp.data['report']['matched'], 1)
