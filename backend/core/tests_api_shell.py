"""S6 UI substrate HTTP tests (session auth + read-only calc config).

Proves the shell's auth backbone and the config read surface behave, stay
behind the deny-by-default posture where required, and never fabricate a
missing config value. SYNTHETIC users/config only; no seam touched.
"""
from datetime import date
from decimal import Decimal

from rest_framework.test import APITestCase

from core import models


class AuthApiTests(APITestCase):
    def setUp(self):
        self.user = models.User.objects.create_user(
            'priya', password='secretpw123', email='priya@concord.dev',
            first_name='Priya', last_name='Nair', role=models.Role.FINANCE)

    def test_me_anonymous_is_unauthenticated_but_ok(self):
        resp = self.client.get('/api/auth/me/')
        self.assertEqual(resp.status_code, 200)
        self.assertFalse(resp.data['authenticated'])
        self.assertIsNone(resp.data['user'])
        # The CSRF cookie the write endpoints need is seeded here.
        self.assertIn('csrftoken', resp.cookies)

    def test_login_by_username_opens_session_and_reports_role(self):
        resp = self.client.post('/api/auth/login/',
                                {'username': 'priya', 'password': 'secretpw123'},
                                format='json')
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(resp.data['authenticated'])
        self.assertEqual(resp.data['user']['role'], models.Role.FINANCE)
        self.assertEqual(resp.data['user']['role_label'], 'Finance')
        self.assertEqual(resp.data['user']['name'], 'Priya Nair')
        # Session now carries through to /me.
        me = self.client.get('/api/auth/me/')
        self.assertTrue(me.data['authenticated'])

    def test_login_by_email_works(self):
        resp = self.client.post(
            '/api/auth/login/',
            {'username': 'priya@concord.dev', 'password': 'secretpw123'},
            format='json')
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(resp.data['authenticated'])

    def test_bad_password_is_400_not_silent(self):
        resp = self.client.post('/api/auth/login/',
                                {'username': 'priya', 'password': 'wrong'},
                                format='json')
        self.assertEqual(resp.status_code, 400)
        self.assertIn('detail', resp.data)

    def test_missing_fields_is_400(self):
        resp = self.client.post('/api/auth/login/', {'username': 'priya'},
                                format='json')
        self.assertEqual(resp.status_code, 400)

    def test_logout_requires_auth_then_ends_session(self):
        anon = self.client.post('/api/auth/logout/')
        self.assertIn(anon.status_code, (401, 403))
        self.client.force_authenticate(self.user)
        out = self.client.post('/api/auth/logout/')
        self.assertEqual(out.status_code, 200)
        self.assertFalse(out.data['authenticated'])


class ConfigApiTests(APITestCase):
    def setUp(self):
        self.user = models.User.objects.create_user('ops', password='x')
        self.client.force_authenticate(self.user)

    def _seed(self):
        rows = [
            (models.ConfigKey.GST_PCT, '', '18'),
            (models.ConfigKey.TDS_PCT, models.TdsBasis.ORGANISATION, '2'),
            (models.ConfigKey.TDS_PCT, models.TdsBasis.INDIVIDUAL, '1'),
            (models.ConfigKey.TIER_PCT, models.PartnerType.TYPE_1, '70'),
            (models.ConfigKey.TIER_PCT, models.PartnerType.TYPE_2, '85'),
        ]
        for key, qual, val in rows:
            models.CalcConfig.objects.create(
                key=key, qualifier=qual, value=Decimal(val),
                effective_month=date(2026, 1, 1))

    def test_requires_auth(self):
        self.client.force_authenticate(None)
        resp = self.client.get('/api/config/?cycle=2026-07')
        self.assertIn(resp.status_code, (401, 403))

    def test_config_reports_active_percentages(self):
        self._seed()
        resp = self.client.get('/api/config/?cycle=2026-07')
        self.assertEqual(resp.status_code, 200)
        # Percentages are exact-decimal strings (e.g. '18.0000'); the UI
        # formats them. Compare numerically to stay format-agnostic.
        self.assertEqual(Decimal(resp.data['gst_pct']), Decimal('18'))
        tiers = {t['key']: t for t in resp.data['tiers']}
        self.assertEqual(Decimal(tiers[models.PartnerType.TYPE_1]['pct']),
                         Decimal('70'))
        self.assertEqual(tiers[models.PartnerType.TYPE_1]['label'],
                         'Type 1 (current)')
        self.assertEqual(Decimal(tiers[models.PartnerType.TYPE_2]['pct']),
                         Decimal('85'))
        tds = {t['key']: t['pct'] for t in resp.data['tds']}
        self.assertEqual(Decimal(tds[models.TdsBasis.ORGANISATION]),
                         Decimal('2'))

    def test_unconfigured_value_is_null_not_defaulted(self):
        # No CalcConfig rows seeded: HOLD-not-guess -> null, never a made-up %.
        resp = self.client.get('/api/config/?cycle=2026-07')
        self.assertEqual(resp.status_code, 200)
        self.assertIsNone(resp.data['gst_pct'])
        for t in resp.data['tiers']:
            self.assertIsNone(t['pct'])
