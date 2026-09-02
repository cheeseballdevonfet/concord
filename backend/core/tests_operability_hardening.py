"""OPERABILITY-1 refuter round (s107 follow-on 20) - the holes four
adversarial lenses found in the slice A+B backend, each pinned:

- recon_config.append_config accepted ANY Decimal: an 11-digit tolerance was
  COMMITTED with its audit row and then every read (API, the reconciliation
  run's own premium_tolerance()) raised InvalidOperation, with no route to
  remove the row; 'Infinity' 500ed; '0.00001' was audited as written but
  applied as 0; a fractional or absurd SLA was accepted.
- document_config.append_config 500ed on a JSON number (9983 typed as a
  number is a natural slip), stored 300-char names and control characters,
  and let a value starting with '=' become a live FORMULA in the partner
  xlsx.
- The catalog said nothing about a RETIRED slab (whose partners the resolver
  HOLDs before it ever picks a version) and nothing about WHEN 'resolving'
  is evaluated.

Red-proof shape: reverting recon_config.py / document_config.py /
invoices_export.py / grid_catalog.py each turns its class RED.
"""
from datetime import date
from decimal import Decimal

from openpyxl import Workbook
from rest_framework.test import APITestCase

from core import document_config, invoices_export, models, recon_config

JUL = date(2026, 7, 1)


class _Fin(APITestCase):
    def setUp(self):
        self.fin = models.User.objects.create_user(
            'fin', password='x', role=models.Role.FINANCE)
        self.client.force_authenticate(self.fin)


class ReconConfigHardeningTests(_Fin):
    APPEND = '/api/recon/config/append/?cycle=2026-07'
    READ = '/api/recon/config/?cycle=2026-07'

    def _post(self, key, value, month='2026-07-01', **extra):
        body = {'key': key, 'value': value, 'effective_month': month}
        body.update(extra)
        return self.client.post(self.APPEND, body, format='json')

    def test_a_value_the_column_cannot_hold_is_refused_and_the_reads_survive(self):
        for value in ('99999999999', '1e13', 'Infinity', '-Infinity', 'NaN',
                      'abc', '', None, True, [1], {'v': 1}):
            resp = self._post('PREMIUM_TOLERANCE', value)
            self.assertEqual(resp.status_code, 400, (value, resp.data))
        self.assertEqual(models.ReconConfig.objects.count(), 0)
        self.assertEqual(models.AuditLog.objects.filter(
            action='recon_config_created').count(), 0)
        # Every read still works, and reconciliation's own reader too.
        self.assertEqual(self.client.get(self.READ).status_code, 200)
        self.assertEqual(recon_config.premium_tolerance(JUL), Decimal('0'))

    def test_scale_is_capped_at_the_columns_own_four_places(self):
        self.assertEqual(self._post('PREMIUM_TOLERANCE', '0.00001').status_code,
                         400)
        resp = self._post('PREMIUM_TOLERANCE', '0.0001')
        self.assertEqual(resp.status_code, 201, resp.data)
        # Audit == database: the snapshot carries the value as stored.
        row = models.ReconConfig.objects.get()
        audit = models.AuditLog.objects.get(action='recon_config_created')
        self.assertEqual(audit.after_values['value'], str(row.value))
        self.assertEqual(row.value, Decimal('0.0001'))

    def test_the_sla_must_be_a_whole_sane_number_of_days(self):
        self.assertEqual(self._post('HOLD_SLA_DAYS', '2.5').status_code, 400)
        self.assertEqual(self._post('HOLD_SLA_DAYS', '9999999999').status_code,
                         400)
        self.assertEqual(self._post('HOLD_SLA_DAYS', '3651').status_code, 400)
        resp = self._post('HOLD_SLA_DAYS', 10)   # a JSON number is fine
        self.assertEqual(resp.status_code, 201, resp.data)
        self.assertEqual(recon_config.hold_sla_days(JUL), 10)
        self.assertEqual(resp.data['resolved']['hold_sla_days']['value'], '10')

    def test_a_non_string_note_is_coerced_not_a_500_and_an_absurd_one_refused(self):
        self.assertEqual(self._post('HOLD_SLA_DAYS', '5', note=5).status_code,
                         201)
        self.assertEqual(
            self._post('HOLD_SLA_DAYS', '6', month='2026-08-01',
                       note='x' * 501).status_code, 400)
        self.assertEqual(
            self._post('HOLD_SLA_DAYS', '6', month='2026-08-01',
                       note='bad\x00note').status_code, 400)

    def test_the_row_and_its_audit_are_one_transaction(self):
        # A failing audit insert must roll the value back - the audit row IS
        # the provenance. Simulated by making AuditLog.objects.create raise.
        from unittest import mock
        with mock.patch.object(models.AuditLog.objects, 'create',
                               side_effect=RuntimeError('audit down')):
            with self.assertRaises(RuntimeError):
                recon_config.append_config('HOLD_SLA_DAYS', '9', JUL,
                                           actor=self.fin)
        self.assertEqual(models.ReconConfig.objects.count(), 0)


class DocumentConfigHardeningTests(_Fin):
    APPEND = '/api/documents/config/append/?cycle=2026-07'

    def _post(self, key, value, month='2026-07-01', **extra):
        body = {'key': key, 'value': value, 'effective_month': month}
        body.update(extra)
        return self.client.post(self.APPEND, body, format='json')

    def test_a_json_number_is_accepted_as_text_other_shapes_are_400s(self):
        resp = self._post('HSN_SAC_CODE', 9983)
        self.assertEqual(resp.status_code, 201, resp.data)
        self.assertEqual(resp.data['resolved']['hsn_sac_code']['value'], '9983')
        for value in (['9983'], {'v': 1}, True, None, '   '):
            resp = self._post('PAYMENT_TERMS', value)
            self.assertEqual(resp.status_code, 400, (value, resp.data))
        self.assertEqual(models.DocumentConfig.objects.count(), 1)

    def test_length_and_control_characters_are_refused_at_entry(self):
        self.assertEqual(self._post('ENTITY_NAME', 'A' * 201).status_code, 400)
        self.assertEqual(self._post('ENTITY_NAME', 'A' * 200).status_code, 201)
        self.assertEqual(
            self._post('PAYMENT_TERMS', 'Pay\x00now').status_code, 400)
        self.assertEqual(
            self._post('PAYMENT_TERMS', 'Payable\nwithin 30 days').status_code,
            400)
        self.assertEqual(
            self._post('PAYMENT_TERMS', 'ok', note='n' * 501).status_code, 400)

    def test_a_leading_formula_character_never_reaches_a_document(self):
        for bad in ('=HYPERLINK("http://x","click")', '+1', '-1', '@x'):
            resp = self._post('ENTITY_NAME', bad)
            self.assertEqual(resp.status_code, 400, bad)
            self.assertIn('formula', resp.data['detail'])
        self.assertEqual(models.DocumentConfig.objects.count(), 0)

    def test_the_row_and_its_audit_are_one_transaction(self):
        from unittest import mock
        with mock.patch.object(models.AuditLog.objects, 'create',
                               side_effect=RuntimeError('audit down')):
            with self.assertRaises(RuntimeError):
                document_config.append_config('HSN_SAC_CODE', '9983', JUL,
                                              actor=self.fin)
        self.assertEqual(models.DocumentConfig.objects.count(), 0)


class ExportFormulaSafetyTests(APITestCase):
    """The export-side belt: free text is typed as a STRING even when it
    starts with '=' (a partner name or a stale config value could)."""

    def test_kv_free_text_is_never_a_formula(self):
        ws = Workbook().active
        invoices_export._kv(ws, 1, 'Raised by', '=HYPERLINK("http://x","y")')
        cell = ws.cell(row=1, column=2)
        self.assertEqual(cell.data_type, 's')
        self.assertEqual(cell.value, '=HYPERLINK("http://x","y")')

    def test_ordinary_text_is_untouched(self):
        ws = Workbook().active
        invoices_export._kv(ws, 1, 'Raised by', 'Meadowline Brokers')
        self.assertEqual(ws.cell(row=1, column=2).data_type, 's')


class CatalogMeaningTests(APITestCase):
    """What 'resolving' MEANS is on the payload: the date it was evaluated
    for, and whether the slab is retired (the resolver HOLDs a retired slab's
    partners before it ever picks a version)."""

    def setUp(self):
        from core.tests_rate_resolver import (PRIOR, make_cell, make_dim,
                                              make_partner, make_policy,
                                              make_slab, make_version,
                                              seed_config)
        self.viewer = models.User.objects.create_user(
            'view', password='x', role=models.Role.VIEWER)
        self.client.force_authenticate(self.viewer)
        seed_config(month=PRIOR)
        H = models.ProductLine.HEALTH
        self.slab = make_slab('TYPE_1')
        self.live = make_version(product=H, slab=self.slab, month=JUL)
        make_dim(product=H, name='business_type', weight=2)
        make_cell(self.live, {'business_type': 'FRESH'}, '17.5')
        self.retired = make_slab('TYPE_9')
        self.retired.is_active = False
        self.retired.save(update_fields=['is_active'])
        self.retired_version = make_version(product=H, slab=self.retired,
                                            month=JUL)
        self.partner = make_partner(slab=self.slab)
        self._make_policy = make_policy

    def test_resolving_at_and_slab_is_active_ride_the_payload(self):
        data = self.client.get('/api/grids/catalog/?cycle=2026-07').data
        self.assertEqual(data['resolving_at'], '2026-07-01')
        rows = {v['id']: v for v in data['versions']}
        self.assertTrue(rows[self.live.pk]['slab_is_active'])
        self.assertFalse(rows[self.retired_version.pk]['slab_is_active'])
        # The version pick itself is unchanged - the retirement is a
        # separate, stated fact the screen must render beside it.
        self.assertTrue(rows[self.retired_version.pk]['resolving'])
        detail = self.client.get(
            '/api/grids/catalog/versions/%d/' % self.live.pk).data
        self.assertIn('resolving_at', detail)

    def test_the_product_universe_rides_the_catalog_sorted_by_code(self):
        """The screen groups by PRODUCT and must show a product with NOTHING
        loaded as a HOLD line, so the choice set itself rides the payload
        (imported from models.ProductLine, never redeclared client-side),
        in the same code order the versions list uses."""
        data = self.client.get('/api/grids/catalog/?cycle=2026-07').data
        self.assertEqual(
            data['products'],
            [{'code': p.value, 'label': p.label}
             for p in sorted(models.ProductLine, key=lambda p: p.value)])
        self.assertEqual([p['code'] for p in data['products']],
                         ['HEALTH', 'LIFE', 'MOTOR', 'SME', 'TRAVEL'])
        # Travel has no version at all yet still appears in the universe.
        self.assertNotIn('TRAVEL', {v['product'] for v in data['versions']})

    def test_the_flagged_version_is_the_one_the_resolver_uses(self):
        """The restated pick rule is pinned to the resolver's own answer for a
        policy dated inside the cycle (the pair the propagation map names)."""
        from core import rate_resolver
        policy = self._make_policy(self.partner, issue_date=date(2026, 7, 15))
        result = rate_resolver.resolve_rate(policy)
        self.assertFalse(result.is_hold, getattr(result, 'hold_reason', ''))
        data = self.client.get('/api/grids/catalog/?cycle=2026-07').data
        flagged = [v['id'] for v in data['versions']
                   if v['resolving'] and v['slab_code'] == 'TYPE_1']
        self.assertEqual(flagged, [result.applied_rules['version']['id']])
