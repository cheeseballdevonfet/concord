"""IN-HOUSE-TAG-1: BeyondSure's own business reads as in-house, not held.

Pooja, WhatsApp 2026-10-26 13:53: "Tirupati should not come under held. It
should have in house tag to it." The rows still stay out of the payout
exactly as before (HELD, no partner, never consolidated - D-04, D-42); what
changes is that they no longer say "add it to the partner master", are not
listed among the names the master is missing, and are counted apart.

Fixtures are SYNTHETIC.
"""
from rest_framework.test import APITestCase

from core import ingestion, models
from core.tests_ingestion import row, seed_insurer, seed_partner, stage


class InHouseTagTests(APITestCase):

    def setUp(self):
        seed_insurer('Acme General Insurance Ltd')
        seed_partner('Bright Referrals')
        self.batch = stage([
            row('POL-1', partner='Tirupati'),
            row('POL-2', partner='RAGHAV SIBL(TIRUPATI)'),
            row('POL-3', partner='Unknown Firm'),
            row('POL-4', partner='Bright Referrals'),
            row('POL-5', partner='Tirupati', insurer='Nowhere Insurance'),
        ])

    def r(self, no):
        return self.batch.rows.get(policy_no=no)

    def test_in_house_rows_stay_held_and_say_so(self):
        t = self.r('POL-1')
        self.assertEqual(t.status, models.IngestionRowStatus.HELD)
        self.assertIsNone(t.resolved_partner)
        self.assertTrue(t.reason.startswith('In-house business (Tirupati)'))
        self.assertNotIn('partner master', t.reason)
        self.assertIn('In-house business', self.r('POL-2').reason)
        self.assertIn('Unresolved partner', self.r('POL-3').reason)

    def test_the_rollup_lists_in_house_apart_from_missing_names(self):
        u = ingestion.unresolved_masters(self.batch)
        self.assertEqual([p['name'] for p in u['partners']], ['Unknown Firm'])
        self.assertEqual(sorted((e['name'], e['rows'], e['entity']) for e in u['in_house']),
                         [('RAGHAV SIBL(TIRUPATI)', 1, 'RAGHAV SIBL(TIRUPATI)'),
                          ('Tirupati', 1, 'Tirupati')])
        self.assertEqual([i['name'] for i in u['insurers']], ['Nowhere Insurance'])

    def test_a_row_held_on_its_insurer_is_not_tagged_in_house(self):
        self.assertFalse(ingestion.is_in_house_row(self.r('POL-5')))
        self.assertTrue(ingestion.is_in_house_row(self.r('POL-1')))
        self.assertFalse(ingestion.is_in_house_row(self.r('POL-3')))
        self.assertEqual(ingestion.in_house_row_count(self.batch), 2)

    def test_recheck_and_consolidate_keep_them_out(self):
        ingestion.revalidate_batch(self.batch)
        self.assertEqual(self.r('POL-1').status, models.IngestionRowStatus.HELD)
        ingestion.consolidate_batch(self.batch)
        self.assertFalse(models.Policy.objects.filter(policy_no='POL-1').exists())
        self.assertTrue(models.Policy.objects.filter(policy_no='POL-4').exists())

    def test_the_screen_gets_the_tag_and_the_count(self):
        user = models.User.objects.create_user('ops', password='x',
                                               role=models.Role.OPERATIONS)
        self.client.force_authenticate(user)
        resp = self.client.get('/api/ingestion/batches/%d/' % self.batch.pk)
        self.assertEqual(resp.status_code, 200)
        body = resp.json()
        self.assertEqual(body['in_house_rows'], 2)
        tags = {x['policy_no']: x['in_house'] for x in body['rows']}
        self.assertEqual(tags, {'POL-1': True, 'POL-2': True, 'POL-3': False,
                                'POL-4': False, 'POL-5': False})
        listing = self.client.get('/api/ingestion/batches/')
        self.assertEqual(listing.json()[0]['in_house_rows'], 2)
