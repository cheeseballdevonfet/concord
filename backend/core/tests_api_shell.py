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
        # s107 follow-on 48 (AUD-A2-005 site 3): this authenticated with
        # force_authenticate, which BYPASSES the session, and then asserted
        # only the logout view's own hardcoded payload - deleting the
        # logout() call would have kept it green. A real session is opened
        # through the login endpoint and the END of it is what is checked.
        anon = self.client.post('/api/auth/logout/')
        self.assertIn(anon.status_code, (401, 403))

        login = self.client.post('/api/auth/login/',
                                 {'username': 'priya',
                                  'password': 'secretpw123'}, format='json')
        self.assertEqual(login.status_code, 200)
        self.assertTrue(self.client.get('/api/auth/me/').data['authenticated'],
                        'the session must be live before logout ends it')

        out = self.client.post('/api/auth/logout/')
        self.assertEqual(out.status_code, 200)
        self.assertFalse(out.data['authenticated'])
        # THE SESSION IS OVER - asserted from a fresh request, not from the
        # logout response's own words.
        after = self.client.get('/api/auth/me/')
        self.assertEqual(after.status_code, 200)
        self.assertFalse(after.data['authenticated'])
        self.assertIsNone(after.data['user'])
        # And a protected endpoint refuses again.
        self.assertIn(self.client.post('/api/auth/logout/').status_code,
                      (401, 403))


class ConfigApiTests(APITestCase):
    def setUp(self):
        self.user = models.User.objects.create_user('ops', password='x')
        self.client.force_authenticate(self.user)

    def _seed(self):
        # No TIER_PCT rows: the partner tier is baked into the per-partner-type
        # grid rate now, so the engine no longer resolves a tier percentage and
        # the config API no longer surfaces one (session-20 candidate re-bless).
        rows = [
            (models.ConfigKey.GST_PCT, '', '18'),
            (models.ConfigKey.TDS_PCT, models.TdsBasis.ORGANISATION, '2'),
            (models.ConfigKey.TDS_PCT, models.TdsBasis.INDIVIDUAL, '1'),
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
        tds = {t['key']: t['pct'] for t in resp.data['tds']}
        self.assertEqual(Decimal(tds[models.TdsBasis.ORGANISATION]),
                         Decimal('2'))
        # No tier block is surfaced (tier is baked into the grid rate).
        self.assertNotIn('tiers', resp.data)

    def test_unconfigured_value_is_null_not_defaulted(self):
        # No CalcConfig rows seeded: HOLD-not-guess -> null, never a made-up %.
        resp = self.client.get('/api/config/?cycle=2026-07')
        self.assertEqual(resp.status_code, 200)
        self.assertIsNone(resp.data['gst_pct'])
        # s107 follow-on 48 (AUD-A2-004 site 2): the loop below is over
        # production output, so an empty 'tds' list passed it. The surface
        # must still LIST every basis - reporting nothing is not the same
        # answer as reporting null, and only one of them is honest.
        self.assertEqual({t['key'] for t in resp.data['tds']},
                         set(models.TdsBasis.values))
        for t in resp.data['tds']:
            self.assertIsNone(t['pct'])
