"""STMT-TRACKER-1: which insurers' statements are in, month by month.

Each cell is derived on read (statement_tracker.tracker): UPLOADED when a
statement row for the insurer and month was read; PENDING when the insurer
has consolidated policies that month and none was read (a no-statement
record is a line under Pending, not a state); UNKNOWN when the month's
policy file is uploaded but not consolidated; NONE otherwise.

Fixtures are SYNTHETIC.
"""
from datetime import date

from rest_framework.test import APITestCase

from core import models, recon, statement_tracker
from core.tests_recon import make_calc_record, make_insurer, make_partner, make_policy
from core.tests_recon_scope import stmt

JUL, AUG, SEP = date(2026, 7, 1), date(2026, 8, 1), date(2026, 9, 1)
S = models.StatementTrackerState


def batch(month, status=models.IngestionBatchStatus.CONSOLIDATED):
    return models.IngestionBatch.objects.create(
        cycle_month=month, source=models.PolicySource.UPLOAD, status=status)


def layout(insurer, name):
    return models.MisColumnMapping.objects.create(
        name=name, insurer=insurer,
        column_map={'policy_no': 'Policy Number', 'premium': 'Premium',
                    'incoming_commission': 'Incoming Commission'})


def cell(data, insurer, month):
    row = next(r for r in data['insurers'] if r['id'] == insurer.pk)
    return next(c for c in row['cells'] if c['month'] == month)


class TrackerStatesTests(APITestCase):

    def setUp(self):
        self.partner = make_partner()
        self.acme = make_insurer('Acme General Insurance Ltd')
        self.beta = make_insurer('Beta Assurance Company Ltd')
        self.gamma = make_insurer('Gamma Health Insurance Ltd')
        self.map_acme = layout(self.acme, 'acme-layout')
        self.user = models.User.objects.create_user(
            'ops-trk', password='x', role=models.Role.OPERATIONS)
        b = batch(SEP)
        self.rec_a = make_calc_record(make_policy(
            self.partner, self.acme, policy_no='A-1', batch=b))
        self.rec_b = make_calc_record(make_policy(
            self.partner, self.beta, policy_no='B-1', batch=b))
        make_calc_record(make_policy(
            self.partner, self.beta, policy_no='B-2', batch=b))

    def _read(self, files, cycle=SEP):
        run = models.ReconciliationRun.objects.create(
            cycle_month=cycle, original_filename='; '.join(f for f, _d in files),
            uploaded_by=self.user)
        recon.reconcile_statement_sources(
            run, [(f, d, self.map_acme) for f, d in files],
            recon.scope_for_run(cycle, self.map_acme))
        return run

    def test_a_read_statement_is_uploaded_with_its_counts(self):
        run = self._read([('acme w1.xlsx', stmt('A-1', 10000, 2500)),
                          ('acme w2.xlsx', stmt('X-9', 500, 50))])
        c = cell(statement_tracker.tracker(SEP), self.acme, '2026-09')
        self.assertEqual(c['state'], S.UPLOADED)
        self.assertEqual((c['files'], c['rows_read'], c['rows_matched']),
                         (2, 2, 1))
        self.assertEqual(c['last_run_id'], run.pk)
        self.assertEqual(c['last_upload_by'], 'ops-trk')
        self.assertEqual(c['policies'], 1)

    def test_the_same_file_uploaded_again_is_one_file_and_the_latest_stands(self):
        self._read([('acme.xlsx', stmt('X-9', 500, 50))])
        last = self._read([('acme.xlsx', stmt('A-1', 10000, 2500))])
        c = cell(statement_tracker.tracker(SEP), self.acme, '2026-09')
        self.assertEqual((c['files'], c['rows_read'], c['rows_matched']), (1, 1, 1))
        self.assertEqual(c['last_run_id'], last.pk)

    def test_policies_and_no_statement_read_is_pending(self):
        c = cell(statement_tracker.tracker(SEP), self.beta, '2026-09')
        self.assertEqual(c['state'], S.PENDING)
        self.assertEqual(c['policies'], 2)
        self.assertIsNone(c['no_statement'])

    def test_a_no_statement_record_is_a_line_under_pending(self):
        recon.record_no_statement(SEP, self.beta, self.user,
                                  'chased the insurer, no reply')
        c = cell(statement_tracker.tracker(SEP), self.beta, '2026-09')
        self.assertEqual(c['state'], S.PENDING)
        self.assertEqual(c['no_statement']['note'],
                         'chased the insurer, no reply')
        self.assertEqual(c['no_statement']['held'], 2)
        self.assertEqual(c['no_statement']['by'], 'ops-trk')

    def test_a_statement_read_after_a_no_statement_record_is_uploaded(self):
        recon.record_no_statement(SEP, self.acme, self.user, 'not yet')
        self._read([('acme.xlsx', stmt('A-1', 10000, 2500))])
        c = cell(statement_tracker.tracker(SEP), self.acme, '2026-09')
        self.assertEqual(c['state'], S.UPLOADED)
        self.assertIsNone(c['no_statement'])

    def test_no_policy_and_no_statement_is_none(self):
        # Gamma has a policy in August only.
        make_calc_record(make_policy(self.partner, self.gamma,
                                     policy_no='G-1', batch=batch(AUG)))
        data = statement_tracker.tracker(SEP)
        self.assertEqual(cell(data, self.gamma, '2026-09')['state'], S.NONE)
        self.assertEqual(cell(data, self.gamma, '2026-08')['state'], S.PENDING)

    def test_an_unconsolidated_month_is_not_known(self):
        batch(SEP.replace(month=10), status=models.IngestionBatchStatus.VALIDATED)
        data = statement_tracker.tracker(date(2026, 10, 1))
        c = cell(data, self.beta, '2026-10')
        self.assertEqual(c['state'], S.UNKNOWN)
        self.assertIsNone(c['policies'])
        self.assertFalse(data['months'][-1]['consolidated'])

    def test_a_failed_upload_alone_does_not_make_a_month_unknown(self):
        batch(SEP.replace(month=10), status=models.IngestionBatchStatus.FAILED)
        data = statement_tracker.tracker(date(2026, 10, 1))
        self.assertEqual(cell(data, self.beta, '2026-10')['state'], S.NONE)
        self.assertTrue(data['months'][-1]['consolidated'])

    def test_columns_start_at_the_first_month_with_data(self):
        batch(JUL)
        data = statement_tracker.tracker(SEP)
        self.assertEqual([m['month'] for m in data['months']],
                         ['2026-07', '2026-08', '2026-09'])
        data = statement_tracker.tracker(date(2027, 3, 1))
        self.assertEqual(len(data['months']), 6)
        self.assertEqual(data['months'][-1]['month'], '2027-03')

    def test_month_counts_layouts_and_others(self):
        self._read([('acme.xlsx', stmt('A-1', 10000, 2500))])
        make_insurer('Delta Insurance Ltd')    # no policy, no statement
        data = statement_tracker.tracker(SEP)
        sep = data['months'][-1]
        self.assertEqual((sep['uploaded'], sep['pending']), (1, 1))
        rows = {r['name']: r for r in data['insurers']}
        self.assertEqual(rows['Acme General Insurance Ltd']['layout'],
                         'acme-layout')
        self.assertIsNone(rows['Beta Assurance Company Ltd']['layout'])
        self.assertNotIn('Delta Insurance Ltd', rows)
        self.assertEqual(data['others'], 2)    # Gamma and Delta


class TrackerRouteTests(APITestCase):

    def test_viewer_reads_and_cannot_upload(self):
        self.client.force_authenticate(models.User.objects.create_user(
            'v-trk', password='x', role=models.Role.VIEWER))
        resp = self.client.get('/api/recon/statement-tracker/?month=2026-09')
        self.assertEqual(resp.status_code, 200)
        self.assertFalse(resp.data['can_upload'])

    def test_operations_can_upload(self):
        self.client.force_authenticate(models.User.objects.create_user(
            'o-trk', password='x', role=models.Role.OPERATIONS))
        resp = self.client.get('/api/recon/statement-tracker/?month=2026-09')
        self.assertTrue(resp.data['can_upload'])

    def test_a_bad_month_is_a_400(self):
        self.client.force_authenticate(models.User.objects.create_user(
            'o2-trk', password='x', role=models.Role.OPERATIONS))
        for q in ('', '?month=Sept', '?month=2026-09&months=x'):
            self.assertEqual(
                self.client.get('/api/recon/statement-tracker/' + q)
                .status_code, 400, q)
