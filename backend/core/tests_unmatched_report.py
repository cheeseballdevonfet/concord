"""UNMATCHED-STMT-REPORT-1 (Pooja, mail 2026-10-30, item 6): a downloadable
report of every statement row of the month that no Concord record took.

Before this, a statement's unmatched rows were on screen one upload at a
time only. The report lists them for the whole month with the insurer's
figures, the same result and reason the upload drawer shows, and where the
policy number sits in Concord (another month, or a file not loaded yet).

Fixtures are SYNTHETIC.
"""
from datetime import date, datetime, timezone as dt_tz

from rest_framework.test import APITestCase

from core import models, recon, reports, reports_export
from core.tests_recon import build_mis_xlsx, make_calc_record, make_policy
from core.tests_recon_scope import JUL, stmt, two_insurer_book

AUG = date(2026, 8, 1)


class UnmatchedReportTests(APITestCase):

    def setUp(self):
        (self.ins_a, self.ins_b, self.rec_a, self.rec_b,
         self.map_a, self.map_b) = two_insurer_book()

    def _upload(self, mapping, data, month=JUL):
        run = models.ReconciliationRun.objects.create(cycle_month=month,
                                                      original_filename='stmt.xlsx')
        recon.reconcile_workbook(run, data, recon.scope_for_run(month, mapping),
                                 mapping=mapping)
        return run

    def _rows(self, filters=None):
        body = reports.build_report(reports.UNMATCHED_STATEMENT, JUL, filters)
        return {r['cells']['policy_no']: r for r in body['rows']}

    def _two_rows(self, rows):
        return build_mis_xlsx(rows, headers=('Policy Number', 'Premium',
                                             'Incoming Commission'))

    def test_an_unmatched_row_is_listed_with_its_figures_and_reason(self):
        self._upload(self.map_a, self._two_rows([
            ('POL-A1', '10000.00', '2500.00'), ('POL-X9', '7000.00', '900.00')]))
        rows = self._rows()
        self.assertEqual(set(rows), {'POL-X9'})        # the matched one is not listed
        c = rows['POL-X9']['cells']
        self.assertEqual(c['insurer'], 'Acme General Insurance Ltd')
        self.assertEqual((c['premium'], c['commission']), ('7000.00', '900.00'))
        self.assertEqual(c['result'], 'No record matched')
        self.assertEqual(c['where'], 'Not in Concord.')
        self.assertIn('POL-X9', c['reason'])
        self.assertEqual(c['row'], 3)

    def test_the_upload_date_is_the_india_date(self):
        # UPLOAD-TIME-UTC-1: 20:00 UTC on 20 Nov is 01:30 on 21 Nov in India.
        run = self._upload(self.map_a, self._two_rows([('POL-X9', '7000.00', '900.00')]))
        models.ReconciliationRun.objects.filter(pk=run.pk).update(
            created_at=datetime(2026, 11, 20, 20, 0, tzinfo=dt_tz.utc))
        self.assertEqual(self._rows()['POL-X9']['cells']['uploaded'], '2026-11-21')

    def test_it_says_when_the_policy_is_in_concord_under_another_month(self):
        aug = models.IngestionBatch.objects.create(
            cycle_month=AUG, source=models.PolicySource.UPLOAD)
        pol = make_policy(self.rec_a.policy.partner, self.ins_a, policy_no='POL-Z1',
                          batch=aug, issue_date=date(2026, 8, 3))
        rec = make_calc_record(pol)
        self._upload(self.map_a, self._two_rows([('POL-Z1', '5000.00', '600.00')]))
        row = self._rows()['POL-Z1']
        self.assertTrue(row['cells']['where'].startswith('In Concord: Aug 2026'))
        self.assertIn('Calculated', row['cells']['where'])
        self.assertEqual(row['record_id'], rec.pk)    # the row opens that record

    def test_it_says_when_the_policy_is_only_in_a_file_not_loaded(self):
        batch = models.IngestionBatch.objects.create(
            cycle_month=JUL, source=models.PolicySource.UPLOAD)
        models.IngestionRow.objects.create(
            batch=batch, source_row_number=5, status=models.IngestionRowStatus.HELD,
            policy_no='POL-H7', reason='Unresolved partner')
        self._upload(self.map_a, self._two_rows([('POL-H7', '5000.00', '600.00')]))
        self.assertEqual(self._rows()['POL-H7']['cells']['where'],
                         'In the Jul 2026 policy file, not loaded yet - held: '
                         'Unresolved partner')

    def test_a_later_upload_that_matches_it_removes_it(self):
        self._upload(self.map_a, self._two_rows([('POL-A1', '1.00', '1.00')]))
        models.ReconciliationItem.objects.all().delete()
        self._upload(self.map_b, stmt('POL-QQ', '5000.00', '1500.00'))
        self.assertIn('POL-QQ', self._rows())
        # the same Beta policy number arrives again in a later Beta upload,
        # now matching a record: it is no longer listed
        pol = make_policy(self.rec_b.policy.partner, self.ins_b, policy_no='POL-QQ',
                          batch=self.rec_b.policy.ingestion_batch)
        make_calc_record(pol, net_payable='100.00')
        self._upload(self.map_b, stmt('POL-QQ', '10000.00', '1500.00'))
        self.assertNotIn('POL-QQ', self._rows())

    def test_unread_rows_are_listed_and_total_lines_are_not(self):
        self._upload(self.map_a, self._two_rows([
            ('POL-U1', 'not a number', '900.00'), (None, '99999.00', '9999.00')]))
        rows = self._rows()
        self.assertEqual(rows['POL-U1']['cells']['result'], 'Could not be read')
        self.assertNotIn('', rows)

    def test_the_insurer_filter_and_another_month_stay_apart(self):
        self._upload(self.map_a, self._two_rows([('POL-X9', '7000.00', '900.00')]))
        self._upload(self.map_b, stmt('POL-Y9', '5000.00', '600.00'))
        self._upload(self.map_a, self._two_rows([('POL-AUG', '1.00', '1.00')]), month=AUG)
        self.assertEqual(set(self._rows()), {'POL-X9', 'POL-Y9'})
        self.assertEqual(set(self._rows({'insurer': 'Beta Assurance Company Ltd'})),
                         {'POL-Y9'})

    def test_it_is_a_report_tab_and_exports(self):
        self.assertIn(reports.UNMATCHED_STATEMENT, reports.REPORT_KEYS)
        self._upload(self.map_a, self._two_rows([('POL-X9', '7000.00', '900.00')]))
        payload = reports.build_report(reports.UNMATCHED_STATEMENT, JUL)
        ws = reports_export.build_report_xlsx(payload).active
        values = [c.value for row in ws.iter_rows() for c in row]
        self.assertIn('Unmatched Statement Rows', values)
        self.assertIn('POL-X9', values)
        user = models.User.objects.create_user('ops', password='x',
                                               role=models.Role.OPERATIONS)
        self.client.force_authenticate(user)
        resp = self.client.get('/api/reports/%s/?cycle=2026-07'
                               % reports.UNMATCHED_STATEMENT)
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(len(resp.data['rows']), 1)
