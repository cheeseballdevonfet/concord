"""API behaviour tests for the U-7 Users & Roles surface (spec screen 12, M9).

Covers the Admin-only gate (deny-before-read/write), the directory payload, the
permissions matrix DERIVATION (every cell cross-referenced against the imported
single-source gate, so a drift between the matrix and a real gate fails here),
the audited activate/deactivate + role-change writes, and the guardrails
(no self-lockout; the last active admin is protected). No seam touched: engine
is not imported, nothing is sent, all writes land on synthetic User rows.
"""
from rest_framework.test import APITestCase

from core import (approvals, audit, calc_runs, config_service, grids,
                  ingestion, models, partners, recon, users,
                  recoveries)


def _cap(matrix, key):
    for group in matrix['groups']:
        for cap in group['capabilities']:
            if cap['key'] == key:
                return cap
    raise AssertionError('capability %r not present in the matrix' % key)


class UsersApiTests(APITestCase):
    def setUp(self):
        self.admin = models.User.objects.create_user(
            'admin', password='x', role=models.Role.ADMIN,
            first_name='Aarav', last_name='Mehta')
        self.finance = models.User.objects.create_user(
            'finance', password='x', role=models.Role.FINANCE)
        self.ops = models.User.objects.create_user(
            'ops', password='x', role=models.Role.OPERATIONS)
        self.viewer = models.User.objects.create_user(
            'viewer', password='x', role=models.Role.VIEWER)
        self.client.force_authenticate(self.admin)

    def _latest_user_audit(self, pk):
        return (models.AuditLog.objects
                .filter(entity_type='User', entity_id=str(pk))
                .order_by('-id').first())

    # -- gate ---------------------------------------------------------------

    def test_requires_auth(self):
        self.client.force_authenticate(None)
        resp = self.client.get('/api/users/')
        self.assertIn(resp.status_code, (401, 403))

    def test_only_admin_may_list(self):
        for user in (self.finance, self.ops, self.viewer):
            self.client.force_authenticate(user)
            resp = self.client.get('/api/users/')
            self.assertEqual(resp.status_code, 403, user.role)
        self.client.force_authenticate(self.admin)
        self.assertEqual(self.client.get('/api/users/').status_code, 200)

    def test_only_admin_may_write(self):
        active_url = '/api/users/%d/active/' % self.viewer.pk
        role_url = '/api/users/%d/role/' % self.viewer.pk
        for user in (self.finance, self.ops, self.viewer):
            self.client.force_authenticate(user)
            self.assertEqual(
                self.client.post(active_url, {'is_active': False},
                                 format='json').status_code, 403, user.role)
            self.assertEqual(
                self.client.post(role_url, {'role': 'FINANCE'},
                                 format='json').status_code, 403, user.role)
        # No write leaked through the denied roles.
        self.viewer.refresh_from_db()
        self.assertTrue(self.viewer.is_active)
        self.assertEqual(self.viewer.role, models.Role.VIEWER)

    def test_unknown_user_404(self):
        self.assertEqual(
            self.client.post('/api/users/999999/active/', {'is_active': False},
                             format='json').status_code, 404)
        self.assertEqual(
            self.client.post('/api/users/999999/role/', {'role': 'FINANCE'},
                             format='json').status_code, 404)

    # -- directory ----------------------------------------------------------

    def test_directory_lists_all_users_with_flags(self):
        data = self.client.get('/api/users/').data
        by_name = {u['username']: u for u in data['users']}
        self.assertEqual(set(by_name), {'admin', 'finance', 'ops', 'viewer'})
        self.assertEqual(by_name['admin']['role_label'], 'Admin')
        self.assertEqual(by_name['admin']['name'], 'Aarav Mehta')
        self.assertTrue(by_name['admin']['is_self'])       # authed as admin
        self.assertFalse(by_name['viewer']['is_self'])
        self.assertTrue(by_name['viewer']['is_active'])
        self.assertEqual(data['current_user_id'], self.admin.pk)
        self.assertTrue(data['can_admin'])

    # -- matrix DERIVATION (mirrors the imported gates, never redeclared) ----

    def test_matrix_mirrors_set_based_gates(self):
        matrix = users.permission_matrix()
        checks = {
            'closure_write': ingestion.CLOSURE_ROLES,
            'recon_release': recon.RELEASE_ROLES,
            'recon_mapping_edit': recon.MAPPING_EDIT_ROLES,
            'config_edit': config_service.CONFIG_EDIT_ROLES,
            'grid_upload': grids.GRID_UPLOAD_ROLES,
            'partner_alias_edit': partners.PARTNER_EDIT_ROLES,
            'partner_slab_assign': partners.SLAB_ASSIGN_ROLES,
            'calc_run': calc_runs.CALC_RUN_ROLES,
            'audit_view': audit.VIEW_ROLES,
            'user_admin': users.USER_ADMIN_ROLES,
            # GAP-S5a R1 / D-61
            'recovery_record': recoveries.RECOVERY_RECORD_ROLES,
            'recovery_settle': recoveries.RECOVERY_SETTLE_ROLES,
        }
        for key, gate_set in checks.items():
            allow = _cap(matrix, key)['allow']
            for role in models.Role.values:
                self.assertEqual(allow[role], role in gate_set, (key, role))

    def test_matrix_mirrors_approvals_can_act(self):
        matrix = users.permission_matrix()
        for step in models.APPROVAL_CHAIN:
            allow = _cap(matrix, 'approvals_%s' % step.lower())['allow']
            for role in models.Role.values:
                self.assertEqual(allow[role], approvals.can_act(role, step),
                                 (step, role))
        money = _cap(matrix, 'approvals_money_edit')['allow']
        for role in models.Role.values:
            expected = any(approvals.can_act(role, s)
                           for s in models.APPROVAL_CHAIN)
            self.assertEqual(money[role], expected, role)

    def test_admin_can_everything_viewer_nothing(self):
        matrix = users.permission_matrix()
        # s107 follow-on 48 (AUD-A2-004 site 7): both loops are over
        # production output, so an empty matrix - or a group that lost its
        # capabilities - passed this as "admin can everything". Pin that
        # there IS a matrix, and that every group carries capabilities,
        # before asserting anything about who may use them.
        self.assertTrue(matrix['groups'], 'an empty matrix proves nothing')
        seen = 0
        for group in matrix['groups']:
            self.assertTrue(group['capabilities'],
                            'group %r carries no capabilities' % group)
            for cap in group['capabilities']:
                seen += 1
                # PARTNER-PORTAL-1: portal_access is the ONE capability an
                # admin does not hold - an admin is not a portal login. The
                # fence row is asserted exactly in tests_portal. HIER-1:
                # the same holds for member_access (tests_hier_api).
                if cap['key'] not in ('portal_access', 'member_access'):
                    self.assertTrue(cap['allow']['ADMIN'], cap['key'])
                self.assertFalse(cap['allow']['VIEWER'], cap['key'])
        # Every capability the matrix declares was actually visited.
        self.assertEqual(seen, sum(len(g['capabilities'])
                                   for g in matrix['groups']))
        self.assertGreaterEqual(seen, len(models.APPROVAL_CHAIN))

    def test_matrix_shape(self):
        matrix = users.permission_matrix()
        self.assertEqual([r['value'] for r in matrix['roles']],
                         list(models.Role.values))
        self.assertTrue(matrix['default_note'])
        names = {g['group'] for g in matrix['groups']}
        self.assertTrue({'Approvals', 'Reconciliation', 'Calculation Config',
                         'Rate Grids', 'Partners', 'Audit Log',
                         'Users & Roles'} <= names)

    # -- activate / deactivate ---------------------------------------------

    def test_deactivate_then_reactivate_audited(self):
        url = '/api/users/%d/active/' % self.viewer.pk
        resp = self.client.post(url, {'is_active': False}, format='json')
        self.assertEqual(resp.status_code, 200)
        self.viewer.refresh_from_db()
        self.assertFalse(self.viewer.is_active)
        row = self._latest_user_audit(self.viewer.pk)
        self.assertEqual(row.action, 'user_deactivated')
        self.assertEqual(row.actor, self.admin)
        self.assertTrue(row.before_values['is_active'])
        self.assertFalse(row.after_values['is_active'])
        # the refreshed payload reflects the change
        v = {u['username']: u for u in resp.data['users']}['viewer']
        self.assertFalse(v['is_active'])

        resp = self.client.post(url, {'is_active': True}, format='json')
        self.viewer.refresh_from_db()
        self.assertTrue(self.viewer.is_active)
        self.assertEqual(self._latest_user_audit(self.viewer.pk).action,
                         'user_activated')

    def test_deactivate_noop_writes_no_audit(self):
        before = models.AuditLog.objects.count()
        # viewer is already active - re-activating is a no-op
        resp = self.client.post('/api/users/%d/active/' % self.viewer.pk,
                                {'is_active': True}, format='json')
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(models.AuditLog.objects.count(), before)

    def test_missing_is_active_is_400(self):
        resp = self.client.post('/api/users/%d/active/' % self.viewer.pk,
                                {}, format='json')
        self.assertEqual(resp.status_code, 400)

    def test_cannot_deactivate_self(self):
        # A SECOND admin exists so the last-active-admin guard does NOT fire -
        # the block must come from the SELF guard alone (test isolation: without
        # this, either guard passing would keep the test green).
        models.User.objects.create_user(
            'admin2', password='x', role=models.Role.ADMIN)
        before = models.AuditLog.objects.count()
        resp = self.client.post('/api/users/%d/active/' % self.admin.pk,
                                {'is_active': False}, format='json')
        self.assertEqual(resp.status_code, 400)
        self.assertIn('your own', resp.data['detail'].lower())
        self.admin.refresh_from_db()
        self.assertTrue(self.admin.is_active)
        self.assertEqual(models.AuditLog.objects.count(), before)

    def test_non_boolean_is_active_is_400(self):
        # A truthy string ("false") must NOT be bool()-coerced to True and flip
        # the account - it is a LOUD 400, and the account is untouched.
        before = models.AuditLog.objects.count()
        resp = self.client.post('/api/users/%d/active/' % self.viewer.pk,
                                {'is_active': 'false'}, format='json')
        self.assertEqual(resp.status_code, 400)
        self.viewer.refresh_from_db()
        self.assertTrue(self.viewer.is_active)
        self.assertEqual(models.AuditLog.objects.count(), before)

    def test_active_audit_before_after_symmetric(self):
        # The audit before/after must carry the SAME keys (role is unchanged
        # context) so a generic diff shows ONLY the is_active change.
        users.set_active(self.viewer, False, actor=self.admin)
        row = self._latest_user_audit(self.viewer.pk)
        self.assertEqual(set(row.before_values), set(row.after_values))
        self.assertIn('role', row.before_values)
        self.assertEqual(row.before_values['role'], row.after_values['role'])
        self.assertNotEqual(row.before_values['is_active'],
                            row.after_values['is_active'])

    def test_last_active_admin_guard_service_level(self):
        # The endpoint's self-deactivate guard subsumes this in normal flow
        # (the only admin acting on itself), so the last-admin backstop is
        # exercised at the service layer (a future/alternate caller).
        with self.assertRaises(ValueError):
            users.set_active(self.admin, False, actor=None)
        self.admin.refresh_from_db()
        self.assertTrue(self.admin.is_active)
        # with a second admin present, deactivating one is allowed
        models.User.objects.create_user(
            'admin2', password='x', role=models.Role.ADMIN)
        users.set_active(self.admin, False, actor=None)
        self.admin.refresh_from_db()
        self.assertFalse(self.admin.is_active)

    # -- role change --------------------------------------------------------

    def test_change_role_audited(self):
        resp = self.client.post('/api/users/%d/role/' % self.viewer.pk,
                                {'role': 'FINANCE'}, format='json')
        self.assertEqual(resp.status_code, 200)
        self.viewer.refresh_from_db()
        self.assertEqual(self.viewer.role, models.Role.FINANCE)
        row = self._latest_user_audit(self.viewer.pk)
        self.assertEqual(row.action, 'user_role_changed')
        self.assertEqual(row.before_values['role'], 'VIEWER')
        self.assertEqual(row.after_values['role'], 'FINANCE')
        self.assertEqual(row.after_values['role_label'], 'Finance')

    def test_unknown_role_is_400(self):
        resp = self.client.post('/api/users/%d/role/' % self.viewer.pk,
                                {'role': 'WIZARD'}, format='json')
        self.assertEqual(resp.status_code, 400)
        self.viewer.refresh_from_db()
        self.assertEqual(self.viewer.role, models.Role.VIEWER)

    def test_role_noop_writes_no_audit(self):
        before = models.AuditLog.objects.count()
        resp = self.client.post('/api/users/%d/role/' % self.viewer.pk,
                                {'role': 'VIEWER'}, format='json')
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(models.AuditLog.objects.count(), before)

    def test_cannot_change_own_role(self):
        resp = self.client.post('/api/users/%d/role/' % self.admin.pk,
                                {'role': 'FINANCE'}, format='json')
        self.assertEqual(resp.status_code, 400)
        self.admin.refresh_from_db()
        self.assertEqual(self.admin.role, models.Role.ADMIN)

    def test_last_active_admin_role_guard_service_level(self):
        with self.assertRaises(ValueError):
            users.set_role(self.admin, models.Role.VIEWER, actor=None)
        self.admin.refresh_from_db()
        self.assertEqual(self.admin.role, models.Role.ADMIN)
        models.User.objects.create_user(
            'admin2', password='x', role=models.Role.ADMIN)
        users.set_role(self.admin, models.Role.VIEWER, actor=None)
        self.admin.refresh_from_db()
        self.assertEqual(self.admin.role, models.Role.VIEWER)
