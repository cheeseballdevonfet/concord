"""M1/M2 HTTP surface tests (Sprint 2). Runs in the preship behavior gate.

Proves the DRF endpoints marshal to the services correctly and stay behind
the IsAuthenticated default. Uploads a SYNTHETIC in-memory workbook; no
client data.
"""
from datetime import date
from decimal import Decimal

from django.core.files.uploadedfile import SimpleUploadedFile
from rest_framework.test import APITestCase

from core import models
from core.tests_ingestion import (STD_MAP, build_xlsx, row, seed_insurer,
                                   seed_partner)

XLSX_CT = ('application/vnd.openxmlformats-officedocument.'
           'spreadsheetml.sheet')


class IngestionApiTests(APITestCase):
    def setUp(self):
        self.user = models.User.objects.create_user('ops', password='x')
        self.client.force_authenticate(self.user)
        seed_insurer()
        seed_partner()
        self.template = models.SourceTemplate.objects.create(
            name='API T', source=models.PolicySource.UPLOAD,
            header_row_index=0, column_map=STD_MAP)

    def _upload(self, data_rows):
        buf = build_xlsx(data_rows)
        f = SimpleUploadedFile('u.xlsx', buf.getvalue(), content_type=XLSX_CT)
        return self.client.post('/api/ingestion/upload/', {
            'file': f, 'template': self.template.name,
            'cycle_month': '2026-05'}, format='multipart')

    def test_requires_auth(self):
        self.client.force_authenticate(None)
        resp = self.client.post('/api/ingestion/upload/', {}, format='multipart')
        self.assertIn(resp.status_code, (401, 403))

    def test_upload_stages_and_reports_counts(self):
        resp = self._upload([row(policy_no='A'),
                             row(policy_no='', partner='Bright Referrals')])
        self.assertEqual(resp.status_code, 201)
        self.assertEqual(resp.data['counts']['VALID'], 1)
        self.assertEqual(resp.data['counts']['ERROR'], 1)
        self.assertEqual(resp.data['status'],
                         models.IngestionBatchStatus.VALIDATED)

    def test_missing_file_is_400(self):
        resp = self.client.post('/api/ingestion/upload/', {
            'template': self.template.name, 'cycle_month': '2026-05'},
            format='multipart')
        self.assertEqual(resp.status_code, 400)

    def test_detail_then_consolidate(self):
        up = self._upload([row(policy_no='A')])
        bid = up.data['id']
        detail = self.client.get('/api/ingestion/batches/%d/' % bid)
        self.assertEqual(detail.status_code, 200)
        self.assertEqual(len(detail.data['rows']), 1)
        cons = self.client.post(
            '/api/ingestion/batches/%d/consolidate/' % bid)
        self.assertEqual(cons.status_code, 200)
        self.assertEqual(cons.data['consolidated'], 1)
        self.assertEqual(models.Policy.objects.count(), 1)


class GridApiTests(APITestCase):
    def setUp(self):
        # Grid upload is a money-steering config write (grids.GRID_UPLOAD_ROLES);
        # the uploader must be Finance/Admin. The list/resolve reads are ungated.
        self.user = models.User.objects.create_user(
            'fin', password='x', role=models.Role.FINANCE)
        self.client.force_authenticate(self.user)
        self.insurer = seed_insurer()
        self.partner = seed_partner()

    def test_grid_upload_and_list(self):
        resp = self.client.post('/api/grids/upload/', {
            'effective_month': '2026-05',
            'cells': [dict(product='Health', segment='Retail',
                           insurer='Acme General Insurance Ltd',
                           partner_type='Type 1', sum_insured_band='',
                           rate='15')]}, format='json')
        self.assertEqual(resp.status_code, 201)
        self.assertEqual(resp.data['inserted'], 1)
        lst = self.client.get('/api/grids/')
        self.assertEqual(lst.status_code, 200)
        self.assertEqual(len(lst.data), 1)

    def test_grid_upload_rejects_unknown_insurer(self):
        resp = self.client.post('/api/grids/upload/', {
            'effective_month': '2026-05',
            'cells': [dict(product='Health', segment='Retail',
                           insurer='Nope Ins', partner_type='Type 1',
                           rate='15')]}, format='json')
        self.assertEqual(resp.status_code, 201)
        self.assertEqual(resp.data['inserted'], 0)
        self.assertEqual(len(resp.data['rejected']), 1)

    def test_resolve_preview_endpoint(self):
        models.RateGrid.objects.create(
            product=models.ProductLine.HEALTH, segment='Retail',
            insurer=self.insurer.canonical_name,
            partner_type=models.PartnerType.TYPE_1, rate=Decimal('15.0000'),
            effective_month=date(2026, 5, 1))
        policy = models.Policy.objects.create(
            policy_no='RP1', partner=self.partner,
            product=models.ProductLine.HEALTH, segment='Retail',
            insurer=self.insurer.canonical_name,
            net_premium=Decimal('10000.00'), issue_date=date(2026, 5, 15),
            source=models.PolicySource.UPLOAD)
        resp = self.client.get('/api/grids/resolve/?policy=%d' % policy.id)
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data['status'], 'RESOLVED')


class GridUploadGateTests(APITestCase):
    """A grid upload writes the RateGrid rows the engine resolves on the money
    path, so it is Finance/Admin only and DENY-BEFORE-WRITE - a wrong role is a
    LOUD 403 and NO RateGrid row is written. Mirrors the calc-config gate."""

    def setUp(self):
        seed_insurer()
        self.viewer = models.User.objects.create_user(
            'viewer', password='x', role=models.Role.VIEWER)
        self.ops = models.User.objects.create_user(
            'ops', password='x', role=models.Role.OPERATIONS)
        self.fin = models.User.objects.create_user(
            'fin', password='x', role=models.Role.FINANCE)
        self.admin = models.User.objects.create_user(
            'admin', password='x', role=models.Role.ADMIN)

    def _post(self, rate='15'):
        return self.client.post('/api/grids/upload/', {
            'effective_month': '2026-05',
            'cells': [dict(product='Health', segment='Retail',
                           insurer='Acme General Insurance Ltd',
                           partner_type='Type 1', sum_insured_band='',
                           rate=rate)]}, format='json')

    def test_anonymous_denied_no_write(self):
        resp = self._post()
        self.assertIn(resp.status_code, (401, 403))
        self.assertEqual(models.RateGrid.objects.count(), 0)

    def test_viewer_and_operations_denied_before_write(self):
        for user in (self.viewer, self.ops):
            self.client.force_authenticate(user)
            resp = self._post()
            self.assertEqual(resp.status_code, 403, user.role)
        # Deny BEFORE write: not a single RateGrid row was created.
        self.assertEqual(models.RateGrid.objects.count(), 0)

    def test_finance_and_admin_allowed(self):
        self.client.force_authenticate(self.fin)
        self.assertEqual(self._post(rate='15').status_code, 201)
        self.client.force_authenticate(self.admin)
        self.assertEqual(self._post(rate='16').status_code, 201)
        self.assertTrue(models.RateGrid.objects.filter(is_archived=False).exists())
