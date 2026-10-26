"""RECHECK-AFTER-1: Re-check and Consolidate on a batch already consolidated.

The incident (hosted, 2026-10-26): September's file was consolidated
before its unknown names were mapped; the held rows then had no way in but
uploading the whole file again. Now a consolidated batch re-checks only
its rows that never became a policy (HELD, and VALID left by an earlier
re-check); its CONSOLIDATED rows - policies - and its DUPLICATE and ERROR
rows are not touched; a second Consolidate promotes the freed rows.

Fixtures are SYNTHETIC.
"""
from rest_framework.test import APITestCase

from core import ingestion, models
from core.tests_ingestion import row, seed_insurer, seed_partner, stage


class RecheckAfterTests(APITestCase):

    def setUp(self):
        seed_insurer('Acme General Insurance Ltd')
        self.known = seed_partner()
        # Row 1 resolves; row 2 names a partner the master does not know;
        # row 3 repeats row 1 (DUPLICATE); row 4 has no policy number (ERROR).
        self.batch = stage([
            row('POL-1'),
            row('POL-2', partner='Fresh Partner (FRESH)'),
            row('POL-1'),
            row(''),
        ])
        ingestion.consolidate_batch(self.batch)
        self.ops = models.User.objects.create_user(
            'ops-ra', password='x', role=models.Role.OPERATIONS)

    def test_a_held_row_is_freed_and_consolidated_without_a_re_upload(self):
        S = models.IngestionRowStatus
        self.assertEqual(self.batch.status, models.IngestionBatchStatus.CONSOLIDATED)
        held = self.batch.rows.get(policy_no='POL-2')
        self.assertEqual(held.status, S.HELD)
        models.PartnerAlias.objects.create(partner=self.known,
                                           raw_name='Fresh Partner (FRESH)')

        summary = ingestion.revalidate_batch(self.batch)

        held.refresh_from_db()
        self.assertEqual(held.status, S.VALID)
        self.assertEqual(summary['transitions'], {'HELD->VALID': 1})
        self.assertEqual(ingestion.consolidate_batch(self.batch), 1)
        held.refresh_from_db()
        self.assertEqual(held.status, S.CONSOLIDATED)
        self.assertEqual(models.Policy.objects.filter(
            ingestion_batch=self.batch).count(), 2)

    def test_policies_duplicates_and_errors_are_not_touched(self):
        S = models.IngestionRowStatus
        before = {r.pk: (r.status, r.reason, r.policy_id)
                  for r in self.batch.rows.exclude(status=S.HELD)}
        self.assertEqual(sorted(s for s, _r, _p in before.values()),
                         sorted([S.CONSOLIDATED, S.DUPLICATE, S.ERROR]))
        policies = list(models.Policy.objects.values_list('pk', 'net_premium'))
        models.PartnerAlias.objects.create(partner=self.known,
                                           raw_name='Fresh Partner (FRESH)')
        ingestion.revalidate_batch(self.batch)
        after = {r.pk: (r.status, r.reason, r.policy_id)
                 for r in self.batch.rows.filter(pk__in=before)}
        self.assertEqual(after, before)
        self.assertEqual(list(models.Policy.objects.values_list('pk', 'net_premium')),
                         policies)

    def test_a_row_still_unknown_stays_held(self):
        summary = ingestion.revalidate_batch(self.batch)
        self.assertEqual(summary['changed'], 0)
        self.assertEqual(self.batch.rows.get(policy_no='POL-2').status,
                         models.IngestionRowStatus.HELD)

    def test_on_the_routes(self):
        models.PartnerAlias.objects.create(partner=self.known,
                                           raw_name='Fresh Partner (FRESH)')
        self.client.force_authenticate(self.ops)
        r = self.client.post('/api/ingestion/batches/%d/revalidate/' % self.batch.pk)
        self.assertEqual(r.status_code, 200, r.data)
        self.assertEqual(r.data['revalidated']['transitions'], {'HELD->VALID': 1})
        r = self.client.post('/api/ingestion/batches/%d/consolidate/' % self.batch.pk)
        self.assertEqual(r.status_code, 200, r.data)
        self.assertEqual(models.Policy.objects.filter(
            ingestion_batch=self.batch).count(), 2)
