"""U-5 (omnibus): Partners READ API tests.

The partner master directory + alias mappings + effective-dated slab
provenance (spec screen 10). Read-only: no money, no rating, engine untouched.
Behind the IsAuthenticated default. SYNTHETIC fixtures only.
"""
from datetime import date

from rest_framework.test import APITestCase

from core import models, partner_slabs


def _partner(name, **kw):
    defaults = dict(partner_type=models.PartnerType.TYPE_1,
                    gst_registered=True,
                    tds_basis=models.TdsBasis.ORGANISATION)
    defaults.update(kw)
    return models.Partner.objects.create(name=name, **defaults)


class PartnerReadApiTests(APITestCase):

    def setUp(self):
        self.user = models.User.objects.create_user('ops', password='x')
        self.client.force_authenticate(self.user)
        self.slab = models.PartnerSlab.objects.create(
            code='TYPE_1', label='Type 1 (current)', is_active=True)

        self.mmpl = _partner('MMPL', partner_code='P0001',
                             gst_registered=True,
                             tds_basis=models.TdsBasis.ORGANISATION)
        models.PartnerAlias.objects.create(
            partner=self.mmpl, raw_name='MMPL - Naman Pansari')
        models.PartnerAlias.objects.create(
            partner=self.mmpl, raw_name='M M P L')
        partner_slabs.assign_slab(self.mmpl, self.slab, date(2026, 7, 1),
                                  actor=self.user, note='synthetic')

        # A second partner with NO slab (no assignment, no legacy FK) - its
        # resolution must surface the exact reason, never a borrowed slab.
        self.bright = _partner('Bright Referrals', partner_code=None,
                               gst_registered=False,
                               tds_basis=models.TdsBasis.INDIVIDUAL)

    def test_list_shape_and_counts(self):
        resp = self.client.get('/api/partners/')
        self.assertEqual(resp.status_code, 200)
        by_name = {p['name']: p for p in resp.data}
        self.assertIn('MMPL', by_name)
        mmpl = by_name['MMPL']
        self.assertEqual(mmpl['partner_code'], 'P0001')
        self.assertEqual(mmpl['alias_count'], 2)
        self.assertEqual(mmpl['current_slab'], 'TYPE_1')
        self.assertEqual(mmpl['tds_basis_label'], 'Organisation')
        # The unassigned partner shows no current slab (honest null, not a guess)
        self.assertIsNone(by_name['Bright Referrals']['current_slab'])

    def test_search_by_name_code_and_alias(self):
        # by name
        r = self.client.get('/api/partners/?q=bright')
        self.assertEqual([p['name'] for p in r.data], ['Bright Referrals'])
        # by partner_code
        r = self.client.get('/api/partners/?q=P0001')
        self.assertEqual([p['name'] for p in r.data], ['MMPL'])
        # by alias raw spelling -> resolves to the canonical owner, no dupes
        r = self.client.get('/api/partners/?q=Naman')
        self.assertEqual([p['name'] for p in r.data], ['MMPL'])

    def test_detail_carries_aliases_and_slab_provenance(self):
        resp = self.client.get('/api/partners/%d/' % self.mmpl.id)
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(
            sorted(a['raw_name'] for a in resp.data['aliases']),
            ['M M P L', 'MMPL - Naman Pansari'])
        self.assertEqual(len(resp.data['slab_assignments']), 1)
        res = resp.data['slab_resolution']
        self.assertEqual(res['slab_code'], 'TYPE_1')
        self.assertEqual(res['source'], partner_slabs.SOURCE_ASSIGNMENT)
        self.assertEqual(res['reason'], '')

    def test_detail_unresolved_slab_surfaces_reason(self):
        resp = self.client.get('/api/partners/%d/' % self.bright.id)
        res = resp.data['slab_resolution']
        self.assertIsNone(res['slab_code'])
        self.assertTrue(res['reason'])  # exact why, never a borrowed slab

    def test_detail_404_for_missing(self):
        resp = self.client.get('/api/partners/999999/')
        self.assertEqual(resp.status_code, 404)

    def test_requires_auth(self):
        self.client.force_authenticate(None)
        self.assertIn(self.client.get('/api/partners/').status_code, (401, 403))
