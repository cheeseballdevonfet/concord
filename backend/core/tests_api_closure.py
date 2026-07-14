"""U-3 (unblocked omnibus sprint): the Business Closure screen's two new
read endpoints - the ingestion batch LIST (only detail-by-pk existed) and
the SourceTemplate list (serializer existed, unrouted). Both read-only,
behind the IsAuthenticated default. Fixtures are SYNTHETIC.
"""
from datetime import date

from rest_framework.test import APITestCase

from core import models
from core.tests_ingestion import make_template


class BatchListApiTests(APITestCase):

    def setUp(self):
        self.user = models.User.objects.create_user('ops', password='x')
        self.client.force_authenticate(self.user)
        self.template = make_template(name='List T')
        self.b_may = models.IngestionBatch.objects.create(
            cycle_month=date(2026, 5, 1), source=models.PolicySource.UPLOAD,
            source_template=self.template,
            status=models.IngestionBatchStatus.CONSOLIDATED)
        self.b_jul_1 = models.IngestionBatch.objects.create(
            cycle_month=date(2026, 7, 1), source=models.PolicySource.UPLOAD,
            source_template=self.template)
        self.b_jul_2 = models.IngestionBatch.objects.create(
            cycle_month=date(2026, 7, 1), source=models.PolicySource.UPLOAD,
            source_template=self.template,
            status=models.IngestionBatchStatus.VALIDATED)

    def test_requires_auth(self):
        self.client.force_authenticate(None)
        resp = self.client.get('/api/ingestion/batches/')
        self.assertIn(resp.status_code, (401, 403))

    def test_cycle_scoped_newest_first(self):
        resp = self.client.get('/api/ingestion/batches/?cycle=2026-07')
        self.assertEqual(resp.status_code, 200)
        ids = [b['id'] for b in resp.data]
        self.assertEqual(ids, [self.b_jul_2.id, self.b_jul_1.id])
        # Counts are derived live (empty batch -> zeros, never fabricated).
        self.assertEqual(resp.data[0]['counts']['total'], 0)

    def test_unscoped_returns_all(self):
        resp = self.client.get('/api/ingestion/batches/')
        self.assertEqual(len(resp.data), 3)

    def test_bad_cycle_returns_empty_not_everything(self):
        resp = self.client.get('/api/ingestion/batches/?cycle=garbage')
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data, [])


class TemplateListApiTests(APITestCase):

    def setUp(self):
        self.user = models.User.objects.create_user('ops', password='x')
        self.client.force_authenticate(self.user)
        make_template(name='B Template')
        make_template(name='A Template')
        make_template(name='Retired Template', is_active=False)

    def test_requires_auth(self):
        self.client.force_authenticate(None)
        resp = self.client.get('/api/ingestion/templates/')
        self.assertIn(resp.status_code, (401, 403))

    def test_active_templates_ordered_by_name(self):
        resp = self.client.get('/api/ingestion/templates/')
        self.assertEqual(resp.status_code, 200)
        names = [t['name'] for t in resp.data]
        self.assertEqual(names, ['A Template', 'B Template'])
        self.assertIn('column_map', resp.data[0])
