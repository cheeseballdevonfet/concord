"""OPERABILITY-1 slices A + B (s107 follow-on 20).

Slice A: the two config stores whose audited services had NO API above them -
ReconConfig (premium tolerance / hold SLA) and DocumentConfig (what documents
print) - gain the CalcConfig stack: role gate FIRST (LOUD 403), loud entry
validation (400), append-only audited write, refreshed payload. Slice B: the
grid the ENGINE prices from becomes readable (versions with the resolving one
flagged by the resolver's own rule, cells, band schemes, membership tables,
motor matrix) - read-only, no write route.

Red-proof shape: reverting views.py / urls.py drops every route (404s);
reverting recon_config.py / document_config.py removes the gates + history;
reverting grid_catalog.py removes the projection; reverting users.py drops
the two permission-matrix rows.
"""
from datetime import date
from decimal import Decimal

from rest_framework.test import APITestCase

from core import models

JUL = date(2026, 7, 1)


class _Users(APITestCase):
    def setUp(self):
        self.fin = models.User.objects.create_user(
            'fin', password='x', role=models.Role.FINANCE)
        self.admin = models.User.objects.create_user(
            'adm', password='x', role=models.Role.ADMIN)
        self.ops = models.User.objects.create_user(
            'ops', password='x', role=models.Role.OPERATIONS)
        self.viewer = models.User.objects.create_user(
            'view', password='x', role=models.Role.VIEWER)


# ---------------------------------------------------------------------------
# Slice A - ReconConfig
# ---------------------------------------------------------------------------

class ReconConfigApiTests(_Users):
    URL = '/api/recon/config/?cycle=2026-07'
    APPEND = '/api/recon/config/append/?cycle=2026-07'

    def test_requires_auth(self):
        self.assertIn(self.client.get(self.URL).status_code, (401, 403))

    def test_read_states_the_defaults_as_defaults(self):
        self.client.force_authenticate(self.viewer)
        resp = self.client.get(self.URL)
        self.assertEqual(resp.status_code, 200)
        r = resp.data['resolved']
        self.assertEqual(r['premium_tolerance'],
                         {'value': '0', 'is_default': True})
        self.assertEqual(r['hold_sla_days'], {'value': '7', 'is_default': True})
        self.assertFalse(resp.data['can_edit'])
        groups = {g['key']: g for g in resp.data['groups']}
        self.assertEqual(set(groups), set(models.ReconConfigKey.values))
        self.assertEqual(groups['PREMIUM_TOLERANCE']['in_force'], 'default')
        self.assertEqual(groups['PREMIUM_TOLERANCE']['versions'], [])

    def test_ops_and_viewer_cannot_write(self):
        for user in (self.ops, self.viewer):
            self.client.force_authenticate(user)
            resp = self.client.post(self.APPEND, {
                'key': 'PREMIUM_TOLERANCE', 'value': '1',
                'effective_month': '2026-07-01'}, format='json')
            self.assertEqual(resp.status_code, 403, user.username)
        self.assertEqual(models.ReconConfig.objects.count(), 0)

    def test_finance_appends_an_audited_version_and_the_read_reflects_it(self):
        self.client.force_authenticate(self.fin)
        resp = self.client.post(self.APPEND, {
            'key': 'PREMIUM_TOLERANCE', 'value': '1.00',
            'effective_month': '2026-07-01',
            'note': 'Re 1 - RECON-1 measure'}, format='json')
        self.assertEqual(resp.status_code, 201, resp.data)
        self.assertEqual(resp.data['resolved']['premium_tolerance'],
                         {'value': '1', 'is_default': False})
        group = next(g for g in resp.data['groups']
                     if g['key'] == 'PREMIUM_TOLERANCE')
        self.assertEqual(group['in_force'], 'configured')
        self.assertTrue(group['versions'][0]['is_current'])
        self.assertEqual(group['versions'][0]['note'],
                         'Re 1 - RECON-1 measure')
        audit = models.AuditLog.objects.filter(action='recon_config_created')
        self.assertEqual(audit.count(), 1)
        self.assertEqual(audit.first().actor, self.fin)
        # The value reconciliation actually applies moved.
        from core import recon_config
        self.assertEqual(recon_config.premium_tolerance(JUL), Decimal('1.00'))

    def test_bad_inputs_are_loud_400s_and_write_nothing(self):
        self.client.force_authenticate(self.admin)
        bad = [
            {'key': 'NOT_A_KEY', 'value': '1',
             'effective_month': '2026-07-01'},
            {'key': 'HOLD_SLA_DAYS', 'value': '-3',
             'effective_month': '2026-07-01'},
            {'key': 'HOLD_SLA_DAYS', 'value': 'abc',
             'effective_month': '2026-07-01'},
            {'key': 'HOLD_SLA_DAYS', 'value': '5',
             'effective_month': '2026-07-15'},
            {'key': 'HOLD_SLA_DAYS', 'value': '5', 'effective_month': 'nope'},
        ]
        for body in bad:
            resp = self.client.post(self.APPEND, body, format='json')
            self.assertEqual(resp.status_code, 400, body)
            self.assertIn('detail', resp.data)
        self.assertEqual(models.ReconConfig.objects.count(), 0)

    def test_a_later_month_supersedes_at_resolve_time_only(self):
        self.client.force_authenticate(self.fin)
        for month, value in (('2026-07-01', '1'), ('2026-09-01', '2')):
            self.client.post(self.APPEND, {
                'key': 'PREMIUM_TOLERANCE', 'value': value,
                'effective_month': month}, format='json')
        july = self.client.get(self.URL).data['resolved']['premium_tolerance']
        sept = self.client.get('/api/recon/config/?cycle=2026-09').data[
            'resolved']['premium_tolerance']
        self.assertEqual((july['value'], sept['value']), ('1', '2'))
        # Both rows survive - append-only, history retained.
        self.assertEqual(models.ReconConfig.objects.filter(
            is_archived=False).count(), 2)


# ---------------------------------------------------------------------------
# Slice A - DocumentConfig
# ---------------------------------------------------------------------------

class DocumentConfigApiTests(_Users):
    URL = '/api/documents/config/?cycle=2026-07'
    APPEND = '/api/documents/config/append/?cycle=2026-07'

    def test_unset_keys_read_as_not_on_record_with_the_documents_marker(self):
        self.client.force_authenticate(self.ops)
        resp = self.client.get(self.URL)
        self.assertEqual(resp.status_code, 200)
        r = resp.data['resolved']
        self.assertEqual(r['entity_name'],
                         {'value': 'ENTITY NAME NOT ON RECORD',
                          'on_record': False})
        self.assertEqual(r['hsn_sac_code'], {'value': None, 'on_record': False})
        self.assertTrue(any(s['value'] == '27' for s in r['state_codes']))
        self.assertFalse(resp.data['can_edit'])
        groups = {g['key']: g for g in resp.data['groups']}
        self.assertEqual(set(groups), set(models.DocumentConfigKey.values))
        self.assertFalse(groups['ENTITY_NAME']['on_record'])

    def test_ops_cannot_write_finance_can(self):
        self.client.force_authenticate(self.ops)
        resp = self.client.post(self.APPEND, {
            'key': 'HSN_SAC_CODE', 'value': '9983',
            'effective_month': '2026-07-01'}, format='json')
        self.assertEqual(resp.status_code, 403)
        self.client.force_authenticate(self.fin)
        resp = self.client.post(self.APPEND, {
            'key': 'HSN_SAC_CODE', 'value': '9983',
            'effective_month': '2026-07-01',
            'note': 'Pooja 2026-08-12 (D-13)'}, format='json')
        self.assertEqual(resp.status_code, 201, resp.data)
        self.assertEqual(resp.data['resolved']['hsn_sac_code'],
                         {'value': '9983', 'on_record': True})
        self.assertTrue(resp.data['can_edit'])
        self.assertEqual(models.AuditLog.objects.filter(
            action='document_config_created').count(), 1)

    def test_entity_name_lands_and_the_marker_disappears(self):
        self.client.force_authenticate(self.admin)
        resp = self.client.post(self.APPEND, {
            'key': 'ENTITY_NAME',
            'value': 'SHRIGODA INSURANCE BROKERS LIMITED',
            'effective_month': '2026-07-01'}, format='json')
        self.assertEqual(resp.status_code, 201)
        self.assertEqual(resp.data['resolved']['entity_name'],
                         {'value': 'SHRIGODA INSURANCE BROKERS LIMITED',
                          'on_record': True})

    def test_bad_inputs_are_loud_400s(self):
        self.client.force_authenticate(self.fin)
        bad = [
            {'key': 'NOPE', 'value': 'x', 'effective_month': '2026-07-01'},
            {'key': 'HSN_SAC_CODE', 'value': '   ',
             'effective_month': '2026-07-01'},
            {'key': 'HOME_STATE_CODE', 'value': '99',
             'effective_month': '2026-07-01'},
            {'key': 'HOME_STATE_CODE', 'value': '27',
             'effective_month': '2026-07-09'},
        ]
        for body in bad:
            resp = self.client.post(self.APPEND, body, format='json')
            self.assertEqual(resp.status_code, 400, body)
        self.assertEqual(models.DocumentConfig.objects.count(), 0)


# ---------------------------------------------------------------------------
# Slice B - the engine's grid, read-only
# ---------------------------------------------------------------------------

class GridCatalogApiTests(_Users):
    def setUp(self):
        super().setUp()
        from core.tests_rate_resolver import (make_cell, make_dim, make_scheme,
                                              make_slab, make_table,
                                              make_version)
        H = models.ProductLine.HEALTH
        self.slab = make_slab('TYPE_1')
        # An older ACTIVE, the resolving ACTIVE, a DRAFT and an ARCHIVED.
        self.old = make_version(product=H, slab=self.slab,
                                month=date(2026, 5, 1))
        self.live = make_version(product=H, slab=self.slab, month=JUL)
        self.draft = make_version(product=H, slab=self.slab,
                                  month=date(2026, 8, 1),
                                  status=models.GridVersionStatus.DRAFT)
        make_version(product=H, slab=self.slab, month=date(2026, 4, 1),
                     status=models.GridVersionStatus.ARCHIVED)
        make_dim(product=H, name='business_type', weight=2)
        make_cell(self.live, {'business_type': 'FRESH'}, '17.5')
        make_cell(self.live, {'business_type': 'RENEWAL'}, '2')
        make_scheme(product=H, dimension_name='sa_band', month=JUL,
                    intervals=(('SA_LT_10L', None, False, '1000000', False),))
        make_table(product=H, name='health_rate_row', month=JUL,
                   entries=(('care', 'ROW_CARE'),))

    def test_requires_auth(self):
        self.assertIn(self.client.get('/api/grids/catalog/').status_code,
                      (401, 403))

    def test_the_resolving_version_is_flagged_by_the_resolvers_rule(self):
        self.client.force_authenticate(self.viewer)
        resp = self.client.get('/api/grids/catalog/?cycle=2026-07')
        self.assertEqual(resp.status_code, 200)
        by_id = {v['id']: v for v in resp.data['versions']}
        self.assertEqual(len(by_id), 4)
        self.assertTrue(by_id[self.live.pk]['resolving'])
        self.assertFalse(by_id[self.old.pk]['resolving'])
        self.assertFalse(by_id[self.draft.pk]['resolving'])
        self.assertEqual(by_id[self.live.pk]['cell_count'], 2)
        self.assertEqual(by_id[self.live.pk]['slab_code'], 'TYPE_1')
        # In May the OLD version resolves, not July's.
        may = self.client.get('/api/grids/catalog/?cycle=2026-05').data
        self.assertTrue(next(v for v in may['versions']
                             if v['id'] == self.old.pk)['resolving'])
        self.assertFalse(next(v for v in may['versions']
                              if v['id'] == self.live.pk)['resolving'])

    def test_schemes_tables_dimensions_and_matrix_ride_along(self):
        self.client.force_authenticate(self.ops)
        data = self.client.get('/api/grids/catalog/?cycle=2026-07').data
        scheme = next(s for s in data['band_schemes']
                      if s['dimension_name'] == 'sa_band')
        self.assertTrue(scheme['resolving'])
        self.assertEqual(scheme['intervals'][0]['label'], 'SA_LT_10L')
        self.assertEqual(scheme['intervals'][0]['upper'], '1000000')
        table = next(t for t in data['membership_tables']
                     if t['name'] == 'health_rate_row')
        self.assertEqual(table['entry_count'], 1)
        self.assertTrue(table['resolving'])
        self.assertTrue(any(d['name'] == 'business_type'
                            for d in data['dimensions']))
        self.assertIn('cells', data['motor_basis'])

    def test_version_detail_lists_cells_with_displayed_rates(self):
        self.client.force_authenticate(self.viewer)
        resp = self.client.get(
            '/api/grids/catalog/versions/%d/?cycle=2026-07' % self.live.pk)
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(resp.data['resolving'])
        rates = {c['key']['business_type']: c['rate']
                 for c in resp.data['cells']}
        self.assertEqual(rates, {'FRESH': '17.5', 'RENEWAL': '2'})
        self.assertEqual(self.client.get(
            '/api/grids/catalog/versions/999999/').status_code, 404)

    def test_the_catalog_has_no_write_route(self):
        self.client.force_authenticate(self.admin)
        for url in ('/api/grids/catalog/',
                    '/api/grids/catalog/versions/%d/' % self.live.pk):
            self.assertEqual(
                self.client.post(url, {}, format='json').status_code, 405,
                url)


class PermissionMatrixRowsTests(_Users):
    """FULL-CHAIN: the new gates appear on the permission matrix, derived from
    the imported role tuples - never restated."""

    def test_matrix_carries_both_new_capabilities(self):
        from core import users
        caps = {c['key']: c for g in users.permission_matrix()['groups']
                for c in g['capabilities']}
        for key in ('recon_config_edit', 'document_config_edit'):
            self.assertIn(key, caps)
            allow = caps[key]['allow']
            self.assertTrue(allow[models.Role.FINANCE])
            self.assertTrue(allow[models.Role.ADMIN])
            self.assertFalse(allow[models.Role.OPERATIONS])
            self.assertFalse(allow[models.Role.VIEWER])
