"""RELIST-CONFIRM-1 (2026-10-07) - Finance confirms ON THE SCREEN that a
row held as "listed again" is a different policy.

WHY. RELIST-GUARD-1 / -2 hold a staged row whose number is already in
Concord, and that is right for a policy listed twice. But a file also
carries real second policies on one number - an endorsement, a monthly
instalment listed every month, a policy that moved partner - and the only
way to free such a row was a developer command (confirm_policy_fact.py
--fact carry_distinct). A hold with no door on the screen is a hold that
waits for a developer every month.

THE RULE. On the held row, Finance or Admin gives a reason; the fact is
written on the EARLIER policy by the one audited writer; the batch is
re-checked; the row loads. Operations cannot do it: the person who uploads
a file does not also decide its repeated number is a new policy.

Fixtures are SYNTHETIC.
"""
from datetime import date

from django.test import TestCase
from rest_framework.test import APITestCase

from core import ingestion, models, policy_facts, serializers, users
from core.tests_ingestion import (STD_HEADERS, STD_MAP, build_xlsx,
                                  make_template, seed_insurer, seed_partner)

JUL, AUG = date(2026, 7, 1), date(2026, 8, 1)
S = models.IngestionRowStatus


def _row(policy_no='POL-1', issue='2026-07-18', partner='Bright Referrals',
         net='34489'):
    return [policy_no, 'Health', 'Retail', 'Fresh',
            'Acme General Insurance Ltd', partner, net, '500000', issue]


class Scenario:
    """July loads POL-1; August lists it again a month on (held)."""

    def build(self):
        seed_insurer()
        self.partner = seed_partner()
        self.second = seed_partner('Second Partner')
        self.template = make_template(name='relist confirm layout')
        july = self._stage([_row()], JUL)
        ingestion.consolidate_batch(july)
        self.earlier = models.Policy.objects.get()
        self.fin = models.User.objects.create_user(
            'fin-rc', password='x', role=models.Role.FINANCE)
        self.ops = models.User.objects.create_user(
            'ops-rc', password='x', role=models.Role.OPERATIONS)

    def _stage(self, rows, cycle):
        batch = models.IngestionBatch.objects.create(
            cycle_month=cycle, source=models.PolicySource.UPLOAD,
            source_template=self.template)
        ingestion.ingest_workbook(batch, build_xlsx(rows,
                                                    headers=STD_HEADERS))
        return batch

    def august(self, **kw):
        kw.setdefault('issue', '2026-08-12')
        batch = self._stage([_row(**kw)], AUG)
        return batch, batch.rows.get()


class TheService(Scenario, TestCase):
    def setUp(self):
        self.build()

    def test_it_records_the_fact_on_the_EARLIER_policy_and_frees_the_row(self):
        batch, row = self.august()
        self.assertEqual(row.status, S.HELD)
        earlier, summary = ingestion.confirm_distinct(
            row, self.fin, 'an endorsement - a second policy')
        self.assertEqual(earlier.pk, self.earlier.pk)
        self.earlier.refresh_from_db()
        self.assertTrue(policy_facts.carry_distinct(self.earlier))
        value = policy_facts.value(self.earlier, policy_facts.CARRY_DISTINCT)
        self.assertIn('an endorsement - a second policy', value)
        self.assertIn('fin-rc', value)
        self.assertIn('row 2 of batch %d' % batch.pk, value)
        row.refresh_from_db()
        self.assertEqual(row.status, S.VALID)
        self.assertEqual(summary['changed'], 1)
        self.assertEqual(ingestion.consolidate_batch(batch), 1)
        self.assertEqual(models.Policy.objects.count(), 2)

    def test_it_is_audited_as_a_policy_fact_by_the_person_who_confirmed(self):
        _batch, row = self.august()
        ingestion.confirm_distinct(row, self.fin, 'monthly instalment')
        entry = models.AuditLog.objects.get(
            action=policy_facts.AUDIT_ACTION)
        self.assertEqual(entry.actor, self.fin)
        self.assertEqual(entry.entity_id, str(self.earlier.pk))
        self.assertEqual(entry.after_values['attribute'],
                         policy_facts.CARRY_DISTINCT)

    def test_another_partners_copy_is_freed_the_same_way(self):
        _batch, row = self.august(partner='Second Partner')
        self.assertTrue(row.reason.startswith('RELIST-GUARD-2'))
        ingestion.confirm_distinct(row, self.fin, 'moved to this partner')
        row.refresh_from_db()
        self.assertEqual(row.status, S.VALID)

    def test_no_reason_writes_nothing(self):
        _batch, row = self.august()
        for blank in ('', '   ', None):
            with self.assertRaisesMessage(ValueError, 'Say why'):
                ingestion.confirm_distinct(row, self.fin, blank)
        self.earlier.refresh_from_db()
        self.assertFalse(policy_facts.carry_distinct(self.earlier))
        row.refresh_from_db()
        self.assertEqual(row.status, S.HELD)

    def test_a_row_held_for_anything_else_cannot_be_confirmed(self):
        batch = self._stage([_row('POL-9', partner='Nobody Knows LLP',
                                  issue='2026-08-12')], AUG)
        row = batch.rows.get()
        self.assertEqual(row.status, S.HELD)
        with self.assertRaisesMessage(ValueError, 'not held as a policy'):
            ingestion.confirm_distinct(row, self.fin, 'x')

    def test_a_batch_still_staging_has_nothing_to_confirm(self):
        # RECALIBRATED (RECHECK-AFTER-1, 2026-10-26): a consolidated
        # batch's held rows may now be confirmed (its re-check frees them);
        # a batch that is not staged or consolidated still refuses.
        batch, row = self.august()
        batch.status = models.IngestionBatchStatus.UPLOADED
        batch.save(update_fields=['status'])
        with self.assertRaisesMessage(ValueError,
                                      'only a staged or consolidated batch'):
            ingestion.confirm_distinct(row, self.fin, 'x')

    def test_who_may(self):
        allowed = {r for r in models.Role.values
                   if ingestion.can_confirm_distinct(
                       models.User(username='u', role=r, is_active=True))}
        self.assertEqual(allowed, {models.Role.FINANCE, models.Role.ADMIN})
        self.assertIn('closure_confirm_distinct',
                      repr(users.permission_matrix()))


class TheScreenIsShownBothListings(Scenario, TestCase):
    def setUp(self):
        self.build()

    def _detail(self, batch, user):
        class Req:
            pass
        req = Req()
        req.user = user
        return serializers.IngestionBatchDetailSerializer(
            batch, context={'request': req}).data

    def test_the_held_row_and_the_policy_it_is_held_against(self):
        batch, row = self.august()
        data = self._detail(batch, self.fin)
        self.assertTrue(data['can_confirm_distinct'])
        self.assertEqual(len(data['relisted']), 1)
        item = data['relisted'][0]
        self.assertEqual(item['row_id'], row.pk)
        self.assertEqual(item['policy_no'], 'POL-1')
        self.assertEqual(item['issue_date'], '2026-08-12')
        self.assertFalse(item['other_partner'])
        self.assertEqual(item['earlier']['policy_id'], self.earlier.pk)
        self.assertEqual(item['earlier']['cycle_month'], '2026-07-01')
        self.assertEqual(item['earlier']['issue_date'], '2026-07-18')
        self.assertEqual(item['earlier']['partner'], 'Bright Referrals')
        self.assertIsNone(item['earlier']['record_status'])

    def test_another_partners_copy_is_marked_as_such(self):
        batch, _row_ = self.august(partner='Second Partner')
        item = self._detail(batch, self.fin)['relisted'][0]
        self.assertTrue(item['other_partner'])
        self.assertEqual(item['partner'], 'Second Partner')
        self.assertEqual(item['earlier']['partner'], 'Bright Referrals')

    def test_operations_sees_the_rows_but_may_not_confirm(self):
        batch, _row_ = self.august()
        data = self._detail(batch, self.ops)
        self.assertFalse(data['can_confirm_distinct'])
        self.assertEqual(len(data['relisted']), 1)

    def test_a_batch_with_no_such_row_lists_none(self):
        batch = self._stage([_row('POL-2', issue='2026-08-03')], AUG)
        self.assertEqual(self._detail(batch, self.fin)['relisted'], [])


class TheEndpoint(Scenario, APITestCase):
    def setUp(self):
        self.build()
        self.batch, self.row = self.august()
        self.url = ('/api/ingestion/rows/%d/confirm-distinct/'
                    % self.row.pk)

    def test_finance_confirms_and_gets_the_refreshed_batch_back(self):
        self.client.force_authenticate(self.fin)
        resp = self.client.post(self.url, {'reason': 'a second policy'},
                                format='json')
        self.assertEqual(resp.status_code, 200, resp.data)
        self.assertEqual(resp.data['counts']['VALID'], 1)
        self.assertEqual(resp.data['counts']['HELD'], 0)
        self.assertEqual(resp.data['relisted'], [])
        self.assertEqual(resp.data['revalidated']['changed'], 1)
        self.assertEqual(resp.data['confirmed']['earlier_policy_id'],
                         self.earlier.pk)
        self.earlier.refresh_from_db()
        self.assertTrue(policy_facts.carry_distinct(self.earlier))

    def test_operations_is_refused_before_any_write(self):
        self.client.force_authenticate(self.ops)
        resp = self.client.post(self.url, {'reason': 'x'}, format='json')
        self.assertEqual(resp.status_code, 403)
        self.earlier.refresh_from_db()
        self.assertFalse(policy_facts.carry_distinct(self.earlier))

    def test_no_reason_is_a_400_in_words(self):
        self.client.force_authenticate(self.fin)
        resp = self.client.post(self.url, {}, format='json')
        self.assertEqual(resp.status_code, 400)
        self.assertIn('Say why', resp.data['detail'])

    def test_an_unknown_row_is_404(self):
        self.client.force_authenticate(self.fin)
        resp = self.client.post(
            '/api/ingestion/rows/999999/confirm-distinct/',
            {'reason': 'x'}, format='json')
        self.assertEqual(resp.status_code, 404)
