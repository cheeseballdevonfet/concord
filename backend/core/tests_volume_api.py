"""VOLUME-GRIDS-1 over HTTP: the Volume Slabs screen's read and the one
write. Synthetic fixtures. Runs in the preship gate."""
from datetime import date

from rest_framework.test import APITestCase

from core import models, users, volume_slabs
from core.tests_volume_slabs import (H, M, NOV, OCT, make_batch,
                                     make_partner, plain_slab, set_config,
                                     volume_slab)

Key = models.VolumeConfigKey
URL = '/api/volume-slabs/'
SET_URL = '/api/volume-slabs/settings/'


def _user(name, role, partner=None):
    u = models.User.objects.create_user(name, password='x', role=role)
    u.partner = partner
    u.save()
    return u


class VolumeApiTests(APITestCase):
    def setUp(self):
        self.partner = make_partner('Volume partner', volume_slab())
        self.plain = make_partner('Plain partner', plain_slab())
        self.batch = make_batch()
        self.seq = 0
        self.finance = _user('fin.one', models.Role.FINANCE)
        self.admin = _user('admin.one', models.Role.ADMIN)
        self.ops = _user('ops.one', models.Role.OPERATIONS)
        self.viewer = _user('viewer.one', models.Role.VIEWER)
        self.p_user = _user('partner.login', models.Role.PARTNER,
                            self.partner)
        self._add('250000', 'Acme Health', H, self.partner)
        self._add('300000', 'Road Motor', M, self.partner)
        self._add('250000', 'Acme Health', H, self.plain)

    def _add(self, net, insurer, product, partner):
        self.seq += 1
        models.Policy.objects.create(
            policy_no='VAPI-%04d' % self.seq, partner=partner,
            product=product, insurer=insurer, net_premium=net,
            plan_type='Fresh', issue_date=date(2026, 11, 10),
            ingestion_batch=self.batch, source=models.PolicySource.UPLOAD)

    def test_any_staff_role_reads_the_month(self):
        set_config()
        for user in (self.viewer, self.ops, self.finance, self.admin):
            self.client.force_authenticate(user)
            r = self.client.get(URL, {'month': '2026-11'})
            self.assertEqual(r.status_code, 200, r.content)
        body = r.json()
        self.assertEqual(body['cycle_month'], '2026-11-01')
        self.assertEqual([p['partner_name'] for p in body['partners']],
                         ['Volume partner'])
        health = [ln for ln in body['partners'][0]['lines']
                  if ln['product'] == H][0]
        self.assertEqual(health['paid'], 'SLAB_2L')
        self.assertTrue(body['can_edit'])
        self.assertTrue(body['volume_only'])

    def test_all_shows_every_partner(self):
        set_config()
        self.client.force_authenticate(self.viewer)
        body = self.client.get(URL, {'month': '2026-11', 'all': '1'}).json()
        self.assertEqual(len(body['partners']), 2)
        self.assertFalse(body['can_edit'])
        self.assertFalse(body['volume_only'])

    def test_a_bad_month_is_refused(self):
        self.client.force_authenticate(self.viewer)
        self.assertEqual(
            self.client.get(URL, {'month': 'november'}).status_code, 400)

    def test_unset_settings_are_said_out_loud(self):
        self.client.force_authenticate(self.viewer)
        body = self.client.get(URL, {'month': '2026-11'}).json()
        self.assertIn('not set', body['config_reason'])
        self.assertEqual(body['partners'][0]['lines_held'], 2)

    def test_a_partner_login_cannot_reach_it(self):
        self.client.force_authenticate(self.p_user)
        self.assertEqual(
            self.client.get(URL, {'month': '2026-11'}).status_code, 403)
        self.assertEqual(self.client.post(SET_URL, {}).status_code, 403)

    def test_signed_out_is_refused(self):
        self.assertIn(self.client.get(URL).status_code, (401, 403))

    def test_only_finance_and_admin_set_a_value(self):
        payload = {'key': Key.SLAB_2L_MIN, 'value': '200000',
                   'effective_month': '2026-10-01', 'note': 'slab book'}
        for user in (self.viewer, self.ops):
            self.client.force_authenticate(user)
            r = self.client.post(SET_URL, payload, format='json')
            self.assertEqual(r.status_code, 403)
        self.assertEqual(models.VolumeConfig.objects.count(), 0)
        self.client.force_authenticate(self.finance)
        r = self.client.post(SET_URL + '?month=2026-11', payload,
                             format='json')
        self.assertEqual(r.status_code, 201, r.content)
        row = [s for s in r.json()['settings']
               if s['key'] == Key.SLAB_2L_MIN][0]
        self.assertEqual(row['value'], '200000')
        self.assertEqual(row['versions'][0]['note'], 'slab book')
        audit = models.AuditLog.objects.get(
            action=volume_slabs.VOLUME_CONFIG_AUDIT_ACTION)
        self.assertEqual(audit.actor, self.finance)

    def test_a_bad_value_or_date_writes_nothing(self):
        self.client.force_authenticate(self.admin)
        for payload in (
                {'key': Key.SLAB_2L_MIN, 'value': '-5',
                 'effective_month': '2026-10-01'},
                {'key': 'NOPE', 'value': '5',
                 'effective_month': '2026-10-01'},
                {'key': Key.SLAB_2L_MIN, 'value': '5',
                 'effective_month': '2026-10-15'},
                {'key': Key.SLAB_2L_MIN, 'value': '5',
                 'effective_month': 'soon'}):
            r = self.client.post(SET_URL, payload, format='json')
            self.assertEqual(r.status_code, 400, payload)
        self.assertEqual(models.VolumeConfig.objects.count(), 0)

    def test_the_permission_matrix_carries_the_gate(self):
        caps = {c['key']: c for g in users.permission_matrix()['groups']
                for c in g['capabilities']}
        allow = caps['volume_config_edit']['allow']
        self.assertTrue(allow[models.Role.FINANCE])
        self.assertTrue(allow[models.Role.ADMIN])
        self.assertFalse(allow[models.Role.OPERATIONS])
        self.assertFalse(allow[models.Role.VIEWER])
