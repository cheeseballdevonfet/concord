"""U-6: Calculation Config screen API tests (/api/config/history/ + /append/).

Proves the row-level versioned read (all versions + qualifiers + engine-read
status + read-only motor matrix) and the APPEND-ONLY, audited, Finance/Admin-
gated write. The write validates AT ENTRY - GAP-S1f (qualifier keyed to the
owning choice set), GAP-S1e (<= 2 dp), non-negative, first-of-month - so a
mis-keyed or imprecise value fails LOUDLY (400), never a silent accept that
HOLDs at calc. SYNTHETIC/dev config only; engine.py is never edited (this edits
the DATA it reads).
"""
from datetime import date
from decimal import Decimal

from rest_framework.test import APITestCase

from core import engine, models


def _cfg(key, qual, val, month=date(2026, 1, 1), archived=False):
    return models.CalcConfig.objects.create(
        key=key, qualifier=qual, value=Decimal(val),
        effective_month=month, is_archived=archived)


class CalcConfigHistoryTests(APITestCase):
    def setUp(self):
        self.fin = models.User.objects.create_user(
            'fin', password='x', role=models.Role.FINANCE)
        self.ops = models.User.objects.create_user(
            'ops', password='x', role=models.Role.OPERATIONS)
        _cfg(models.ConfigKey.GST_PCT, '', '18')
        _cfg(models.ConfigKey.TDS_PCT, models.TdsBasis.ORGANISATION, '2')
        _cfg(models.ConfigKey.TDS_PCT, models.TdsBasis.INDIVIDUAL, '1')

    def _groups(self, data):
        return {(g['key'], g['qualifier']): g for g in data['groups']}

    def test_requires_auth(self):
        resp = self.client.get('/api/config/history/?cycle=2026-07')
        self.assertIn(resp.status_code, (401, 403))

    def test_history_groups_every_key_and_qualifier(self):
        self.client.force_authenticate(self.ops)
        resp = self.client.get('/api/config/history/?cycle=2026-07')
        self.assertEqual(resp.status_code, 200)
        groups = self._groups(resp.data)
        # Global keys (blank qualifier) + TDS keyed per basis + TIER per type.
        self.assertIn((models.ConfigKey.GST_PCT, ''), groups)
        self.assertIn((models.ConfigKey.RENEWAL_HOLD_PCT, ''), groups)
        for b in models.TdsBasis.values:
            self.assertIn((models.ConfigKey.TDS_PCT, b), groups)
        for t in models.PartnerType.values:
            self.assertIn((models.ConfigKey.TIER_PCT, t), groups)

    def test_engine_status_and_writable_flags(self):
        self.client.force_authenticate(self.ops)
        groups = self._groups(
            self.client.get('/api/config/history/?cycle=2026-07').data)
        gst = groups[(models.ConfigKey.GST_PCT, '')]
        self.assertEqual(gst['engine_status'], 'read')
        self.assertTrue(gst['writable'])
        tier = groups[(models.ConfigKey.TIER_PCT, models.PartnerType.TYPE_1)]
        self.assertEqual(tier['engine_status'], 'retired')
        self.assertFalse(tier['writable'])
        # E7 (s66): RENEWAL_HOLD_PCT is consumed by the PAYOUT layer (the
        # 50/50 hold derivation) - writable, but honestly NOT 'read' (the
        # frozen engine resolves and does not consume it; no false
        # provenance either way).
        rh = groups[(models.ConfigKey.RENEWAL_HOLD_PCT, '')]
        self.assertEqual(rh['engine_status'], 'read_payout')
        self.assertTrue(rh['writable'])

    def test_current_marker_matches_engine_resolution(self):
        # Two GST versions; the later one is current for a July cycle.
        _cfg(models.ConfigKey.GST_PCT, '', '19', month=date(2026, 6, 1))
        self.client.force_authenticate(self.ops)
        groups = self._groups(
            self.client.get('/api/config/history/?cycle=2026-07').data)
        gst = groups[(models.ConfigKey.GST_PCT, '')]
        current = [v for v in gst['versions'] if v['is_current']]
        self.assertEqual(len(current), 1)
        self.assertEqual(Decimal(current[0]['value']), Decimal('19'))
        # Cross-check against the engine's own resolver (single source of truth).
        self.assertEqual(engine.resolve_config(date(2026, 7, 1)).gst_pct,
                         Decimal('19.0000'))

    def test_future_version_is_not_current(self):
        # A FUTURE-effective version must NOT be flagged current for an earlier
        # cycle - is_current must match engine.resolve_config, which still
        # resolves the past value (guards the `effective_month <= as_of` branch
        # of _current_active_id; a mutation dropping it would mislabel this).
        _cfg(models.ConfigKey.GST_PCT, '', '20', month=date(2026, 12, 1))
        self.client.force_authenticate(self.ops)
        groups = self._groups(
            self.client.get('/api/config/history/?cycle=2026-07').data)
        byval = {Decimal(v['value']): v
                 for v in groups[(models.ConfigKey.GST_PCT, '')]['versions']}
        self.assertFalse(byval[Decimal('20')]['is_current'])   # future: not current
        self.assertTrue(byval[Decimal('18')]['is_current'])    # Jan: current for July
        self.assertEqual(engine.resolve_config(date(2026, 7, 1)).gst_pct,
                         Decimal('18.0000'))

    def test_resolved_snapshot_present(self):
        self.client.force_authenticate(self.ops)
        data = self.client.get('/api/config/history/?cycle=2026-07').data
        self.assertEqual(Decimal(data['resolved']['gst_pct']), Decimal('18'))
        self.assertFalse(data['can_edit'])          # Operations may not edit

    def test_finance_can_edit_flag(self):
        self.client.force_authenticate(self.fin)
        data = self.client.get('/api/config/history/?cycle=2026-07').data
        self.assertTrue(data['can_edit'])

    def test_motor_matrix_readonly_pinned(self):
        self.client.force_authenticate(self.ops)
        mb = self.client.get('/api/config/history/?cycle=2026-07').data[
            'motor_basis']
        self.assertEqual(len(mb['cells']), 16)      # 4 vehicle x 4 policy
        # Not loaded in this test env -> honestly flagged, never implied read.
        self.assertTrue(all(c['loaded'] is False for c in mb['cells']))
        self.assertTrue(mb['source_ref'])


class CalcConfigAppendGateTests(APITestCase):
    def setUp(self):
        self.fin = models.User.objects.create_user(
            'fin', password='x', role=models.Role.FINANCE)
        self.admin = models.User.objects.create_user(
            'admin', password='x', role=models.Role.ADMIN)
        self.ops = models.User.objects.create_user(
            'ops', password='x', role=models.Role.OPERATIONS)
        self.viewer = models.User.objects.create_user(
            'viewer', password='x', role=models.Role.VIEWER)

    def _post(self, **body):
        body.setdefault('key', models.ConfigKey.GST_PCT)
        body.setdefault('qualifier', '')
        body.setdefault('value', '18')
        body.setdefault('effective_month', '2026-08-01')
        return self.client.post('/api/config/append/', body, format='json')

    def test_anonymous_denied_no_write(self):
        resp = self._post()
        self.assertIn(resp.status_code, (401, 403))
        self.assertEqual(models.CalcConfig.objects.count(), 0)

    def test_operations_denied_before_write(self):
        self.client.force_authenticate(self.ops)
        resp = self._post()
        self.assertEqual(resp.status_code, 403)
        self.assertEqual(models.CalcConfig.objects.count(), 0)

    def test_viewer_denied(self):
        self.client.force_authenticate(self.viewer)
        self.assertEqual(self._post().status_code, 403)

    def test_finance_and_admin_allowed(self):
        self.client.force_authenticate(self.fin)
        self.assertEqual(self._post(value='18').status_code, 201)
        self.client.force_authenticate(self.admin)
        self.assertEqual(
            self._post(key=models.ConfigKey.TDS_PCT,
                       qualifier=models.TdsBasis.ORGANISATION,
                       value='2').status_code, 201)


class CalcConfigAppendValidationTests(APITestCase):
    def setUp(self):
        self.fin = models.User.objects.create_user(
            'fin', password='x', role=models.Role.FINANCE)
        self.client.force_authenticate(self.fin)

    def _post(self, **body):
        body.setdefault('key', models.ConfigKey.GST_PCT)
        body.setdefault('qualifier', '')
        body.setdefault('value', '18')
        body.setdefault('effective_month', '2026-08-01')
        return self.client.post('/api/config/append/', body, format='json')

    # -- GAP-S1f: qualifier validated at entry -------------------------------
    def test_unknown_key_400(self):
        self.assertEqual(self._post(key='BOGUS_KEY').status_code, 400)

    def test_tds_requires_a_basis_qualifier(self):
        # Blank qualifier for a per-basis key -> LOUD 400, never a silent
        # never-match at calc.
        resp = self._post(key=models.ConfigKey.TDS_PCT, qualifier='', value='2')
        self.assertEqual(resp.status_code, 400)

    def test_tds_rejects_wrong_vocabulary_qualifier(self):
        # A PartnerType value is not a TdsBasis value.
        resp = self._post(key=models.ConfigKey.TDS_PCT,
                          qualifier=models.PartnerType.TYPE_1, value='2')
        self.assertEqual(resp.status_code, 400)

    def test_global_key_rejects_nonblank_qualifier(self):
        resp = self._post(key=models.ConfigKey.GST_PCT, qualifier='XYZ')
        self.assertEqual(resp.status_code, 400)

    # -- writable-key gate (no false provenance) -----------------------------
    def test_tier_pct_not_editable(self):
        resp = self._post(key=models.ConfigKey.TIER_PCT,
                          qualifier=models.PartnerType.TYPE_1, value='85')
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(models.CalcConfig.objects.count(), 0)

    def test_renewal_hold_editable_since_e7(self):
        # S-2 FLIP of the old not-editable pin: the key is consumed by the
        # payout layer (payout_holds.py) so writing it is real provenance.
        resp = self._post(key=models.ConfigKey.RENEWAL_HOLD_PCT,
                          qualifier='', value='50')
        self.assertEqual(resp.status_code, 201)
        row = models.CalcConfig.objects.get(
            key=models.ConfigKey.RENEWAL_HOLD_PCT)
        self.assertEqual(row.value, Decimal('50'))

    def test_renewal_hold_rejects_over_100(self):
        # E7 domain guard: >100% would pay a negative figure.
        resp = self._post(key=models.ConfigKey.RENEWAL_HOLD_PCT,
                          qualifier='', value='100.01')
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(models.CalcConfig.objects.count(), 0)

    def test_renewal_hold_still_takes_no_qualifier(self):
        resp = self._post(key=models.ConfigKey.RENEWAL_HOLD_PCT,
                          qualifier='XYZ', value='50')
        self.assertEqual(resp.status_code, 400)

    # -- GAP-S1e: <= 2 dp at entry -------------------------------------------
    def test_more_than_two_dp_rejected(self):
        self.assertEqual(self._post(value='18.555').status_code, 400)

    def test_two_dp_and_whole_accepted(self):
        self.assertEqual(self._post(value='18.55').status_code, 201)
        self.assertEqual(
            self._post(value='18.5', effective_month='2026-09-01').status_code,
            201)

    # -- non-negative + numeric ----------------------------------------------
    def test_negative_rejected(self):
        self.assertEqual(self._post(value='-1').status_code, 400)

    def test_non_numeric_rejected(self):
        self.assertEqual(self._post(value='abc').status_code, 400)

    def test_out_of_range_value_is_clean_400_not_500(self):
        # >= 1000 overflows CalcConfig.value (max_digits=7, dp=4); reject it at
        # entry as a LOUD 400 rather than a bare decimal.InvalidOperation -> 500.
        resp = self._post(value='1000')
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(models.CalcConfig.objects.count(), 0)

    # -- calendar-month versioning -------------------------------------------
    def test_mid_month_rejected_loudly(self):
        resp = self._post(effective_month='2026-08-15')
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(models.CalcConfig.objects.count(), 0)

    def test_bad_date_format_rejected(self):
        self.assertEqual(self._post(effective_month='August').status_code, 400)


class CalcConfigAppendBehaviourTests(APITestCase):
    def setUp(self):
        self.fin = models.User.objects.create_user(
            'fin', password='x', role=models.Role.FINANCE)
        self.client.force_authenticate(self.fin)

    def test_append_new_version_is_audited_and_resolves(self):
        _cfg(models.ConfigKey.GST_PCT, '', '18', month=date(2026, 1, 1))
        resp = self.client.post('/api/config/append/', {
            'key': models.ConfigKey.GST_PCT, 'qualifier': '', 'value': '18.5',
            'effective_month': '2026-08-01', 'note': 'finance revision'},
            format='json')
        self.assertEqual(resp.status_code, 201)
        # Past cycle unchanged; the new version resolves from August.
        self.assertEqual(engine.resolve_config(date(2026, 7, 1)).gst_pct,
                         Decimal('18.0000'))
        self.assertEqual(engine.resolve_config(date(2026, 8, 1)).gst_pct,
                         Decimal('18.5000'))
        entry = models.AuditLog.objects.get(action='calc_config_created')
        self.assertEqual(entry.entity_type, 'CalcConfig')
        self.assertEqual(entry.actor, self.fin)
        self.assertEqual(Decimal(entry.before_values['value']), Decimal('18'))
        self.assertEqual(Decimal(entry.after_values['value']), Decimal('18.5'))

    def test_same_month_supersede_archives_prior_retains_history(self):
        _cfg(models.ConfigKey.GST_PCT, '', '18', month=date(2026, 1, 1))
        resp = self.client.post('/api/config/append/', {
            'key': models.ConfigKey.GST_PCT, 'qualifier': '', 'value': '19',
            'effective_month': '2026-01-01'}, format='json')
        self.assertEqual(resp.status_code, 201)
        rows = models.CalcConfig.objects.filter(
            key=models.ConfigKey.GST_PCT, qualifier='',
            effective_month=date(2026, 1, 1))
        self.assertEqual(rows.count(), 2)                       # history kept
        self.assertEqual(rows.filter(is_archived=False).count(), 1)  # 1 active
        self.assertEqual(engine.resolve_config(date(2026, 7, 1)).gst_pct,
                         Decimal('19.0000'))
        # Audit before->after fidelity on the supersede (in-month correction)
        # path: before MUST be the superseded 18 (read before the archive), not
        # None; after carries 19 + the archived row's id.
        entry = models.AuditLog.objects.get(action='calc_config_created')
        self.assertEqual(Decimal(entry.before_values['value']), Decimal('18'))
        self.assertEqual(Decimal(entry.after_values['value']), Decimal('19'))
        archived = rows.get(is_archived=True)
        self.assertEqual(entry.after_values['superseded_row_id'], archived.pk)

    def test_first_version_audit_has_no_before(self):
        resp = self.client.post('/api/config/append/', {
            'key': models.ConfigKey.TDS_PCT,
            'qualifier': models.TdsBasis.INDIVIDUAL, 'value': '1',
            'effective_month': '2026-01-01'}, format='json')
        self.assertEqual(resp.status_code, 201)
        entry = models.AuditLog.objects.get(action='calc_config_created')
        self.assertIsNone(entry.before_values)

    def test_response_payload_refreshes_history(self):
        resp = self.client.post('/api/config/append/', {
            'key': models.ConfigKey.GST_PCT, 'qualifier': '', 'value': '18',
            'effective_month': '2026-08-01'}, format='json')
        self.assertEqual(resp.status_code, 201)
        gst = [g for g in resp.data['groups']
               if g['key'] == models.ConfigKey.GST_PCT and g['qualifier'] == '']
        self.assertEqual(len(gst), 1)
        self.assertEqual(len(gst[0]['versions']), 1)
