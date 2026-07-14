"""U-1(iv): global top-bar search - service + endpoint tests.

Read-only lookup over policy-no / partner / insurer (+ alias resolution,
the same promise M1 makes). No write, no money, no engine import. Stays
behind the IsAuthenticated default. Fixtures are SYNTHETIC.
"""
from datetime import date
from decimal import Decimal

from rest_framework.test import APITestCase

from core import models, search


def _policy(policy_no, partner, insurer, **kw):
    defaults = dict(product=models.ProductLine.HEALTH, segment='Retail',
                    net_premium=Decimal('1000.00'),
                    issue_date=date(2026, 7, 1),
                    source=models.PolicySource.UPLOAD)
    defaults.update(kw)
    return models.Policy.objects.create(
        policy_no=policy_no, partner=partner,
        insurer=insurer.canonical_name, insurer_ref=insurer, **defaults)


class SearchServiceTests(APITestCase):

    def setUp(self):
        self.user = models.User.objects.create_user('ops', password='x')
        self.client.force_authenticate(self.user)
        self.insurer = models.Insurer.objects.create(
            canonical_name='Acme General Insurance Ltd')
        models.InsurerAlias.objects.create(
            insurer=self.insurer, raw_name='ACME (Kolkata)')
        self.partner = models.Partner.objects.create(
            name='Bright Referrals',
            partner_type=models.PartnerType.TYPE_1,
            gst_registered=True,
            tds_basis=models.TdsBasis.ORGANISATION)
        models.PartnerAlias.objects.create(
            partner=self.partner, raw_name='Bright - Naman Pansari')

    def test_short_query_returns_empty(self):
        out = search.search('a')
        self.assertEqual(out['results'], [])
        self.assertFalse(out['truncated'])
        self.assertEqual(search.search('')['results'], [])
        self.assertEqual(search.search(None)['results'], [])

    def test_policy_hit_carries_record_id_when_it_exists(self):
        p = _policy('POL-778899', self.partner, self.insurer)
        rec = models.CommissionRecord.objects.create(
            policy=p, status=models.CommissionStatus.HOLD,
            hold_reason='x')
        out = search.search('778899')
        hits = [r for r in out['results'] if r['type'] == 'policy']
        self.assertEqual(len(hits), 1)
        self.assertEqual(hits[0]['record_id'], rec.id)
        self.assertEqual(hits[0]['label'], 'POL-778899')

    def test_policy_without_record_is_honest_null(self):
        _policy('POL-NOREC', self.partner, self.insurer)
        hits = [r for r in search.search('NOREC')['results']
                if r['type'] == 'policy']
        self.assertEqual(len(hits), 1)
        self.assertIsNone(hits[0]['record_id'])

    def test_partner_alias_resolves_to_canonical_owner(self):
        hits = [r for r in search.search('Naman')['results']
                if r['type'] == 'partner']
        self.assertEqual(len(hits), 1)
        self.assertEqual(hits[0]['label'], 'Bright Referrals')

    def test_insurer_alias_resolves_to_canonical(self):
        hits = [r for r in search.search('Kolkata')['results']
                if r['type'] == 'insurer']
        self.assertEqual(len(hits), 1)
        self.assertEqual(hits[0]['label'], 'Acme General Insurance Ltd')

    def test_truncation_is_loud(self):
        for i in range(search.MAX_PER_TYPE + 3):
            _policy('TRUNC-%02d' % i, self.partner, self.insurer,
                    issue_date=date(2026, 7, 1 + i))
        out = search.search('TRUNC-')
        hits = [r for r in out['results'] if r['type'] == 'policy']
        self.assertEqual(len(hits), search.MAX_PER_TYPE)
        self.assertTrue(out['truncated'])

    def test_endpoint_requires_auth(self):
        self.client.force_authenticate(None)
        resp = self.client.get('/api/search/?q=POL')
        self.assertIn(resp.status_code, (401, 403))

    def test_endpoint_shape(self):
        _policy('POL-END', self.partner, self.insurer)
        resp = self.client.get('/api/search/?q=POL-END')
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data['query'], 'POL-END')
        self.assertEqual(len(resp.data['results']), 1)
        r = resp.data['results'][0]
        self.assertEqual(r['type'], 'policy')
        self.assertIn('record_id', r)
        self.assertIn('sub', r)
