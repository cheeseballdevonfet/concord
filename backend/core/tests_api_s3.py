"""M4 reconciliation HTTP surface tests (Sprint 3). Runs in the preship gate.

Proves the DRF recon endpoints marshal to the recon service correctly, stay
behind the IsAuthenticated default, and surface the hold queue + release. Uses
SYNTHETIC in-memory MIS workbooks; no client data.
"""
from datetime import date

from django.core.files.uploadedfile import SimpleUploadedFile
from rest_framework.test import APITestCase

from core import models
from core.tests_recon import (build_mis_xlsx, make_calc_record, make_insurer,
                              make_partner, make_policy)

XLSX_CT = ('application/vnd.openxmlformats-officedocument.'
           'spreadsheetml.sheet')


class ReconApiTests(APITestCase):
    def setUp(self):
        self.user = models.User.objects.create_user(
            'finance', password='x', role=models.Role.FINANCE)
        self.client.force_authenticate(self.user)
        self.ins = make_insurer()
        self.partner = make_partner()
        # A policy ingested FOR the July cycle so it is in the run's scope.
        self.batch = models.IngestionBatch.objects.create(
            cycle_month=date(2026, 7, 1), source=models.PolicySource.UPLOAD)
        self.pol = make_policy(self.partner, self.ins, policy_no='POL-1',
                               net_premium='10000.00', batch=self.batch)
        self.rec = make_calc_record(self.pol, net_payable='1960.00')

    def _upload(self, rows, cycle='2026-07'):
        buf = build_mis_xlsx(rows)
        f = SimpleUploadedFile('mis.xlsx', buf.getvalue(),
                               content_type=XLSX_CT)
        return self.client.post('/api/recon/upload/', {
            'file': f, 'cycle_month': cycle}, format='multipart')

    def test_requires_auth(self):
        self.client.force_authenticate(None)
        resp = self.client.post('/api/recon/upload/', {}, format='multipart')
        self.assertIn(resp.status_code, (401, 403))

    def test_upload_reconciles_and_reports(self):
        resp = self._upload([('POL-1', self.ins.canonical_name, 10000, 2500)])
        self.assertEqual(resp.status_code, 201)
        self.assertEqual(resp.data['status'],
                         models.ReconciliationRunStatus.RECONCILED)
        self.assertEqual(resp.data['report']['matched'], 1)
        self.assertEqual(resp.data['item_counts']['MATCHED'], 1)

    def test_missing_file_is_400(self):
        resp = self.client.post('/api/recon/upload/', {'cycle_month': '2026-07'},
                                format='multipart')
        self.assertEqual(resp.status_code, 400)

    def test_missing_cycle_is_400(self):
        buf = build_mis_xlsx([('POL-1', self.ins.canonical_name, 10000, 2500)])
        f = SimpleUploadedFile('mis.xlsx', buf.getvalue(),
                               content_type=XLSX_CT)
        resp = self.client.post('/api/recon/upload/', {'file': f},
                                format='multipart')
        self.assertEqual(resp.status_code, 400)

    def test_unparseable_file_is_400_and_run_failed(self):
        f = SimpleUploadedFile('mis.xlsx', b'not a workbook',
                               content_type=XLSX_CT)
        resp = self.client.post('/api/recon/upload/', {
            'file': f, 'cycle_month': '2026-07'}, format='multipart')
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(resp.data['run']['status'],
                         models.ReconciliationRunStatus.FAILED)

    def test_run_detail_lists_rows_and_items(self):
        up = self._upload([('POL-1', self.ins.canonical_name, 10000, 2500)])
        rid = up.data['id']
        detail = self.client.get('/api/recon/runs/%d/' % rid)
        self.assertEqual(detail.status_code, 200)
        self.assertEqual(len(detail.data['mis_rows']), 1)
        self.assertEqual(len(detail.data['items']), 1)
        self.assertEqual(detail.data['items'][0]['policy_no'], 'POL-1')
        self.assertEqual(detail.data['items'][0]['outgoing_basis'],
                         'net_payable')

    def test_run_list(self):
        self._upload([('POL-1', self.ins.canonical_name, 10000, 2500)])
        resp = self.client.get('/api/recon/runs/')
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(len(resp.data), 1)

    def test_run_list_cycle_filter(self):
        # A July run + an August run; ?cycle= returns only the matching cycle's
        # runs (the screen fetches the active cycle's latest run).
        self._upload([('POL-1', self.ins.canonical_name, 10000, 2500)],
                     cycle='2026-07')
        self._upload([('POL-1', self.ins.canonical_name, 10000, 2500)],
                     cycle='2026-08')

        jul = self.client.get('/api/recon/runs/?cycle=2026-07')
        self.assertEqual(jul.status_code, 200)
        self.assertEqual(len(jul.data), 1)
        self.assertEqual(jul.data[0]['cycle_month'], '2026-07-01')

        aug = self.client.get('/api/recon/runs/?cycle=2026-08')
        self.assertEqual(len(aug.data), 1)
        self.assertEqual(aug.data[0]['cycle_month'], '2026-08-01')

        # An empty cycle -> empty; a present-but-unparseable cycle -> empty too
        # (a filter was intended; never silently return every cycle's runs).
        self.assertEqual(len(self.client.get(
            '/api/recon/runs/?cycle=2026-01').data), 0)
        self.assertEqual(len(self.client.get(
            '/api/recon/runs/?cycle=nonsense').data), 0)

        # Unfiltered still lists both runs (newest first).
        allruns = self.client.get('/api/recon/runs/')
        self.assertEqual(len(allruns.data), 2)

    def test_hold_queue_then_release(self):
        # A MIS with no matching row -> the policy is NOT_FOUND -> held.
        up = self._upload([('OTHER', self.ins.canonical_name, 10000, 2500)])
        self.assertEqual(up.data['report']['on_hold'], 1)

        holds = self.client.get('/api/recon/holds/')
        self.assertEqual(holds.status_code, 200)
        self.assertEqual(len(holds.data), 1)
        item_id = holds.data[0]['id']
        self.assertEqual(holds.data[0]['match_result'],
                         models.MatchResult.NOT_FOUND)

        rel = self.client.post('/api/recon/items/%d/release/' % item_id,
                               {'note': 'ok to pay'}, format='json')
        self.assertEqual(rel.status_code, 200)
        self.assertEqual(rel.data['hold_state'], models.HoldState.RELEASED)
        self.assertEqual(rel.data['released_by'], 'finance')
        # No longer in the queue.
        self.assertEqual(len(self.client.get('/api/recon/holds/').data), 0)

    def test_release_non_open_is_400(self):
        up = self._upload([('OTHER', self.ins.canonical_name, 10000, 2500)])
        item_id = self.client.get('/api/recon/holds/').data[0]['id']
        self.client.post('/api/recon/items/%d/release/' % item_id,
                         {}, format='json')
        again = self.client.post('/api/recon/items/%d/release/' % item_id,
                                 {}, format='json')
        self.assertEqual(again.status_code, 400)

    def test_release_missing_item_is_404(self):
        resp = self.client.post('/api/recon/items/99999/release/', {},
                                format='json')
        self.assertEqual(resp.status_code, 404)

    # -- release RBAC: Finance / Admin only (session 17) ------------------

    def _held_item_id(self):
        self._upload([('OTHER', self.ins.canonical_name, 10000, 2500)])
        return self.client.get('/api/recon/holds/').data[0]['id']

    def test_release_denied_for_operations(self):
        # Operations imports the MIS but may NOT release the holds it creates
        # (segregation of duties) - a LOUD 403, and the item stays held.
        item_id = self._held_item_id()
        ops = models.User.objects.create_user(
            'ops', password='x', role=models.Role.OPERATIONS)
        self.client.force_authenticate(ops)
        resp = self.client.post('/api/recon/items/%d/release/' % item_id,
                                {'note': 'pay it'}, format='json')
        self.assertEqual(resp.status_code, 403)
        self.client.force_authenticate(self.user)
        self.assertEqual(len(self.client.get('/api/recon/holds/').data), 1)

    def test_release_denied_for_viewer(self):
        item_id = self._held_item_id()
        viewer = models.User.objects.create_user(
            'viewer', password='x', role=models.Role.VIEWER)
        self.client.force_authenticate(viewer)
        resp = self.client.post('/api/recon/items/%d/release/' % item_id,
                                {}, format='json')
        self.assertEqual(resp.status_code, 403)

    def test_release_allowed_for_admin(self):
        item_id = self._held_item_id()
        admin = models.User.objects.create_user(
            'admin', password='x', role=models.Role.ADMIN)
        self.client.force_authenticate(admin)
        resp = self.client.post('/api/recon/items/%d/release/' % item_id,
                                {'note': 'ok to pay'}, format='json')
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data['hold_state'], models.HoldState.RELEASED)
        self.assertEqual(resp.data['released_by'], 'admin')

    def test_release_denied_before_lookup_for_missing_item(self):
        # Deny-by-default: a non-authorised role probing a missing id gets 403,
        # not a 404 that would leak existence.
        viewer = models.User.objects.create_user(
            'viewer2', password='x', role=models.Role.VIEWER)
        self.client.force_authenticate(viewer)
        resp = self.client.post('/api/recon/items/99999/release/', {},
                                format='json')
        self.assertEqual(resp.status_code, 403)
