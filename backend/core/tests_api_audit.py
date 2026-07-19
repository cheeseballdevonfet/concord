"""API behaviour tests for the M10 Audit Log endpoint (GET /api/audit/).

READ-ONLY over the append-only AuditLog: newest-first ordering, each filter
(action / entity_type / entity_id / actor / date range) + combined, pagination
(page / page_size / total / has_next), before/after JSON passthrough, a NULL
actor served as null (=system), the Admin/Finance view gate (deny-before-read),
facets, and the absence of any write route. Rows are created directly (the
append-only insert path) so the assertions do not depend on the approval
service. No seam touched.
"""
from datetime import timedelta

from django.utils import timezone
from rest_framework.test import APITestCase

from core import models


class AuditApiTests(APITestCase):
    def setUp(self):
        self.admin = models.User.objects.create_user(
            'admin', password='x', role=models.Role.ADMIN)
        self.finance = models.User.objects.create_user(
            'finance', password='x', role=models.Role.FINANCE)
        self.ops = models.User.objects.create_user(
            'ops', password='x', role=models.Role.OPERATIONS)
        self.viewer = models.User.objects.create_user(
            'viewer', password='x', role=models.Role.VIEWER)

        # Rows created oldest -> newest; ids ascend, so newest-first == id desc.
        self.r1 = models.AuditLog.objects.create(
            actor=self.ops, action='approval_enqueue',
            entity_type='CommissionRecord', entity_id='10',
            before_values={'status': 'CALCULATED', 'current_step': None},
            after_values={'status': 'CALCULATED', 'current_step': 'OPERATIONS'})
        self.r2 = models.AuditLog.objects.create(
            actor=self.finance, action='approval_approve',
            entity_type='CommissionRecord', entity_id='10',
            before_values={'status': 'CALCULATED', 'current_step': 'APPROVE'},
            after_values={'status': 'APPROVED', 'current_step': None})
        self.r3 = models.AuditLog.objects.create(
            actor=self.finance, action='approval_edit',
            entity_type='CommissionRecord', entity_id='11',
            before_values={'status': 'CALCULATED', 'current_step': 'RELEASE',
                           'fields': {'tds_amount': '100.00'}},
            after_values={'status': 'CALCULATED', 'current_step': 'RELEASE',
                          'fields': {'tds_amount': '150.00'}})
        # A system-initiated (NULL actor) row with no before/after.
        self.r4 = models.AuditLog.objects.create(
            actor=None, action='approval_enqueue',
            entity_type='CommissionRecord', entity_id='12',
            before_values=None, after_values=None)

        self.client.force_authenticate(self.finance)

    # -- auth + role gate ---------------------------------------------------

    def test_requires_auth(self):
        self.client.force_authenticate(None)
        resp = self.client.get('/api/audit/')
        self.assertIn(resp.status_code, (401, 403))

    def test_admin_and_finance_may_view(self):
        for user in (self.admin, self.finance):
            self.client.force_authenticate(user)
            resp = self.client.get('/api/audit/')
            self.assertEqual(resp.status_code, 200, user.role)

    def test_operations_and_viewer_denied(self):
        for user in (self.ops, self.viewer):
            self.client.force_authenticate(user)
            resp = self.client.get('/api/audit/')
            self.assertEqual(resp.status_code, 403, user.role)

    def test_denied_role_reads_no_data(self):
        # Deny-before-read: the 403 body carries no audit rows.
        self.client.force_authenticate(self.ops)
        resp = self.client.get('/api/audit/')
        self.assertEqual(resp.status_code, 403)
        self.assertNotIn('results', resp.data)

    # -- ordering + shape ---------------------------------------------------

    def test_newest_first(self):
        resp = self.client.get('/api/audit/')
        ids = [row['id'] for row in resp.data['results']]
        self.assertEqual(ids, [self.r4.id, self.r3.id, self.r2.id, self.r1.id])

    def test_null_actor_serialised_as_null(self):
        resp = self.client.get('/api/audit/?actor=system')
        self.assertEqual(len(resp.data['results']), 1)
        self.assertIsNone(resp.data['results'][0]['actor'])

    def test_before_after_json_passthrough_verbatim(self):
        resp = self.client.get('/api/audit/?action=approval_edit')
        row = resp.data['results'][0]
        self.assertEqual(row['before_values'], {
            'status': 'CALCULATED', 'current_step': 'RELEASE',
            'fields': {'tds_amount': '100.00'}})
        self.assertEqual(row['after_values']['fields'], {'tds_amount': '150.00'})

    # -- filters ------------------------------------------------------------

    def test_filter_action(self):
        resp = self.client.get('/api/audit/?action=approval_edit')
        self.assertEqual([r['id'] for r in resp.data['results']], [self.r3.id])

    def test_filter_entity_type(self):
        hit = self.client.get('/api/audit/?entity_type=CommissionRecord')
        self.assertEqual(len(hit.data['results']), 4)
        miss = self.client.get('/api/audit/?entity_type=Nope')
        self.assertEqual(len(miss.data['results']), 0)

    def test_filter_entity_id(self):
        resp = self.client.get('/api/audit/?entity_id=10')
        ids = sorted(r['id'] for r in resp.data['results'])
        self.assertEqual(ids, [self.r1.id, self.r2.id])

    def test_filter_actor_username(self):
        resp = self.client.get('/api/audit/?actor=finance')
        ids = sorted(r['id'] for r in resp.data['results'])
        self.assertEqual(ids, [self.r2.id, self.r3.id])

    def test_filter_actor_system(self):
        resp = self.client.get('/api/audit/?actor=system')
        self.assertEqual([r['id'] for r in resp.data['results']], [self.r4.id])

    def test_filter_date_range(self):
        today = timezone.localdate()
        incl = self.client.get('/api/audit/?since=%s' % today.isoformat())
        self.assertEqual(len(incl.data['results']), 4)
        excl = self.client.get(
            '/api/audit/?since=%s' % (today + timedelta(days=1)).isoformat())
        self.assertEqual(len(excl.data['results']), 0)
        before = self.client.get(
            '/api/audit/?until=%s' % (today - timedelta(days=1)).isoformat())
        self.assertEqual(len(before.data['results']), 0)

    def test_bad_date_is_400(self):
        resp = self.client.get('/api/audit/?since=notadate')
        self.assertEqual(resp.status_code, 400)

    def test_combined_filters_and(self):
        resp = self.client.get('/api/audit/?entity_id=10&actor=finance')
        self.assertEqual([r['id'] for r in resp.data['results']], [self.r2.id])

    # -- pagination ---------------------------------------------------------

    def test_pagination_pages_and_flags(self):
        p1 = self.client.get('/api/audit/?page_size=2')
        self.assertEqual(len(p1.data['results']), 2)
        self.assertEqual(p1.data['total'], 4)
        self.assertTrue(p1.data['has_next'])
        self.assertEqual([r['id'] for r in p1.data['results']],
                         [self.r4.id, self.r3.id])
        p2 = self.client.get('/api/audit/?page_size=2&page=2')
        self.assertEqual([r['id'] for r in p2.data['results']],
                         [self.r2.id, self.r1.id])
        self.assertFalse(p2.data['has_next'])

    def test_page_size_is_clamped(self):
        resp = self.client.get('/api/audit/?page_size=99999')
        self.assertEqual(resp.data['page_size'], 200)   # MAX_PAGE_SIZE

    def test_bad_page_is_400(self):
        self.assertEqual(
            self.client.get('/api/audit/?page=abc').status_code, 400)
        self.assertEqual(
            self.client.get('/api/audit/?page=0').status_code, 400)

    # -- facets -------------------------------------------------------------

    def test_facets_distinct_values_and_counts(self):
        facets = self.client.get('/api/audit/').data['facets']
        actions = {f['value']: f['count'] for f in facets['actions']}
        self.assertEqual(actions.get('approval_enqueue'), 2)
        self.assertEqual(actions.get('approval_approve'), 1)
        self.assertEqual(actions.get('approval_edit'), 1)
        actor_values = {f['value'] for f in facets['actors']}
        self.assertIn('finance', actor_values)
        self.assertIn('ops', actor_values)
        self.assertNotIn(None, actor_values)   # system excluded from the facet
        self.assertEqual(facets['system_count'], 1)

    def test_facets_stable_under_filter(self):
        # Facets are over the whole table, so a narrowing filter never shrinks
        # them (the "counts over full scope" convention the segmented filters use).
        facets = self.client.get(
            '/api/audit/?action=approval_edit').data['facets']
        actions = {f['value'] for f in facets['actions']}
        self.assertEqual(
            actions, {'approval_enqueue', 'approval_approve', 'approval_edit'})

    # -- no write route -----------------------------------------------------

    def test_append_only_no_write_routes(self):
        for method in ('post', 'put', 'patch', 'delete'):
            resp = getattr(self.client, method)('/api/audit/')
            self.assertEqual(resp.status_code, 405, method)


class BroadenedEventSurfacingTests(APITestCase):
    """DR-2 [AUDIT-BROADEN part 2]: the endpoint surfaces the FULL broadened
    event set (ingestion / recon / grid / config / user-admin / invoices - the
    reviewer's go-live list), not only approval rows. The writers themselves
    are proven in tests_audit_coverage; this proves the READ path + facets
    carry any such row untouched (filters/facets are dynamic, never an
    approval-only allowlist)."""

    BROADENED = (
        ('ingestion_batch_staged', 'IngestionBatch'),
        ('recon_run_reconciled', 'ReconciliationRun'),
        ('recon_hold_released', 'ReconciliationItem'),
        ('rate_grid_uploaded', 'RateGrid'),
        ('mis_mapping_created', 'MisColumnMapping'),
        ('payout_batch_staged', 'PartnerPayoutBatch'),
        ('MOTOR_BASIS_RULE_LOADED', 'MotorBasisRule'),   # UPPERCASE family
    )

    def setUp(self):
        self.finance = models.User.objects.create_user(
            'finance', password='x', role=models.Role.FINANCE)
        for action, entity_type in self.BROADENED:
            models.AuditLog.objects.create(
                actor=self.finance, action=action, entity_type=entity_type,
                entity_id='1', before_values=None,
                after_values={'note': 'synthetic'})
        self.client.force_authenticate(self.finance)

    def test_all_broadened_rows_surface(self):
        resp = self.client.get('/api/audit/')
        self.assertEqual(resp.status_code, 200)
        actions = {e['action'] for e in resp.data['results']}
        for action, _entity in self.BROADENED:
            self.assertIn(action, actions)

    def test_action_filter_narrows_to_a_broadened_family(self):
        resp = self.client.get('/api/audit/?action=recon_hold_released')
        self.assertEqual(len(resp.data['results']), 1)
        self.assertEqual(resp.data['results'][0]['entity_type'],
                         'ReconciliationItem')

    def test_facets_offer_every_broadened_action(self):
        facets = self.client.get('/api/audit/').data['facets']
        offered = {f['value'] for f in facets['actions']}
        self.assertTrue({a for a, _ in self.BROADENED} <= offered)
        types = {f['value'] for f in facets['entity_types']}
        self.assertTrue({t for _, t in self.BROADENED} <= types)
